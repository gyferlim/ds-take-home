"""Company, ownership and litigation facts for summarisation."""

from __future__ import annotations

from typing import Any


def _num(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _money(value: Any) -> str | None:
    if value is None:
        return None
    return f"RM {value:,.0f}"


def _pct(value: Any, digits: int = 1) -> str | None:
    """Format a value already expressed in percentage points (e.g. 58.25)."""
    if value is None:
        return None
    return f"{float(value):.{digits}f}%"


def _ratio(value: Any, digits: int = 2) -> str | None:
    if value is None:
        return None
    return f"{value:.{digits}f}"


UNRESOLVED_STATUSES = {"Pending", "Judgment entered"}


def _latest_metrics(fin: dict[str, Any]) -> dict[str, Any]:
    latest = fin.get("latest") or {}
    return {
        "fy": latest.get("fy"),
        "revenue": _money(latest.get("revenue")),
        "grossProfit": _money(latest.get("grossProfit")),
        "operatingProfit": _money(latest.get("operatingProfit")),
        "profitAfterTax": _money(latest.get("profitAfterTax")),
        "ebitda": _money(latest.get("ebitda")),
        "freeCashFlow": _money(latest.get("freeCashFlow")),
        "operatingCashFlow": _money(latest.get("operatingCashFlow")),
        "capitalExpenditure": _money(latest.get("capitalExpenditure")),
        "totalEquity": _money(latest.get("totalEquity")),
        "totalLiabilities": _money(latest.get("totalLiabilities")),
        "currentRatio": _ratio(latest.get("currentRatio")),
        "quickRatio": _ratio(latest.get("quickRatio")),
        "liabilitiesToEquity": _ratio(latest.get("liabilitiesToEquity")),
        "interestCoverage": _ratio(latest.get("interestCoverage")),
        "debtServiceCoverage": _ratio(latest.get("debtServiceCoverage")),
        "cashConversionCycle": _ratio(latest.get("cashConversionCycle"), 1),
        "daysSalesOutstanding": _ratio(latest.get("daysSalesOutstanding"), 1),
        "daysInventoryOutstanding": _ratio(latest.get("daysInventoryOutstanding"), 1),
        "daysPayablesOutstanding": _ratio(latest.get("daysPayablesOutstanding"), 1),
        "opinion": latest.get("opinion"),
    }


def analyze_company(company: dict[str, Any], fin: dict[str, Any]) -> dict[str, Any]:
    profile = company.get("profile") or {}
    relationships = company.get("relationships") or {}
    litigation = company.get("litigation") or {}

    directors = [d for d in (relationships.get("directors") or []) if isinstance(d, dict)]
    shareholders = [s for s in (relationships.get("shareholders") or []) if isinstance(s, dict)]
    cases = [c for c in (litigation.get("cases") or []) if isinstance(c, dict)]

    director_names = {str(d.get("name")) for d in directors if d.get("name")}
    independent_directors = sum(1 for d in directors if "independent" in str(d.get("designation", "")).lower())
    corporate_holders = [s for s in shareholders if str(s.get("type", "")).lower() == "company"]
    director_shareholders = [s for s in shareholders if str(s.get("name")) in director_names]

    ranked = sorted(
        shareholders,
        key=lambda s: _num(s.get("percentage")),
        reverse=True,
    )
    largest = ranked[0] if ranked else None
    top_two_pct = sum(_num(s.get("percentage")) for s in ranked[:2])
    control = bool(
        largest
        and (
            _num(largest.get("percentage")) >= 50
            or (len(ranked) >= 2 and top_two_pct >= 50)
        )
    )

    total_claimed = sum(_num(c.get("claimAmount")) for c in cases)
    unresolved_cases = [c for c in cases if str(c.get("status", "")) in UNRESOLVED_STATUSES]
    defendant_cases = [c for c in cases if str(c.get("role", "")).lower() == "defendant"]
    plaintiff_cases = [c for c in cases if str(c.get("role", "")).lower() == "plaintiff"]
    unresolved_defendant = [c for c in unresolved_cases if str(c.get("role", "")).lower() == "defendant"]
    unresolved_plaintiff = [c for c in unresolved_cases if str(c.get("role", "")).lower() == "plaintiff"]
    winding_up = [c for c in cases if "winding" in str(c.get("caseType", "")).lower()]

    top_cases = sorted(cases, key=lambda c: _num(c.get("claimAmount")), reverse=True)[:3]
    latest = fin.get("latest") or {}
    latest_revenue = _num(latest.get("revenue"))
    latest_equity = _num(latest.get("totalEquity"))
    defendant_exposure = sum(_num(c.get("claimAmount")) for c in unresolved_defendant)

    flags: list[str] = []
    if not fin.get("yearValues"):
        flags.append("no financial years")
    elif len(fin["yearValues"]) == 1:
        flags.append("single financial year")
    if fin.get("nonContiguous"):
        flags.append("non-contiguous financial years")
    if any(
        isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0
        for v in (latest.get("totalEquity"), latest.get("profitAfterTax"))
    ):
        flags.append("negative equity or latest net loss")
    if latest.get("profitAfterTax") is not None and _num(latest.get("profitAfterTax")) < 0:
        flags.append("latest net loss")
    if winding_up:
        flags.append("winding-up petition on file")
    if len(cases) >= 5:
        flags.append("5+ litigation cases")
    if any(y.get("opinion") and y.get("opinion") != "Unqualified" for y in fin.get("years", [])):
        flags.append("non-unqualified audit opinion on file")

    latest_metrics = _latest_metrics(fin)

    return {
        "company": {
            "registrationNumber": company.get("registrationNumber"),
            "name": profile.get("companyName"),
            "status": profile.get("status"),
            "type": profile.get("companyType"),
            "incorporationDate": profile.get("incorporationDate"),
            "industry": profile.get("industry"),
            "state": profile.get("state"),
            "natureOfBusiness": profile.get("natureOfBusiness"),
            "shareCapital": _money(profile.get("shareCapital")),
            "formerNames": profile.get("formerNames") or [],
        },
        "directors": {
            "count": len(directors),
            "independentCount": independent_directors,
            "names": [d.get("name") for d in directors],
            "designations": [d.get("designation") for d in directors],
        },
        "shareholders": {
            "count": len(shareholders),
            "largestHolder": largest.get("name") if largest else None,
            "largestPct": _pct(largest.get("percentage")) if largest else None,
            "topTwoPct": _pct(top_two_pct),
            "control": control,
            "corporateHolderCount": len(corporate_holders),
            "directorOverlapCount": len(director_shareholders),
            "entries": [
                {
                    "type": s.get("type"),
                    "name": s.get("name"),
                    "percentage": _pct(s.get("percentage")),
                }
                for s in ranked
            ],
        },
        "financials": {
            "yearValues": fin.get("yearValues"),
            "nonContiguous": fin.get("nonContiguous"),
            "nonUnqualifiedYears": fin.get("nonUnqualifiedYears"),
            "latest": latest_metrics,
            "previousRevenue": _money((fin.get("previous") or {}).get("revenue")),
            "previousProfitAfterTax": _money((fin.get("previous") or {}).get("profitAfterTax")),
            "moneyValues": fin.get("moneyValues"),
            "percentValues": fin.get("percentValues"),
            "ratioValues": fin.get("ratioValues"),
        },
        "litigation": {
            "totalCases": len(cases),
            "totalClaimed": _money(total_claimed),
            "defendantCount": len(defendant_cases),
            "plaintiffCount": len(plaintiff_cases),
            "unresolvedCount": len(unresolved_cases),
            "unresolvedDefendantCount": len(unresolved_defendant),
            "unresolvedPlaintiffCount": len(unresolved_plaintiff),
            "unresolvedDefendantClaimed": _money(defendant_exposure),
            "unresolvedPlaintiffClaimed": _money(
                sum(_num(c.get("claimAmount")) for c in unresolved_plaintiff)
            ),
            "windingUpCaseCount": len(winding_up),
            "topCases": [
                {
                    "caseNumber": c.get("caseNumber"),
                    "role": c.get("role"),
                    "type": c.get("caseType"),
                    "status": c.get("status"),
                    "claimAmount": _money(c.get("claimAmount")),
                }
                for c in top_cases
            ],
        },
        "dataFlags": flags,
        "factMoneyValues": sorted(
            set(
                (fin.get("moneyValues") or [])
                + ([profile.get("shareCapital")] if isinstance(profile.get("shareCapital"), (int, float)) else [])
            )
        ),
        "factPercentValues": sorted(
            set(
                (fin.get("percentValues") or [])
                + ([_num(largest.get("percentage"))] if largest else [])
                + [top_two_pct]
                + [_num(s.get("percentage")) for s in shareholders]
            )
        ),
        "factRatioValues": fin.get("ratioValues"),
    }
