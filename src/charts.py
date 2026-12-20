"""Charting helpers using Matplotlib (for PNG export) and Plotly (for Streamlit UI)."""

from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _has_series(df: pd.DataFrame, col: str) -> bool:
    return col in df.columns and df[col].notna().any()


def save_matplotlib_charts(
    fin: pd.DataFrame,
    output_dir: str | Path = "output",
    company_name: str = "Infosys",
) -> list[Path]:
    """Generate and save revenue, profitability, leverage, DuPont, and optional cash flow charts."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    if fin.empty:
        return saved

    plt.style.use("seaborn-v0_8-whitegrid")

    # 1. Revenue Trend
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar(fin["year"], fin["revenue"], color="#0f62fe", width=0.5)
    ax.set_title(f"{company_name}: Consolidated Revenue Trend (INR Crore)", fontweight="bold")
    ax.set_ylabel("Revenue (INR Crore)")
    for bar, growth in zip(bars, fin["revenue_growth_%"]):
        label = f"{bar.get_height():,.0f}"
        if pd.notna(growth):
            label += f"\n({growth:+.1f}%)"
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() * 1.01,
            label,
            ha="center",
            va="bottom",
            fontsize=9,
        )
    ax.set_ylim(0, max(fin["revenue"].max() * 1.18, 1))
    fig.tight_layout()
    p1 = out / "revenue_trend.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(p1)

    # 2. Margin, ROE & ROA Trend
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(
        fin["year"],
        fin["net_margin_%"],
        marker="o",
        linewidth=2.5,
        label="Net Margin (%)",
        color="#198038",
    )
    ax.plot(
        fin["year"],
        fin["roe_%"],
        marker="s",
        linewidth=2.5,
        label="ROE (%)",
        color="#8a3ffc",
    )
    if _has_series(fin, "roa_%"):
        ax.plot(
            fin["year"],
            fin["roa_%"],
            marker="^",
            linewidth=2.2,
            linestyle="--",
            label="ROA (%)",
            color="#007d79",
        )
    for idx, row in fin.iterrows():
        x = row["year"]
        nm = row.get("net_margin_%")
        roa = row.get("roa_%")
        if pd.notna(row.get("roe_%")):
            ax.annotate(f"{row['roe_%']:.1f}%", (x, row["roe_%"]), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
        if pd.notna(nm) and pd.notna(roa):
            if roa >= nm:
                ax.annotate(f"{roa:.1f}%", (x, roa), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
                ax.annotate(f"{nm:.1f}%", (x, nm), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.5)
            else:
                ax.annotate(f"{nm:.1f}%", (x, nm), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
                ax.annotate(f"{roa:.1f}%", (x, roa), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.5)
        else:
            if pd.notna(nm):
                ax.annotate(f"{nm:.1f}%", (x, nm), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.5)
            if pd.notna(roa):
                ax.annotate(f"{roa:.1f}%", (x, roa), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
    ax.set_title(f"{company_name}: Net Margin, ROE & ROA (%)", fontweight="bold")
    ax.set_ylabel("Percentage (%)")
    y_max = max(
        fin["roe_%"].max() if fin["roe_%"].notna().any() else 0,
        fin["net_margin_%"].max() if fin["net_margin_%"].notna().any() else 0,
        fin["roa_%"].max() if _has_series(fin, "roa_%") else 0,
    )
    ax.set_ylim(0, max(y_max * 1.25, 10))
    ax.legend()
    fig.tight_layout()
    p2 = out / "margin_roe_trend.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(p2)

    # 3. Debt-to-Equity Trend
    fig, ax = plt.subplots(figsize=(8, 4.5))
    dte_vals = fin["debt_to_equity"].fillna(0)
    bars = ax.bar(fin["year"], dte_vals, color="#da1e28", width=0.45)
    for bar, raw_val in zip(bars, fin["debt_to_equity"]):
        label = f"{raw_val:.3f}x" if pd.notna(raw_val) else "N/A"
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.003,
            label,
            ha="center",
            va="bottom",
            fontsize=9,
        )
    ax.set_title(f"{company_name}: Debt-to-Equity Ratio", fontweight="bold")
    ax.set_ylabel("Ratio (x)")
    max_dte = dte_vals.max() if len(dte_vals) else 0
    ax.set_ylim(0, max(max_dte * 1.25, 0.1))
    fig.tight_layout()
    p3 = out / "debt_to_equity.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(p3)

    # 4. DuPont 3-Factor ROE Decomposition
    if _has_series(fin, "asset_turnover") and _has_series(fin, "equity_multiplier"):
        fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.0))
        panels = [
            ("net_margin_%", "Net Margin (%)", "#198038", "{:.1f}%"),
            ("asset_turnover", "Asset Turnover (x)", "#0f62fe", "{:.2f}x"),
            ("equity_multiplier", "Equity Multiplier (x)", "#8a3ffc", "{:.2f}x"),
        ]
        for ax, (col, title, color, fmt) in zip(axes, panels):
            vals = fin[col].fillna(0)
            bars = ax.bar(fin["year"], vals, color=color, width=0.5)
            ax.set_title(title, fontweight="bold", fontsize=10.5)
            top = vals.max() if len(vals) else 1
            ax.set_ylim(0, max(top * 1.25, 0.5))
            for bar, raw in zip(bars, fin[col]):
                txt = fmt.format(raw) if pd.notna(raw) else "N/A"
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + max(top * 0.02, 0.01),
                    txt,
                    ha="center",
                    va="bottom",
                    fontsize=9,
                )
        fig.suptitle(
            f"{company_name}: DuPont ROE Breakdown (Margin x Turnover x Leverage)",
            fontweight="bold",
            fontsize=12,
        )
        fig.tight_layout()
        p4 = out / "dupont_analysis.png"
        fig.savefig(p4, dpi=150)
        plt.close(fig)
        saved.append(p4)

    # 5. Free Cash Flow & Current Ratio (when optional columns are populated)
    has_fcf = _has_series(fin, "free_cash_flow")
    has_cr = _has_series(fin, "current_ratio")
    if has_fcf or has_cr:
        cols = 2 if (has_fcf and has_cr) else 1
        fig, axes = plt.subplots(1, cols, figsize=(5.8 * cols, 4.2))
        if cols == 1:
            axes = [axes]
        idx = 0
        if has_fcf:
            sub = fin.dropna(subset=["free_cash_flow"])
            ax = axes[idx]
            bars = ax.bar(sub["year"], sub["free_cash_flow"], color="#007d79", width=0.45)
            ax.set_title("Free Cash Flow (INR Crore)", fontweight="bold")
            top = sub["free_cash_flow"].max()
            ax.set_ylim(0, max(top * 1.25, 1))
            for bar, conv in zip(bars, sub.get("fcf_conversion_%", [None] * len(sub))):
                lbl = f"{bar.get_height():,.0f}"
                if pd.notna(conv):
                    lbl += f"\n({conv:.0f}% of NP)"
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.02, lbl, ha="center", va="bottom", fontsize=9)
            idx += 1
        if has_cr:
            sub = fin.dropna(subset=["current_ratio"])
            ax = axes[idx]
            bars = ax.bar(sub["year"], sub["current_ratio"], color="#ff832b", width=0.45)
            ax.set_title("Current Ratio (x)", fontweight="bold")
            ax.axhline(1.0, color="#6f6f6f", linestyle="--", linewidth=1, label="1.0x benchmark")
            ax.set_ylim(0, max(sub["current_ratio"].max() * 1.25, 1.5))
            ax.legend(fontsize=8)
            for bar, val in zip(bars, sub["current_ratio"]):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.04, f"{val:.2f}x", ha="center", va="bottom", fontsize=9)
        fig.suptitle(f"{company_name}: Cash Flow & Liquidity (Ind AS)", fontweight="bold", fontsize=12)
        fig.tight_layout()
        p5 = out / "cashflow_liquidity.png"
        fig.savefig(p5, dpi=150)
        plt.close(fig)
        saved.append(p5)

    return saved


def build_plotly_charts(
    fin: pd.DataFrame, company_name: str = "Infosys"
) -> tuple[go.Figure, go.Figure, go.Figure]:
    """Build core interactive Plotly figures: Revenue, Profitability (Margin/ROE/ROA), Debt-to-Equity."""
    # 1. Revenue + YoY Growth
    fig_rev = make_subplots(specs=[[{"secondary_y": True}]])
    fig_rev.add_trace(
        go.Bar(
            x=fin["year"],
            y=fin["revenue"],
            name="Revenue (INR Cr)",
            marker_color="#0f62fe",
            text=[f"₹{v:,.0f}" if pd.notna(v) else "" for v in fin["revenue"]],
            textposition="outside",
        ),
        secondary_y=False,
    )
    fig_rev.add_trace(
        go.Scatter(
            x=fin["year"],
            y=fin["revenue_growth_%"],
            name="YoY Growth (%)",
            mode="lines+markers+text",
            text=[f"{v:+.1f}%" if pd.notna(v) else "" for v in fin["revenue_growth_%"]],
            textposition="top center",
            line=dict(color="#ff832b", width=3),
        ),
        secondary_y=True,
    )
    fig_rev.update_layout(
        title=f"{company_name}: Revenue Trend & YoY Growth",
        template="plotly_white",
        legend=dict(orientation="h", y=1.12),
        yaxis_title="INR Crore",
        yaxis2_title="Growth (%)",
    )

    # 2. Net Margin, ROE & ROA
    fig_margin = go.Figure()
    fig_margin.add_trace(
        go.Scatter(
            x=fin["year"],
            y=fin["net_margin_%"],
            mode="lines+markers+text",
            name="Net Margin (%)",
            text=[f"{v:.2f}%" if pd.notna(v) else "" for v in fin["net_margin_%"]],
            textposition="bottom center",
            line=dict(color="#198038", width=3),
        )
    )
    fig_margin.add_trace(
        go.Scatter(
            x=fin["year"],
            y=fin["roe_%"],
            mode="lines+markers+text",
            name="ROE (%)",
            text=[f"{v:.2f}%" if pd.notna(v) else "" for v in fin["roe_%"]],
            textposition="top center",
            line=dict(color="#8a3ffc", width=3),
        )
    )
    if _has_series(fin, "roa_%"):
        fig_margin.add_trace(
            go.Scatter(
                x=fin["year"],
                y=fin["roa_%"],
                mode="lines+markers+text",
                name="ROA (%)",
                text=[f"{v:.2f}%" if pd.notna(v) else "" for v in fin["roa_%"]],
                textposition="top center",
                line=dict(color="#007d79", width=2.5, dash="dot"),
            )
        )
    fig_margin.update_layout(
        title=f"{company_name}: Net Margin, ROE & ROA (%)",
        template="plotly_white",
        yaxis_title="Percentage (%)",
        legend=dict(orientation="h", y=1.12),
    )

    # 3. Debt-to-Equity
    dte_series = fin["debt_to_equity"].dropna()
    max_dte = float(dte_series.max()) if not dte_series.empty else 0.0
    fig_dte = go.Figure(
        go.Bar(
            x=fin["year"],
            y=fin["debt_to_equity"],
            marker_color="#da1e28",
            text=[f"{v:.3f}x" if pd.notna(v) else "N/A" for v in fin["debt_to_equity"]],
            textposition="outside",
            name="Debt / Equity",
        )
    )
    fig_dte.update_layout(
        title=f"{company_name}: Debt-to-Equity Ratio",
        template="plotly_white",
        yaxis_title="Ratio (x)",
        yaxis_range=[0, max(max_dte * 1.3, 0.15)],
    )

    return fig_rev, fig_margin, fig_dte


def build_dupont_figure(fin: pd.DataFrame, company_name: str = "Infosys") -> go.Figure:
    """Build interactive 3-panel DuPont ROE decomposition figure."""
    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=("Net Margin (%)", "Asset Turnover (x)", "Equity Multiplier (x)"),
    )
    fig.add_trace(
        go.Bar(
            x=fin["year"],
            y=fin["net_margin_%"],
            marker_color="#198038",
            text=[f"{v:.2f}%" if pd.notna(v) else "N/A" for v in fin["net_margin_%"]],
            textposition="outside",
            name="Net Margin",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=fin["year"],
            y=fin["asset_turnover"],
            marker_color="#0f62fe",
            text=[f"{v:.2f}x" if pd.notna(v) else "N/A" for v in fin["asset_turnover"]],
            textposition="outside",
            name="Asset Turnover",
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Bar(
            x=fin["year"],
            y=fin["equity_multiplier"],
            marker_color="#8a3ffc",
            text=[f"{v:.2f}x" if pd.notna(v) else "N/A" for v in fin["equity_multiplier"]],
            textposition="outside",
            name="Equity Multiplier",
        ),
        row=1,
        col=3,
    )
    fig.update_layout(
        title=f"{company_name}: DuPont ROE Breakdown (Margin x Turnover x Leverage)",
        template="plotly_white",
        showlegend=False,
        height=380,
    )
    return fig


def build_cashflow_liquidity_figure(fin: pd.DataFrame, company_name: str = "Infosys") -> go.Figure | None:
    """Build interactive Cash Flow & Liquidity chart if optional columns exist."""
    has_fcf = _has_series(fin, "free_cash_flow")
    has_cr = _has_series(fin, "current_ratio")
    if not (has_fcf or has_cr):
        return None

    fig = make_subplots(
        rows=1,
        cols=2 if (has_fcf and has_cr) else 1,
        subplot_titles=tuple(
            t
            for t, flag in [
                ("Free Cash Flow (INR Cr)", has_fcf),
                ("Current Ratio (x)", has_cr),
            ]
            if flag
        ),
    )
    col_idx = 1
    if has_fcf:
        sub = fin.dropna(subset=["free_cash_flow"])
        fig.add_trace(
            go.Bar(
                x=sub["year"],
                y=sub["free_cash_flow"],
                marker_color="#007d79",
                text=[f"₹{v:,.0f}" for v in sub["free_cash_flow"]],
                textposition="outside",
                name="Free Cash Flow",
            ),
            row=1,
            col=col_idx,
        )
        col_idx += 1
    if has_cr:
        sub = fin.dropna(subset=["current_ratio"])
        fig.add_trace(
            go.Bar(
                x=sub["year"],
                y=sub["current_ratio"],
                marker_color="#ff832b",
                text=[f"{v:.2f}x" for v in sub["current_ratio"]],
                textposition="outside",
                name="Current Ratio",
            ),
            row=1,
            col=col_idx,
        )
    fig.update_layout(
        title=f"{company_name}: Cash Flow & Liquidity (Ind AS)",
        template="plotly_white",
        showlegend=False,
        height=380,
    )
    return fig
