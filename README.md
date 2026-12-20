# Financial Report Analyst

Live app: pending Streamlit Community Cloud deploy

Python analysis pipeline and Streamlit dashboard for Infosys Limited's FY 2024-26 consolidated financial statements (Ind AS, INR crore). Every figure in this README is computed from `data/infosys_financials.csv` via `src/ratios.py` and cross-checked against `data/report.pdf` using `scripts/findings.py`.

## Key Findings

- Revenue reached a 7.82% CAGR (FY 2024 to FY 2026), rising from INR 153,670 crore in FY 2024 to INR 162,990 crore (+6.06% YoY) in FY 2025 and INR 178,650 crore (+9.61% YoY) in FY 2026, showing accelerating top-line momentum.
- Net profit grew 10.18% YoY in FY 2026 to INR 29,474 crore (5.97% two-year CAGR) while net margin steadied at 16.50% (vs 16.41% in FY 2025 and 17.08% in FY 2024), indicating earnings growth kept pace with revenue recovery.
- Ending ROE climbed to 31.59% in FY 2026 (average-balance ROE: 31.11%), up from 27.81% in FY 2025; DuPont decomposition shows FY 2026 ROE was driven by a 16.50% net margin, 1.15x asset turnover, and 1.67x equity multiplier (vs 16.41%, 1.09x, and 1.55x in FY 2025).
- Free cash flow was INR 31,259 crore in FY 2026 (17.50% FCF margin, 106.1% of net profit), down from INR 33,457 crore in FY 2025 (20.53% margin, 125.1% of net profit), meaning operating cash generation still more than fully backed reported profit.
- Infosys held a net cash position (net debt of INR -13,025 crore) with a 1.98x current ratio in FY 2026, compared to net debt of INR -16,228 crore and a 2.27x current ratio in FY 2025.

Note on FY 2024 data gaps: `current_assets`, `current_liabilities`, `cash_and_equivalents`, `operating_cash_flow`, and `capex` are blank for FY 2024 because the FY 2025-26 annual report only prints two-year comparatives (FY 2025 and FY 2026) on the Balance Sheet and Cash Flow schedules.

## Dashboard Preview

### Overview Tab
![Overview Tab](docs/screenshots/overview.png)

### DuPont & Cash Flow Tab
![DuPont and Cash Flow Tab](docs/screenshots/dupont_cashflow.png)

### Summary Notes Tab
![Summary Notes Tab](docs/screenshots/summary_notes.png)

### Key Charts
![DuPont Analysis](docs/screenshots/dupont_analysis.png)
![Cash Flow and Liquidity](docs/screenshots/cashflow_liquidity.png)

## Business Takeaways

- Growth quality: Top-line growth accelerated from 6.06% in FY 2025 to 9.61% in FY 2026 without sacrificing net margin (16.41% to 16.50%), pointing to disciplined execution rather than volume-only expansion.
- Return drivers (DuPont): The 3.79 pp jump in ending ROE from 27.81% to 31.59% in FY 2026 came mostly from higher equity multiplier (1.55x to 1.67x) and stronger asset turnover (1.09x to 1.15x), with margin contributing modestly (+0.09 pp).
- Cash conversion: FCF exceeded net profit in both years with comparative data (125.1% in FY 2025 and 106.1% in FY 2026), reinforcing earnings quality alongside a net cash balance sheet.

## How I Built This

- PDF extraction test and manual CSV: `pdfplumber` reads text cleanly from `data/report.pdf`, but `extract_tables()` returns 0 tables on the statement pages (284, 286, 293) because Infosys aligns numbers with whitespace rather than grid borders. I entered the audited line items into `data/infosys_financials.csv` and built `scripts/findings.py` to programmatically cross-check all 20 FY 2025-26 figures against the PDF.
- Ratio engine: `src/ratios.py` sorts rows chronologically, guards against zero denominators, and computes YoY growth, multi-year CAGR, net margin, ending and average-balance ROE/ROA, debt-to-equity, net debt, current ratio, FCF, FCF margin, and FCF conversion.
- DuPont analysis: Breaks ROE into `Net Margin x Asset Turnover x Equity Multiplier` so profitability, efficiency, and leverage shifts are visible side by side in both Matplotlib exports and interactive Plotly charts.
- Optional Gemini summary: `src/llm_summary.py` sends only the computed ratios table (never the raw PDF) to Gemini when `GEMINI_API_KEY` is configured via `st.secrets` or environment variable, and falls back to a deterministic local summary when no key is present.

## Verification

Run the findings and PDF cross-check script:

```bash
python scripts/findings.py
```

Run unit tests:

```bash
python -m unittest discover -s tests -v
```

## Notes on the Numbers

- `total_debt` is non-current plus current lease liabilities under Ind AS.
- Infosys reports ROE on ending equity (31.6% in FY 2026), so ending balances are the default; average-balance ROE and ROA are also reported for FY 2025 and FY 2026.
- You can upload your own CSV or PDF from the sidebar in the Streamlit app.

## Project Structure

- `app.py` - Streamlit dashboard (Overview, DuPont & Cash Flow, PDF Inspector, Summary Notes)
- `analyze.py` - CLI script that prints the ratios table, exports 5 PNGs to `output/`, and prints 5 takeaways
- `scripts/findings.py` - prints computed findings and cross-checks CSV inputs against `data/report.pdf`
- `data/report.pdf` - Infosys Integrated Annual Report 2025-26
- `data/infosys_financials.csv` - verified input figures (INR crore)
- `src/extract.py` - PDF page helper and CSV loader
- `src/ratios.py` - sorting, ratio calculations, and CAGR
- `src/charts.py` - Matplotlib PNG export and Plotly interactive charts
- `src/llm_summary.py` - Gemini summary with offline fallback
- `docs/screenshots/` - dashboard screenshots and key charts
- `tests/test_pipeline.py` - unit tests

## Run Locally

```bash
pip install -r requirements.txt
python analyze.py
python -m streamlit run app.py
```
