# LLM backend examples

The summarizer expects an OpenAI-compatible `/chat/completions` endpoint.
Copy `.env.example` to `.env`, then edit the values. Keep `.env` out of git.

## 1. OpenAI-compatible API (OpenAI, or a gateway that serves Claude)

Use this when you have a normal OpenAI-compatible base URL and model ID.

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=replace-with-your-key
```

For Claude through an OpenAI-compatible gateway/proxy, use the gateway's base
URL and the model ID it exposes:

```dotenv
LLM_BASE_URL=https://<gateway>/v1
LLM_MODEL=<claude-model-id>
LLM_API_KEY=replace-with-gateway-key
```

The native Anthropic API uses a different request format, so it is not used
directly by this pipeline.

## 2. Ollama (local)

```bash
ollama pull llama3.2
ollama serve
```

```dotenv
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=llama3.2
LLM_API_KEY=***
```

A blank `LLM_API_KEY` is accepted for `localhost`/`127.0.0.1`; the client omits
the authorization header when the key is empty.

## 3. llama.cpp / llama-server (local)

Example with `llama-server`:

```bash
llama-server -m models/model.gguf --port 8080
```

```dotenv
LLM_BASE_URL=http://localhost:8080/v1
LLM_MODEL=<model-name-served-by-the-server>
LLM_API_KEY=***
```

Use whatever model name the server expects; if it accepts a placeholder, use
that. A blank key is accepted for localhost/127.0.0.1.

## 4. Fallback configuration

Set a primary and an optional fallback:

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=replace-with-your-key

LLM_FALLBACK_BASE_URL=http://localhost:11434/v1
LLM_FALLBACK_MODEL=llama3.2
LLM_FALLBACK_API_KEY=***
```

Behavior:

- Each company is attempted on the primary backend.
- If the primary call fails after retries, the pipeline tries the fallback.
- After the first successful fallback, it switches to the fallback for the rest
  of that run so it does not repeatedly hit a failed primary.
- If both fail for a company, the run stops with an error; completed companies
  are already written incrementally and can be resumed.
- `watch_resume.py` also tries the primary, then the fallback, and selects the
  first backend with a loaded text model.
- Disable automatic fallback with `--no-fallback`.

Check the backend without generating a summary:

```bash
PYTHONPATH= ./.venv/Scripts/python.exe -u watch_resume.py --once --limit 10
```

A complete output exits 0 without rerunning; an incomplete output resumes the
missing companies. The watcher logs which backend it selected, e.g.
`backend: online [fallback]`.
