"""Compute verified financial findings and cross-check CSV inputs against data/report.pdf."""

import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.extract import load_verified_financials
from src.ratios import compute_cagr_summary, compute_ratios


CSV_PATH = ROOT / "data" / "infosys_financials.csv"
PDF_PATH = ROOT / "data" / "report.pdf"


def _fmt_num(val: object, decimals: int = 0) -> str:
    if pd.isna(val):
        return "N/A"
    return f"{float(val):,.{decimals}f}"


def _fmt_pct(val: object, decimals: int = 2, signed: bool = False) -> str:
    if pd.isna(val):
        return "N/A"
    fmt = f"+.{decimals}f" if signed else f".{decimals}f"
    return f"{float(val):{fmt}}%"


def _fmt_mult(val: object, decimals: int = 2) -> str:
    if pd.isna(val):
        return "N/A"
    return f"{float(val):.{decimals}f}x"


def _extract_two_col_values(text: str, label_pattern: str) -> tuple[int | None, int | None]:
    """Extract (FY2026, FY2025) integer values from a matching line in a PDF page."""
    num_re = r"\(?([0-9][0-9,]*)\)?"
    # Pattern matches: label, optional note refs, then last two numbers on the line
    line_re = re.compile(rf"^{label_pattern}.*?{num_re}\s+{num_re}\s*$", re.MULTILINE)
    match = line_re.search(text)
    if not match:
        return None, None
    fy26 = int(match.group(1).replace(",", ""))
    fy25 = int(match.group(2).replace(",", ""))
    return fy26, fy25


def print_findings(df: pd.DataFrame, cagr: dict) -> None:
    print("=== COMPUTED FINDINGS (from data/infosys_financials.csv via src/ratios.py) ===")
    print()

    print("1. Growth (Revenue & Net Profit, INR crore)")
    print(f"   {'Year':<10} {'Revenue':>12} {'Rev YoY':>10} {'Net Profit':>12} {'NP YoY':>10}")
    for _, row in df.iterrows():
        print(
            f"   {row['year']:<10} {_fmt_num(row['revenue']):>12} "
            f"{_fmt_pct(row['revenue_growth_%'], signed=True):>10} "
            f"{_fmt_num(row['net_profit']):>12} "
            f"{_fmt_pct(row['net_profit_growth_%'], signed=True):>10}"
        )
    print(
        f"   CAGR ({cagr['start_year']} to {cagr['end_year']}, {cagr['periods']} periods): "
        f"Revenue = {_fmt_pct(cagr['revenue_cagr_%'])}, "
        f"Net Profit = {_fmt_pct(cagr['net_profit_cagr_%'])}, "
        f"Total Assets = {_fmt_pct(cagr['assets_cagr_%'])}"
    )
    print()

    print("2. Profitability & Returns (Ending and Average Balance)")
    print(
        f"   {'Year':<10} {'Net Margin':>12} {'ROE (end)':>12} {'ROE (avg)':>12} "
        f"{'ROA (end)':>12} {'ROA (avg)':>12}"
    )
    for _, row in df.iterrows():
        print(
            f"   {row['year']:<10} {_fmt_pct(row['net_margin_%']):>12} "
            f"{_fmt_pct(row['roe_%']):>12} {_fmt_pct(row['roe_avg_%']):>12} "
            f"{_fmt_pct(row['roa_%']):>12} {_fmt_pct(row['roa_avg_%']):>12}"
        )
    print()

    print("3. DuPont 3-Factor Split (ROE = Net Margin * Asset Turnover * Equity Multiplier)")
    print(
        f"   {'Year':<10} {'Net Margin':>12} {'Asset Turn.':>12} "
        f"{'Eq. Mult.':>12} {'Product ROE':>12} {'Direct ROE':>12}"
    )
    for _, row in df.iterrows():
        product = row["net_margin_%"] * row["asset_turnover"] * row["equity_multiplier"]
        print(
            f"   {row['year']:<10} {_fmt_pct(row['net_margin_%']):>12} "
            f"{_fmt_mult(row['asset_turnover']):>12} "
            f"{_fmt_mult(row['equity_multiplier']):>12} "
            f"{_fmt_pct(product):>12} {_fmt_pct(row['roe_%']):>12}"
        )
    print()

    print("4. Cash Flow, Liquidity, and Net Debt (only where data exists)")
    print(
        f"   {'Year':<10} {'FCF':>10} {'FCF Margin':>12} {'FCF Conv.':>12} "
        f"{'Curr. Ratio':>12} {'Net Debt':>12}"
    )
    for _, row in df.iterrows():
        has_any = any(
            pd.notna(row.get(col))
            for col in ["free_cash_flow", "fcf_margin_%", "fcf_conversion_%", "current_ratio", "net_debt"]
        )
        if not has_any:
            print(f"   {row['year']:<10} {'N/A':>10} {'N/A':>12} {'N/A':>12} {'N/A':>12} {'N/A':>12}")
            continue
        nd = row.get("net_debt")
        nd_str = f"{nd:,.0f}" if pd.notna(nd) else "N/A"
        print(
            f"   {row['year']:<10} {_fmt_num(row.get('free_cash_flow')):>10} "
            f"{_fmt_pct(row.get('fcf_margin_%')):>12} "
            f"{_fmt_pct(row.get('fcf_conversion_%'), decimals=1):>12} "
            f"{_fmt_mult(row.get('current_ratio')):>12} "
            f"{nd_str:>12}"
        )
    print()


