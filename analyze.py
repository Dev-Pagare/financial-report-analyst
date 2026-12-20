"""CLI runner for the financial report analysis."""

from src.charts import save_matplotlib_charts
from src.extract import extract_pdf_page, load_verified_financials
from src.llm_summary import format_ratios_table, generate_insights
from src.ratios import compute_cagr_summary, compute_ratios


def main() -> None:
    print("PDF check (Consolidated Balance Sheet, page 284)")
    text, tables = extract_pdf_page("data/report.pdf", 284)
    print("\n".join(text.splitlines()[:6]))
    print(f"Grid tables found by pdfplumber: {len(tables)} (using verified CSV instead)\n")

    fin = load_verified_financials("data/infosys_financials.csv")
    fin_ratios = compute_ratios(fin)

    print("Financials & Ratios (INR Crore)")
    print(format_ratios_table(fin_ratios))
    print()

    cagr = compute_cagr_summary(fin)
    print(
        f"CAGR ({cagr['start_year']} to {cagr['end_year']}): "
        f"Revenue {cagr['revenue_cagr_%']:.2f}% | "
        f"Net Profit {cagr['net_profit_cagr_%']:.2f}% | "
        f"Total Assets {cagr['assets_cagr_%']:.2f}%\n"
    )

    saved_paths = save_matplotlib_charts(fin_ratios, output_dir="output", company_name="Infosys")
    print("Charts saved:")
    for path in saved_paths:
        print(f"  - {path}")
    print()

    insights, mode = generate_insights(fin_ratios, company_name="Infosys Limited")
    print(f"Summary ({mode})\n")
    print(insights)


if __name__ == "__main__":
    main()
