"""PDF text/table extraction and verified financial data loader."""

from pathlib import Path
from typing import IO
import pandas as pd
import pdfplumber

DEFAULT_PDF_PATH = Path("data/report.pdf")
DEFAULT_CSV_PATH = Path("data/infosys_financials.csv")
REQUIRED_COLUMNS = ["year", "revenue", "net_profit", "total_assets", "total_debt", "equity"]
OPTIONAL_NUMERIC_COLUMNS = [
    "current_assets",
    "current_liabilities",
    "cash_and_equivalents",
    "operating_cash_flow",
    "capex",
]


def extract_pdf_page(pdf_source: str | Path | IO[bytes], page_index: int) -> tuple[str, list]:
    """Extract raw text and tables from a 0-indexed page of an annual report PDF."""
    with pdfplumber.open(pdf_source) as pdf:
        if page_index < 0 or page_index >= len(pdf.pages):
            raise IndexError(
                f"Page index {page_index} out of range (0-{len(pdf.pages) - 1})."
            )
        page = pdf.pages[page_index]
        text = page.extract_text() or ""
        tables = page.extract_tables() or []
        return text, tables


def get_pdf_page_count(pdf_source: str | Path | IO[bytes] = DEFAULT_PDF_PATH) -> int:
    """Return total number of pages in the PDF."""
    with pdfplumber.open(pdf_source) as pdf:
        return len(pdf.pages)


def load_verified_financials(
    csv_source: str | Path | IO[bytes] | IO[str] = DEFAULT_CSV_PATH,
) -> pd.DataFrame:
    """Load manually verified multi-year consolidated financials (in INR crore).

    Required columns: year, revenue, net_profit, total_assets, total_debt, equity.
    Optional columns (liquidity & cash flow) are coerced to float if present.
    """
    df = pd.read_csv(csv_source)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in CSV: {', '.join(missing)}")

    req_numeric = ["revenue", "net_profit", "total_assets", "total_debt", "equity"]
    df[req_numeric] = df[req_numeric].apply(pd.to_numeric, errors="raise")

    for col in OPTIONAL_NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df
