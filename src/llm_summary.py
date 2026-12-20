"""Generate 5 grounded financial insights from the computed ratios table via LLM API."""

import os
import pandas as pd

from src.ratios import compute_cagr_summary


def format_ratios_table(fin: pd.DataFrame) -> str:
    """Format the computed financial DataFrame into a clean markdown table."""
    display = fin.copy()
    currency_cols = [
        "revenue",
        "net_profit",
        "total_assets",
        "total_debt",
        "equity",
        "current_assets",
        "current_liabilities",
        "cash_and_equivalents",
        "operating_cash_flow",
        "capex",
        "net_debt",
        "free_cash_flow",
    ]
    pct_cols = [
        "revenue_growth_%",
        "net_profit_growth_%",
        "net_margin_%",
        "roe_%",
        "roa_%",
        "roe_avg_%",
        "roa_avg_%",
        "fcf_margin_%",
        "fcf_conversion_%",
    ]
    ratio_cols = ["debt_to_equity", "asset_turnover", "equity_multiplier", "current_ratio"]

    for col in currency_cols:
        if col in display.columns:
            display[col] = display[col].map(lambda x: f"{x:,.0f}" if pd.notna(x) else "N/A")
    for col in pct_cols:
        if col in display.columns:
            display[col] = display[col].map(lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A")
    for col in ratio_cols:
        if col in display.columns:
            fmt = ".4f" if col == "debt_to_equity" else ".2f"
            suffix = "x" if col != "debt_to_equity" else ""
            display[col] = display[col].map(
                lambda x, f=fmt, s=suffix: f"{x:{f}}{s}" if pd.notna(x) else "N/A"
            )
    return display.to_markdown(index=False)


def _offline_fallback_insights(fin: pd.DataFrame, company_name: str = "Company") -> str:
    """Deterministic analyst summary computed directly from the ratios table."""
    if fin.empty:
        return "No financial rows available to generate insights."

    first, latest = fin.iloc[0], fin.iloc[-1]
    prev = fin.iloc[-2] if len(fin) >= 2 else None
    cagr = compute_cagr_summary(fin)

    cagr_str = f", a {cagr['revenue_cagr_%']:.2f}% CAGR" if cagr["revenue_cagr_%"] is not None else ""
    rev_growth_latest = latest.get("revenue_growth_%")
    np_growth_latest = latest.get("net_profit_growth_%")

    margin_latest = latest.get("net_margin_%")
    margin_first = first.get("net_margin_%")
    margin_diff = (margin_latest - margin_first) if (pd.notna(margin_latest) and pd.notna(margin_first)) else None

    roe_latest = latest.get("roe_%")
    roe_prev = prev.get("roe_%") if prev is not None else None
    roe_avg_latest = latest.get("roe_avg_%")
    roa_latest = latest.get("roa_%")
    at_latest = latest.get("asset_turnover")
    em_latest = latest.get("equity_multiplier")
    at_prev = prev.get("asset_turnover") if prev is not None else None
    em_prev = prev.get("equity_multiplier") if prev is not None else None

    dte_latest = latest.get("debt_to_equity")
    net_debt_latest = latest.get("net_debt")
    cr_latest = latest.get("current_ratio")
    fcf_latest = latest.get("free_cash_flow")
    fcf_conv_latest = latest.get("fcf_conversion_%")

    line1 = (
        f"1. Revenue: {company_name} went from ₹{first['revenue']:,.0f} cr in {first['year']} "
        f"to ₹{latest['revenue']:,.0f} cr in {latest['year']}{cagr_str}"
        + (f" ({rev_growth_latest:+.2f}% YoY in {latest['year']})." if pd.notna(rev_growth_latest) else ".")
    )

    line2 = (
        f"2. Profitability: Net profit was ₹{latest['net_profit']:,.0f} cr in {latest['year']}"
        + (f" ({np_growth_latest:+.2f}% YoY)" if pd.notna(np_growth_latest) else "")
        + (f" on a {margin_latest:.2f}% net margin" if pd.notna(margin_latest) else "")
        + (f" ({margin_diff:+.2f} pp vs {first['year']})." if margin_diff is not None else ".")
    )

    dupont_parts = []
    if pd.notna(margin_latest):
        dupont_parts.append(f"margin {margin_latest:.2f}%")
    if pd.notna(at_latest):
        at_str = f"asset turnover {at_latest:.2f}x"
        if pd.notna(at_prev):
            at_str += f" (prev {at_prev:.2f}x)"
        dupont_parts.append(at_str)
    if pd.notna(em_latest):
        em_str = f"equity multiplier {em_latest:.2f}x"
        if pd.notna(em_prev):
            em_str += f" (prev {em_prev:.2f}x)"
        dupont_parts.append(em_str)

    roe_delta_str = f" ({roe_latest - roe_prev:+.2f} pp YoY)" if (pd.notna(roe_latest) and pd.notna(roe_prev)) else ""
    avg_roe_str = f", avg-equity ROE {roe_avg_latest:.2f}%" if pd.notna(roe_avg_latest) else ""
    line3 = (
        f"3. DuPont / ROE: "
        + (f"Ending ROE was {roe_latest:.2f}% in {latest['year']}{roe_delta_str}{avg_roe_str}; " if pd.notna(roe_latest) else "")
        + (f"ROA {roa_latest:.2f}%. " if pd.notna(roa_latest) else "")
        + (f"Split: {' x '.join(dupont_parts)}." if dupont_parts else "")
    )

    net_debt_str = ""
    if pd.notna(net_debt_latest):
        status = "net cash" if net_debt_latest < 0 else "net debt"
        net_debt_str = f", which works out to {status} of ₹{abs(net_debt_latest):,.0f} cr"
    line4 = (
        f"4. Leverage: "
        + (f"Debt-to-equity was {dte_latest:.3f}x in {latest['year']} " if pd.notna(dte_latest) else "Debt-to-equity N/A ")
        + f"(₹{latest['total_debt']:,.0f} cr debt vs ₹{latest['equity']:,.0f} cr equity){net_debt_str}."
    )

    if pd.notna(fcf_latest) or pd.notna(cr_latest):
        parts = []
        if pd.notna(fcf_latest):
            conv = f" ({fcf_conv_latest:.1f}% of net profit)" if pd.notna(fcf_conv_latest) else ""
            parts.append(f"Ind AS free cash flow was ₹{fcf_latest:,.0f} cr{conv}")
        if pd.notna(cr_latest):
            parts.append(f"current ratio was {cr_latest:.2f}x")
        line5 = f"5. Cash flow & liquidity ({latest['year']}): " + "; ".join(parts) + "."
    else:
        line5 = (
            f"5. Balance sheet scale: Total assets moved from ₹{first['total_assets']:,.0f} cr ({first['year']}) "
            f"to ₹{latest['total_assets']:,.0f} cr ({latest['year']})"
            + (f", asset turnover {at_latest:.2f}x." if pd.notna(at_latest) else ".")
        )

    return "\n".join([line1, line2, line3, line4, line5])


def generate_insights(
    fin: pd.DataFrame,
    company_name: str = "Infosys Limited",
    api_key: str | None = None,
    model: str = "gemini-2.5-flash",
) -> tuple[str, str]:
    """Send only the computed ratios table to Gemini API and return (insights_text, source_mode)."""
    if fin.empty:
        return _offline_fallback_insights(fin, company_name=company_name), "offline_fallback (empty table)"

    key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    table_md = format_ratios_table(fin)

    if not key:
        return (
            _offline_fallback_insights(fin, company_name=company_name),
            "offline_fallback (set GEMINI_API_KEY for live LLM)",
        )

    from google import genai

    prompt = (
        f"You are a senior financial data analyst. Below is the verified multi-year financial "
        f"table (in INR Crore) and computed ratios for {company_name}.\n\n"
        f"{table_md}\n\n"
        "Write exactly 5 concise, factual insights in English covering: "
        "(1) revenue trajectory, (2) profitability & margin trend, (3) DuPont ROE drivers "
        "(Net Margin, Asset Turnover, Equity Multiplier), (4) leverage & net cash/debt, and "
        "(5) cash flow quality & liquidity (or balance sheet scale if cash flow columns are N/A). "
        "Cite exact numbers from the table for every insight and do not invent any external figures."
    )

    try:
        client = genai.Client(api_key=key)
        response = client.models.generate_content(model=model, contents=prompt)
        text = (response.text or "").strip()
    except Exception as exc:
        return (
            _offline_fallback_insights(fin, company_name=company_name),
            f"offline_fallback (LLM error: {type(exc).__name__})",
        )

    if not text:
        return (
            _offline_fallback_insights(fin, company_name=company_name),
            "offline_fallback (empty LLM response)",
        )
    return text, f"live_llm ({model})"
