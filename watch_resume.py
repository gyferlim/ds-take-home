"""Watch the LLM backend every N minutes and resume the summary job when it returns."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from output_naming import count_records, resolve_auto_output
from pathlib import Path
from urllib.request import Request, urlopen


def load_env(path: Path) -> dict[str, str]:
    cfg: dict[str, str] = {}
    if not path.is_file():
        return cfg
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        cfg[key] = value
    return cfg


def backend_status(
    base_url: str,
    api_key: str,
    model: str,
    timeout: int = 10,
) -> tuple[bool, str, str | None]:
    url = base_url.rstrip("/") + "/models"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                return False, f"HTTP {response.status}", None
            data = json.loads(response.read().decode("utf-8"))
        models = [m for m in data.get("data", []) if isinstance(m, dict)]
        loaded_text = [
            m for m in models
            if m.get("loaded") and m.get("task") != "text-to-image"
        ]
        if not loaded_text:
            return False, "backend online but no text model is loaded", None
        chosen = next((m for m in loaded_text if m.get("id") == model), None) or loaded_text[0]
        actual_model = chosen.get("id")
        if actual_model != model:
            return True, f"online; using loaded model {actual_model!r} instead of configured {model!r}", actual_model
        return True, "online", actual_model
    except Exception as exc:  # noqa: BLE001 - report the reason and keep watching
        return False, f"{type(exc).__name__}: {exc}", None


def read_done(out_path: Path) -> tuple[int, list[str]]:
    if not out_path.is_file():
        return 0, []
    seen: list[str] = []
    with out_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            reg = obj.get("registrationNumber")
            summary = obj.get("summary")
            if isinstance(reg, str) and isinstance(summary, str) and summary.strip():
                if reg not in seen:
                    seen.append(reg)
    return len(seen), seen


def timestamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def main() -> int:
    parser = argparse.ArgumentParser(description="Watch the LLM backend and resume summaries.")
    parser.add_argument("--out", default="summaries/pilot10_bullets.jsonl")
    parser.add_argument("--raw-dir", default="runs/raw_bullets")
    parser.add_argument("--data", default="data/companies.jsonl")
    parser.add_argument("--limit", type=int, default=None, help="Process up to N records (default: all records in --data)")
    parser.add_argument("--auto-out", action="store_true", help="Choose summaries/YYMMDD<N>.jsonl automatically")
    parser.add_argument("--interval", type=int, default=300, help="Seconds between backend checks")
    parser.add_argument("--env", default=".env")
    parser.add_argument("--once", action="store_true", help="Check once and exit (3 if offline)")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parent
    total = args.limit if args.limit is not None else count_records(args.data)
    if total <= 0:
        print(f"No records found in {args.data}; nothing to do.", flush=True)
        return 0

    out_path = repo / args.out
    if args.auto_out:
        out_path = resolve_auto_output("summaries")
        print(f"Auto output: {out_path}", flush=True)
    raw_dir = repo / args.raw_dir
    cfg = load_env(repo / args.env)
    base_url = cfg.get("LLM_BASE_URL", "")
    api_key = cfg.get("LLM_API_KEY", "")
    model = cfg.get("LLM_MODEL", "")
    fallback_base_url = cfg.get("LLM_FALLBACK_BASE_URL", "")
    fallback_api_key = cfg.get("LLM_FALLBACK_API_KEY", "")
    fallback_model = cfg.get("LLM_FALLBACK_MODEL", "")

    backends = [
        ("primary", base_url, api_key, model),
        ("fallback", fallback_base_url, fallback_api_key, fallback_model),
    ]
    backends = [b for b in backends if b[1] and b[3]]

    venv_python = repo / ".venv" / "Scripts" / "python.exe"
    python = venv_python if venv_python.is_file() else Path(sys.executable)
    env = os.environ.copy()
    env["PYTHONPATH"] = ""
    env["VIRTUAL_ENV"] = str(repo / ".venv")
    env["LLM_BASE_URL"] = base_url
    env["LLM_API_KEY"] = api_key
    env["LLM_MODEL"] = model

    while True:
        done, _ = read_done(out_path)
        print(f"{timestamp()} progress: {done}/{total} summaries", flush=True)
        if done >= total:
            print(f"{timestamp()} COMPLETE: {done}/{total}", flush=True)
            return 0

        selected = None
        last_reason = "no backend configured"
        for label, b_url, b_key, b_model in backends:
            ok, reason, chosen_model = backend_status(b_url, b_key, b_model)
            if ok:
                selected = (label, b_url, b_key, chosen_model)
                print(f"{timestamp()} backend: {reason} [{label}]", flush=True)
                break
            last_reason = f"{label}: {reason}"
        if selected is None:
            print(f"{timestamp()} backend: no usable backend ({last_reason})", flush=True)
            if args.once:
                return 3
            time.sleep(args.interval)
            continue
        label, b_url, b_key, chosen_model = selected
        env["LLM_BASE_URL"] = b_url
        env["LLM_API_KEY"] = b_key
        env["LLM_MODEL"] = chosen_model or b_model

        command = [
            str(python),
            "-u",
            "main.py",
            "--resume",
        ]
        if args.limit is not None:
            command += ["--limit", str(args.limit)]
        command += [
            "--out",
            str(out_path),
            "--raw-dir",
            str(args.raw_dir),
        ]
        print(f"{timestamp()} running: {' '.join(command)}", flush=True)
        result = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout, flush=True)
        if result.stderr:
            print(result.stderr, flush=True)
        if result.returncode == 0:
            continue
        print(f"{timestamp()} main exited {result.returncode}; waiting", flush=True)
        if args.once:
            return result.returncode
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
