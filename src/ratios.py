"""Compute key financial ratios, DuPont decomposition, liquidity, and cash flow metrics."""

import re
import pandas as pd


def _sort_key_year(value: object) -> tuple[int, str]:
    """Extract numeric year if present so 'FY 2024' sorts chronologically."""
    text = str(value)
    match = re.search(r"(\d{4})", text)
    return (int(match.group(1)) if match else 999999, text)


def sort_by_year(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy sorted chronologically by the `year` column."""
    if df.empty or "year" not in df.columns:
        return df.copy()
    ordered = df.copy()
    ordered["_sort_key"] = ordered["year"].map(_sort_key_year)
    ordered = ordered.sort_values("_sort_key").drop(columns=["_sort_key"]).reset_index(drop=True)
    return ordered


def compute_ratios(fin: pd.DataFrame) -> pd.DataFrame:
    """Return a chronologically sorted copy with computed financial ratios.

    Core ratios (always computed):
      - revenue_growth_%, net_profit_growth_%
      - net_margin_%, roe_%, roa_%, roe_avg_%, roa_avg_%
      - debt_to_equity, asset_turnover, equity_multiplier (DuPont)

    Optional ratios (computed when corresponding columns exist):
      - current_ratio (current_assets / current_liabilities)
      - net_debt (total_debt - cash_and_equivalents)
      - free_cash_flow (operating_cash_flow - capex)
      - fcf_margin_% (free_cash_flow / revenue * 100)
      - fcf_conversion_% (free_cash_flow / net_profit * 100)
    """
    core_ratio_cols = [
        "revenue_growth_%",
        "net_profit_growth_%",
        "net_margin_%",
        "debt_to_equity",
        "roe_%",
        "roa_%",
        "roe_avg_%",
        "roa_avg_%",
        "asset_turnover",
        "equity_multiplier",
    ]
    if fin.empty:
        df = fin.copy()
        for col in core_ratio_cols:
            df[col] = pd.Series(dtype="float64")
        return df

    df = sort_by_year(fin)

    rev = pd.to_numeric(df["revenue"], errors="coerce").replace(0, float("nan"))
    net_profit = pd.to_numeric(df["net_profit"], errors="coerce")
    equity = pd.to_numeric(df["equity"], errors="coerce").replace(0, float("nan"))
    assets = pd.to_numeric(df["total_assets"], errors="coerce").replace(0, float("nan"))
    debt = pd.to_numeric(df["total_debt"], errors="coerce")

    # Growth metrics (chronologically ordered)
    df["revenue_growth_%"] = rev.pct_change(fill_method=None) * 100
    df["net_profit_growth_%"] = net_profit.replace(0, float("nan")).pct_change(fill_method=None) * 100

    # Profitability & leverage (ending balances — matches Infosys Integrated Report convention)
    df["net_margin_%"] = net_profit / rev * 100
    df["debt_to_equity"] = debt / equity
    df["roe_%"] = net_profit / equity * 100
    df["roa_%"] = net_profit / assets * 100

    # Average-balance ROE / ROA (standard analyst practice; NaN for first year)
    avg_equity = ((equity + equity.shift(1)) / 2).replace(0, float("nan"))
    avg_assets = ((assets + assets.shift(1)) / 2).replace(0, float("nan"))
    df["roe_avg_%"] = net_profit / avg_equity * 100
    df["roa_avg_%"] = net_profit / avg_assets * 100

    # DuPont 3-factor components:
    # ROE (%) = Net Margin (%) * Asset Turnover (x) * Equity Multiplier (x)
    df["asset_turnover"] = rev / assets
    df["equity_multiplier"] = assets / equity

    # Optional: Liquidity
    if "current_assets" in df.columns and "current_liabilities" in df.columns:
        ca = pd.to_numeric(df["current_assets"], errors="coerce")
        cl = pd.to_numeric(df["current_liabilities"], errors="coerce").replace(0, float("nan"))
        df["current_ratio"] = ca / cl

    # Optional: Net Debt
    if "cash_and_equivalents" in df.columns:
        cash = pd.to_numeric(df["cash_and_equivalents"], errors="coerce")
        df["net_debt"] = debt - cash

    # Optional: Cash Flow Quality
    if "operating_cash_flow" in df.columns and "capex" in df.columns:
        ocf = pd.to_numeric(df["operating_cash_flow"], errors="coerce")
        capex = pd.to_numeric(df["capex"], errors="coerce")
        fcf = ocf - capex
        df["free_cash_flow"] = fcf
        df["fcf_margin_%"] = fcf / rev * 100
        df["fcf_conversion_%"] = fcf / net_profit.replace(0, float("nan")) * 100

    return df


def compute_cagr_summary(fin: pd.DataFrame) -> dict[str, float | str | int | None]:
    """Compute multi-year CAGRs across the chronologically sorted dataset."""
    df = sort_by_year(fin)
    if len(df) < 2:
        return {
            "start_year": str(df.iloc[0]["year"]) if len(df) == 1 else None,
            "end_year": str(df.iloc[0]["year"]) if len(df) == 1 else None,
            "periods": 0,
            "revenue_cagr_%": None,
            "net_profit_cagr_%": None,
            "assets_cagr_%": None,
        }

    periods = len(df) - 1
    first, last = df.iloc[0], df.iloc[-1]

    def _cagr(col: str) -> float | None:
        v0 = pd.to_numeric(pd.Series([first.get(col)]), errors="coerce").iloc[0]
        v1 = pd.to_numeric(pd.Series([last.get(col)]), errors="coerce").iloc[0]
        if pd.isna(v0) or pd.isna(v1) or v0 <= 0 or v1 <= 0:
            return None
        return float(((v1 / v0) ** (1 / periods) - 1) * 100)

    return {
        "start_year": str(first["year"]),
        "end_year": str(last["year"]),
        "periods": periods,
        "revenue_cagr_%": _cagr("revenue"),
        "net_profit_cagr_%": _cagr("net_profit"),
        "assets_cagr_%": _cagr("total_assets"),
    }
