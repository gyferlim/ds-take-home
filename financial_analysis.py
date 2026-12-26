"""Deterministic financial analysis.

All calculations come from the statements. Provided ratios are used only
as a cross-check in the case study; this module recomputes the core metrics
so the numbers are reproducible and auditable.
"""

from __future__ import annotations

from typing import Any


def _num(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _div(numerator: Any, denominator: Any) -> float | None:
    n, d = _num(numerator, None), _num(denominator, None)
    if n is None or d is None or d == 0:
        return None
    return n / d


def _pct(numerator: Any, denominator: Any) -> float | None:
    value = _div(numerator, denominator)
    return None if value is None else value


def analyze_year(year: dict[str, Any]) -> dict[str, Any]:
    s = year.get("statements") or {}
    rev = _num(s.get("revenue"))
    cogs = _num(s.get("costOfSales"))
    gp = _num(s.get("grossProfit"))
    opex = _num(s.get("operatingExpenses"))
    op = _num(s.get("operatingProfit"))
    dep = _num(s.get("depreciation"))
    interest = _num(s.get("interestExpense"))
    pbt = _num(s.get("profitBeforeTax"))
    tax = _num(s.get("taxExpense"))
    np = _num(s.get("profitAfterTax"))
    cash = _num(s.get("cash"))
    ar = _num(s.get("tradeReceivables"))
    inv = _num(s.get("inventory"))
    ca = _num(s.get("currentAssets"))
    nca = _num(s.get("nonCurrentAssets"))
    ta = _num(s.get("totalAssets"))
    tp = _num(s.get("tradePayables"))
    cl = _num(s.get("currentLiabilities"))
    tl = _num(s.get("totalLiabilities"))
    te = _num(s.get("totalEquity"))
    ocf = _num(s.get("operatingCashFlow"))
    capex = _num(s.get("capitalExpenditure"))
    repayments = _num(s.get("borrowingsRepaid"))

    ebitda = op + dep
    fcf = ocf - capex
    dso = ar / rev * 365 if rev else None
    dio = inv / cogs * 365 if cogs and inv else None
    dpo = tp / cogs * 365 if cogs else None
    ccc = dso + dio - dpo if None not in (dso, dio, dpo) else None

    metrics = {
        "fy": int(_num(year.get("financialYear"))),
        "fye": year.get("financialYearEnd"),
        "opinion": (year.get("audit") or {}).get("opinion"),
        "firm": (year.get("audit") or {}).get("firm"),
        "revenue": rev,
        "costOfSales": cogs,
        "grossProfit": gp,
        "operatingExpenses": opex,
        "operatingProfit": op,
        "depreciation": dep,
        "interestExpense": interest,
        "profitBeforeTax": pbt,
        "taxExpense": tax,
        "profitAfterTax": np,
        "cash": cash,
        "tradeReceivables": ar,
        "inventory": inv,
        "currentAssets": ca,
        "nonCurrentAssets": nca,
        "totalAssets": ta,
        "tradePayables": tp,
        "currentLiabilities": cl,
        "totalLiabilities": tl,
        "totalEquity": te,
        "operatingCashFlow": ocf,
        "capitalExpenditure": capex,
        "borrowingsRepaid": repayments,
        "ebitda": ebitda,
        "freeCashFlow": fcf,
        "grossMargin": _pct(gp, rev),
        "operatingMargin": _pct(op, rev),
        "netMargin": _pct(np, rev),
        "ebitdaMargin": _pct(ebitda, rev),
        "operatingExpenseRatio": _pct(opex, rev),
        "taxEfficiency": 1 - tax / pbt if pbt and tax else None,
        "currentRatio": _div(ca, cl),
        "quickRatio": _div(ca - inv, cl),
        "cashRatio": _div(cash, cl),
        "liabilitiesToEquity": _div(tl, te),
        "interestCoverage": _div(op, interest),
        "debtServiceCoverage": _div(ebitda, interest + repayments),
        "daysSalesOutstanding": dso,
        "daysInventoryOutstanding": dio,
        "daysPayablesOutstanding": dpo,
        "cashConversionCycle": ccc,
    }

    money = [
        rev, cogs, gp, opex, op, dep, interest, pbt, tax, np, cash, ar, inv,
        ca, nca, ta, tp, cl, tl, te, ocf, capex, repayments, ebitda, fcf,
    ]
    percent = [
        metrics["grossMargin"], metrics["operatingMargin"], metrics["netMargin"],
        metrics["ebitdaMargin"], metrics["operatingExpenseRatio"], metrics["taxEfficiency"],
    ]
    ratios = [
        metrics["currentRatio"], metrics["quickRatio"], metrics["cashRatio"],
        metrics["liabilitiesToEquity"], metrics["interestCoverage"],
        metrics["debtServiceCoverage"], metrics["daysSalesOutstanding"],
        metrics["daysInventoryOutstanding"], metrics["daysPayablesOutstanding"],
        metrics["cashConversionCycle"],
    ]
    return {
        **metrics,
        "factMoney": [v for v in money if v],
        "factPercent": [v * 100 for v in percent if v is not None],
        "factRatios": [v for v in ratios if v is not None],
    }


def analyze_financials(company: dict[str, Any]) -> dict[str, Any]:
    years = sorted(
        [y for y in ((company.get("financials") or {}).get("years") or []) if isinstance(y, dict)],
        key=lambda y: _num(y.get("financialYear")),
    )
    metrics = [analyze_year(y) for y in years]
    latest = metrics[-1] if metrics else None
    previous = metrics[-2] if len(metrics) >= 2 else None
    years_list = [m["fy"] for m in metrics]
    non_contiguous = bool(years_list) and len(years_list) > 1 and years_list != list(
        range(min(years_list), max(years_list) + 1)
    )
    non_unqualified = [m["fy"] for m in metrics if m.get("opinion") and m["opinion"] != "Unqualified"]

    money_values: list[float] = []
    percent_values: list[float] = []
    ratio_values: list[float] = []
    for m in metrics:
        money_values.extend(m.get("factMoney", []))
        percent_values.extend(m.get("factPercent", []))
        ratio_values.extend(m.get("factRatios", []))

    return {
        "years": metrics,
        "latest": latest,
        "previous": previous,
        "yearValues": years_list,
        "nonContiguous": non_contiguous,
        "nonUnqualifiedYears": non_unqualified,
        "moneyValues": sorted(set(round(v, 2) for v in money_values if v)),
        "percentValues": sorted(set(round(v, 4) for v in percent_values if v is not None)),
        "ratioValues": sorted(set(round(v, 4) for v in ratio_values if v is not None)),
    }
