"""Streamlit dashboard for exploring multi-year company financials."""

import os
import pandas as pd
import streamlit as st

from src.charts import (
    build_cashflow_liquidity_figure,
    build_dupont_figure,
    build_plotly_charts,
)
from src.extract import extract_pdf_page, get_pdf_page_count, load_verified_financials
from src.llm_summary import format_ratios_table, generate_insights
from src.ratios import compute_cagr_summary, compute_ratios

st.set_page_config(page_title="Financial Report Analyst", layout="wide")


def _get_gemini_api_key() -> str:
    """Read GEMINI_API_KEY from st.secrets if present, else os.environ."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


@st.cache_data(show_spinner=False)
def _cached_pdf_page_count(path_or_bytes: str | bytes) -> int:
    import io
    source = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    return get_pdf_page_count(source)


@st.cache_data(show_spinner=False)
def _cached_extract_pdf_page(path_or_bytes: str | bytes, page_num: int):
    import io
    source = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    return extract_pdf_page(source, page_num)

with st.sidebar:
    st.header("Data Input")
    company_name = st.text_input("Company name", value="Infosys Limited").strip() or "Company"
    uploaded_csv = st.file_uploader(
        "Upload financials CSV",
        type=["csv"],
        help=(
            "Required: year, revenue, net_profit, total_assets, total_debt, equity. "
            "Optional: current_assets, current_liabilities, cash_and_equivalents, "
            "operating_cash_flow, capex."
        ),
    )
    uploaded_pdf = st.file_uploader(
        "Upload annual report PDF",
        type=["pdf"],
    )
    st.divider()
    st.caption(
        "Notes\n"
        "- ROE and ROA use ending balances by default (matches Infosys's reported convention); "
        "average-balance versions are in the table below.\n"
        "- total_debt = non-current + current lease liabilities (Ind AS).\n"
        "- free_cash_flow = operating cash flow minus capex."
    )

st.title(f"Financial Report Analyst: {company_name}")
st.caption(
    "Consolidated statements in ₹ crore (Ind AS). "
    "Default dataset: Infosys Integrated Annual Report 2025-26 (data/report.pdf)."
)

# Reset back to the default CSV if the user clears their upload
current_csv_token = (uploaded_csv.name, uploaded_csv.size) if uploaded_csv is not None else "__default__"
if st.session_state.get("csv_token") != current_csv_token:
    if uploaded_csv is not None:
        try:
            st.session_state.fin_df = load_verified_financials(uploaded_csv)
            st.session_state.csv_token = current_csv_token
        except Exception as exc:
            st.sidebar.error(f"Could not read CSV: {exc}")
    else:
        st.session_state.fin_df = load_verified_financials("data/infosys_financials.csv")
        st.session_state.csv_token = "__default__"

tab_overview, tab_dupont, tab_pdf, tab_insights = st.tabs(
    ["Overview", "DuPont & Cash Flow", "PDF Inspector", "Summary Notes"]
)

with tab_overview:
    st.subheader("Input financials (₹ crore)")
    st.caption("Edit cells directly to check how ratios move. Rows are sorted by year automatically.")
    edited_df = st.data_editor(
        st.session_state.fin_df,
        num_rows="dynamic",
        width="stretch",
        key="fin_editor",
    )

    fin_ratios = compute_ratios(edited_df)
    cagr = compute_cagr_summary(edited_df)

    if fin_ratios.empty:
        st.warning("Add at least one row above to calculate ratios.")
    else:
        latest = fin_ratios.iloc[-1]
        prev = fin_ratios.iloc[-2] if len(fin_ratios) >= 2 else None

        def _delta_pp(col: str) -> str | None:
            if prev is None or pd.isna(latest.get(col)) or pd.isna(prev.get(col)):
                return None
            return f"{latest[col] - prev[col]:+.2f} pp YoY"

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric(
            f"Revenue ({latest['year']})",
            f"₹{latest['revenue']:,.0f} Cr" if pd.notna(latest["revenue"]) else "N/A",
            f"{latest['revenue_growth_%']:+.2f}% YoY" if pd.notna(latest["revenue_growth_%"]) else None,
        )
        c2.metric(
            "Net margin",
            f"{latest['net_margin_%']:.2f}%" if pd.notna(latest["net_margin_%"]) else "N/A",
            _delta_pp("net_margin_%"),
        )
        c3.metric(
            "ROE (ending)",
            f"{latest['roe_%']:.2f}%" if pd.notna(latest["roe_%"]) else "N/A",
            _delta_pp("roe_%"),
        )
        c4.metric(
            "ROA (ending)",
            f"{latest['roa_%']:.2f}%" if pd.notna(latest["roa_%"]) else "N/A",
            _delta_pp("roa_%"),
        )
        c5.metric(
            "Debt / Equity",
            f"{latest['debt_to_equity']:.3f}x" if pd.notna(latest["debt_to_equity"]) else "N/A",
        )

        if cagr["periods"] >= 1:
            k1, k2, k3, k4 = st.columns(4)
            k1.metric(
                f"Revenue CAGR ({cagr['start_year']}-{cagr['end_year']})",
                f"{cagr['revenue_cagr_%']:.2f}%" if cagr["revenue_cagr_%"] is not None else "N/A",
            )
            k2.metric(
                f"Net profit CAGR ({cagr['start_year']}-{cagr['end_year']})",
                f"{cagr['net_profit_cagr_%']:.2f}%" if cagr["net_profit_cagr_%"] is not None else "N/A",
            )
            if "free_cash_flow" in fin_ratios.columns and pd.notna(latest.get("free_cash_flow")):
                conv = f"{latest['fcf_conversion_%']:.1f}% of net profit" if pd.notna(latest.get("fcf_conversion_%")) else None
                k3.metric("Free cash flow", f"₹{latest['free_cash_flow']:,.0f} Cr", conv)
            else:
                k3.metric("Asset turnover", f"{latest['asset_turnover']:.2f}x" if pd.notna(latest["asset_turnover"]) else "N/A")
            if "current_ratio" in fin_ratios.columns and pd.notna(latest.get("current_ratio")):
                k4.metric("Current ratio", f"{latest['current_ratio']:.2f}x")
            else:
                k4.metric("Equity multiplier", f"{latest['equity_multiplier']:.2f}x" if pd.notna(latest["equity_multiplier"]) else "N/A")

        st.subheader("Computed ratios")
        fmt_map = {
            "revenue": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "net_profit": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "total_assets": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "total_debt": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "equity": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "current_assets": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "current_liabilities": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "cash_and_equivalents": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "operating_cash_flow": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "capex": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "net_debt": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "free_cash_flow": lambda v: f"{v:,.0f}" if pd.notna(v) else "-",
            "revenue_growth_%": lambda v: f"{v:+.2f}%" if pd.notna(v) else "-",
            "net_profit_growth_%": lambda v: f"{v:+.2f}%" if pd.notna(v) else "-",
            "net_margin_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "debt_to_equity": lambda v: f"{v:.4f}" if pd.notna(v) else "-",
            "roe_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "roa_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "roe_avg_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "roa_avg_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "asset_turnover": lambda v: f"{v:.2f}x" if pd.notna(v) else "-",
            "equity_multiplier": lambda v: f"{v:.2f}x" if pd.notna(v) else "-",
            "current_ratio": lambda v: f"{v:.2f}x" if pd.notna(v) else "-",
            "fcf_margin_%": lambda v: f"{v:.2f}%" if pd.notna(v) else "-",
            "fcf_conversion_%": lambda v: f"{v:.1f}%" if pd.notna(v) else "-",
        }
        active_fmt = {k: v for k, v in fmt_map.items() if k in fin_ratios.columns}
        st.dataframe(fin_ratios.style.format(active_fmt), width="stretch")

        st.download_button(
            "Download ratios CSV",
            data=fin_ratios.to_csv(index=False).encode("utf-8"),
            file_name=f"{company_name.lower().replace(' ', '_')}_ratios.csv",
            mime="text/csv",
        )

        st.subheader("Trends")
        fig_rev, fig_margin, fig_dte = build_plotly_charts(fin_ratios, company_name=company_name)
        col_a, col_b = st.columns(2)
        with col_a:
            st.plotly_chart(fig_rev, width="stretch")
        with col_b:
            st.plotly_chart(fig_margin, width="stretch")
        st.plotly_chart(fig_dte, width="stretch")

with tab_dupont:
    st.subheader("DuPont ROE breakdown")
    if fin_ratios.empty:
        st.info("Add data in the Overview tab first.")
    else:
        st.write("`ROE (%) = Net Margin (%) x Asset Turnover (x) x Equity Multiplier (x)`")
        st.plotly_chart(build_dupont_figure(fin_ratios, company_name=company_name), width="stretch")

        dupont_cols = ["year", "net_margin_%", "asset_turnover", "equity_multiplier", "roe_%", "roe_avg_%"]
        dupont_tbl = fin_ratios[[c for c in dupont_cols if c in fin_ratios.columns]].copy()
        st.dataframe(
            dupont_tbl.style.format({k: v for k, v in fmt_map.items() if k in dupont_tbl.columns}),
            width="stretch",
        )

        st.subheader("Cash flow & liquidity (Ind AS)")
        fig_cf = build_cashflow_liquidity_figure(fin_ratios, company_name=company_name)
        if fig_cf is not None:
            st.plotly_chart(fig_cf, width="stretch")
            cf_cols = [
                c
                for c in [
                    "year",
                    "operating_cash_flow",
                    "capex",
                    "free_cash_flow",
                    "fcf_margin_%",
                    "fcf_conversion_%",
                    "current_ratio",
                    "net_debt",
                ]
                if c in fin_ratios.columns
            ]
            st.dataframe(
                fin_ratios[cf_cols].style.format(
                    {k: v for k, v in fmt_map.items() if k in cf_cols}
                ),
                width="stretch",
            )
            st.caption(
                "FY 2024 cells are blank here because the FY 2025-26 report only prints two-year "
                "comparatives on the Balance Sheet and Cash Flow schedules."
            )
        else:
            st.info(
                "Add operating_cash_flow, capex, current_assets, and current_liabilities columns "
                "to show these charts."
            )

with tab_pdf:
    pdf_source = uploaded_pdf.getvalue() if uploaded_pdf is not None else "data/report.pdf"
    pdf_label = uploaded_pdf.name if uploaded_pdf is not None else "data/report.pdf"
    st.subheader(f"PDF page check: {pdf_label}")
    try:
        total_pages = _cached_pdf_page_count(pdf_source)
        default_page = 284 if (uploaded_pdf is None and total_pages > 284) else 0
        page_num = st.number_input(
            "0-indexed page (284: Balance Sheet, 286: P&L, 293: Cash Flows)",
            min_value=0,
            max_value=total_pages - 1,
            value=default_page,
            step=1,
        )
        text, tables = _cached_extract_pdf_page(pdf_source, int(page_num))
        col_t, col_tbl = st.columns([2, 1])
        with col_t:
            st.text_area("Extracted text", text, height=450)
        with col_tbl:
            st.write(f"Grid tables detected: **{len(tables)}**")
            if tables:
                for idx, tbl in enumerate(tables):
                    st.write(f"Table {idx + 1}")
                    st.dataframe(pd.DataFrame(tbl))
            else:
                st.info(
                    "No bordered tables found on this page. That is why the verified CSV "
                    "is used for calculations."
                )
    except FileNotFoundError:
        st.error("data/report.pdf not found. Upload a PDF from the sidebar to inspect it.")

with tab_insights:
    st.subheader("5-point summary from computed ratios")
    st.write(
        "Only the formatted ratios table is sent to Gemini (not the full PDF), so the model "
        "sticks to the numbers we already calculated."
    )
    api_key_input = st.text_input(
        "Gemini API key (optional, falls back to local summary if empty)",
        type="password",
        value=_get_gemini_api_key(),
    )
    if st.button("Generate summary", type="primary"):
        with st.spinner("Working..."):
            insights, mode = generate_insights(
                fin_ratios, company_name=company_name, api_key=api_key_input
            )
        st.session_state.last_insights = insights
        st.session_state.last_insights_mode = mode

    if "last_insights" in st.session_state:
        st.caption(f"Source: {st.session_state.last_insights_mode}")
        st.markdown(st.session_state.last_insights)
        report_md = (
            f"# {company_name} - Financial Summary\n\n"
            f"Source: {st.session_state.last_insights_mode}\n\n"
            f"## Key takeaways\n\n{st.session_state.last_insights}\n\n"
            f"## Ratios table\n\n{format_ratios_table(fin_ratios)}\n"
        )
        st.download_button(
            "Download summary (.md)",
            data=report_md.encode("utf-8"),
            file_name=f"{company_name.lower().replace(' ', '_')}_summary.md",
            mime="text/markdown",
        )