def verify_against_pdf(fin: pd.DataFrame) -> bool:
    print("=== PDF VERIFICATION TABLE (data/report.pdf, 0-indexed pages 284-286 and 293) ===")
    print()

    with pdfplumber.open(PDF_PATH) as pdf:
        p284 = pdf.pages[284].extract_text() or ""
        p285 = pdf.pages[285].extract_text() or ""
        p286 = pdf.pages[286].extract_text() or ""
        p293 = pdf.pages[293].extract_text() or ""

    # Lease liabilities appear once on p285 under Non-current and once under Current
    nc_lease = _extract_two_col_values(p285.split("Current liabilities")[0], r"Lease liabilities")
    c_lease = _extract_two_col_values(p285.split("Current liabilities")[1], r"Lease liabilities")
    debt_fy26 = (nc_lease[0] or 0) + (c_lease[0] or 0)
    debt_fy25 = (nc_lease[1] or 0) + (c_lease[1] or 0)

    rev = _extract_two_col_values(p286, r"Revenue from operations")
    np_ = _extract_two_col_values(p286, r"Profit for the year")
    assets = _extract_two_col_values(p284, r"Total assets")
    equity = _extract_two_col_values(p285, r"Total equity(?=\s+[0-9])")
    curr_assets = _extract_two_col_values(p284, r"Total current assets")
    curr_liab = _extract_two_col_values(p285, r"Total current liabilities")
    cash = _extract_two_col_values(p284, r"Cash and cash equivalents")
    ocf = _extract_two_col_values(p293, r"Net cash generated by operating activities")
    capex = _extract_two_col_values(p293, r"\(Refer to note 2\.2\)")

    pdf_map = {
        "FY 2025": {
            "revenue": rev[1],
            "net_profit": np_[1],
            "total_assets": assets[1],
            "total_debt": debt_fy25,
            "equity": equity[1],
            "current_assets": curr_assets[1],
            "current_liabilities": curr_liab[1],
            "cash_and_equivalents": cash[1],
            "operating_cash_flow": ocf[1],
            "capex": capex[1],
        },
        "FY 2026": {
            "revenue": rev[0],
            "net_profit": np_[0],
            "total_assets": assets[0],
            "total_debt": debt_fy26,
            "equity": equity[0],
            "current_assets": curr_assets[0],
            "current_liabilities": curr_liab[0],
            "cash_and_equivalents": cash[0],
            "operating_cash_flow": ocf[0],
            "capex": capex[0],
        },
    }

    labels = [
        ("revenue", "Revenue"),
        ("net_profit", "Net Profit"),
        ("equity", "Total Equity"),
        ("total_assets", "Total Assets"),
        ("total_debt", "Total Debt (lease liab.)"),
        ("current_assets", "Current Assets"),
        ("current_liabilities", "Current Liabilities"),
        ("cash_and_equivalents", "Cash & Equivalents"),
        ("operating_cash_flow", "Operating Cash Flow"),
        ("capex", "CapEx"),
    ]

    print(f"   {'Figure':<34} {'CSV Value':>12} {'PDF Value':>12} {'Match':>8}")
    print(f"   {'-' * 34} {'-' * 12} {'-' * 12} {'-' * 8}")

    all_match = True
    for year in ["FY 2025", "FY 2026"]:
        row = fin.loc[fin["year"] == year].iloc[0]
        for col, label in labels:
            csv_val = int(round(float(row[col]))) if pd.notna(row[col]) else None
            pdf_val = pdf_map[year][col]
            matched = (csv_val is not None) and (pdf_val is not None) and (csv_val == pdf_val)
            if not matched:
                all_match = False
            csv_str = f"{csv_val:,}" if csv_val is not None else "N/A"
            pdf_str = f"{pdf_val:,}" if pdf_val is not None else "NOT FOUND"
            print(f"   {year + ' ' + label:<34} {csv_str:>12} {pdf_str:>12} {'yes' if matched else 'NO':>8}")

    print()
    print(f"Note: FY 2024 is not on the two-year comparative statements (pages 284-286, 293).")
    print(f"All checked FY 2025-26 figures match PDF: {'YES' if all_match else 'NO'}")
    return all_match


def main() -> int:
    fin = load_verified_financials(str(CSV_PATH))
    ratios = compute_ratios(fin)
    cagr = compute_cagr_summary(fin)

    print_findings(ratios, cagr)
    all_match = verify_against_pdf(fin)
    return 0 if all_match else 1


if __name__ == "__main__":
    raise SystemExit(main())
