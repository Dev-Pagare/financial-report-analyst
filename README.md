# Financial Report Analyst

Simple Python tool and Streamlit dashboard I built to analyze Infosys Limited's FY 2024-26 consolidated numbers from its Integrated Annual Report (Ind AS, ₹ crore).

## Why the data is in a CSV
`pdfplumber` extracts text cleanly from `data/report.pdf`, but `extract_tables()` returns 0 tables on the financial statement pages (page 284, 286, etc.) because Infosys formats them with whitespace instead of grid borders. Rather than trusting fragile regex parsing on audited figures, I pulled the key lines into `data/infosys_financials.csv` manually and checked them against pages 284-286 and 293.

You can still upload your own CSV or PDF from the sidebar in the Streamlit app.

## What it calculates
In `src/ratios.py`:
- Growth: YoY revenue growth, YoY net profit growth, multi-year CAGR
- Profitability: net margin, ROE and ROA (both ending-balance and average-balance)
- DuPont 3-factor split: `Net Margin x Asset Turnover x Equity Multiplier`
- Leverage: debt-to-equity, net debt (when cash is provided)
- Cash flow & liquidity (optional columns): current ratio, Ind AS free cash flow (`OCF - CapEx`), FCF margin, FCF conversion

## Notes on the numbers
- `total_debt` is non-current + current lease liabilities (Ind AS).
- Infosys reports ROE on ending equity (31.6% in FY 2026), so ending balances are the default; average-balance ROE/ROA are also shown for FY 2025-26.
- Optional Balance Sheet / Cash Flow columns are blank for FY 2024 because the FY 2025-26 annual report only includes FY 2025 and FY 2026 comparatives on those schedules.
- When `GEMINI_API_KEY` is set, `src/llm_summary.py` sends only the computed ratios table (not the raw PDF) to Gemini for a 5-point summary. Without a key, it falls back to a local rule-based summary.

## Files
- `analyze.py` - CLI script that prints the ratios table, saves 5 PNGs to `output/`, and prints 5 takeaways
- `app.py` - Streamlit dashboard
- `data/report.pdf` - Infosys Integrated Annual Report 2025-26
- `data/infosys_financials.csv` - verified input figures (₹ crore)
- `src/extract.py` - PDF page helper + CSV loader
- `src/ratios.py` - sorting, ratio calculations, CAGR
- `src/charts.py` - Matplotlib PNG export and Plotly charts
- `src/llm_summary.py` - Gemini summary with offline fallback
- `tests/test_pipeline.py` - unit tests

## Run locally

```bash
pip install -r requirements.txt
python analyze.py
python -m streamlit run app.py
```

Tests:

```bash
python -m unittest discover -s tests -v
```
