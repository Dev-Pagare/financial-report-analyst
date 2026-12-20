"""Unit tests for the Financial Report Analyst pipeline."""

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.charts import (
    build_cashflow_liquidity_figure,
    build_dupont_figure,
    build_plotly_charts,
    save_matplotlib_charts,
)
from src.extract import load_verified_financials
from src.llm_summary import format_ratios_table, generate_insights
from src.ratios import compute_cagr_summary, compute_ratios


class TestRatios(unittest.TestCase):
    def test_compute_ratios_normal_and_dupont_identity(self) -> None:
        df = pd.DataFrame(
            {
                "year": ["FY 2024", "FY 2025"],
                "revenue": [100.0, 120.0],
                "net_profit": [10.0, 18.0],
                "total_assets": [200.0, 240.0],
                "total_debt": [20.0, 12.0],
                "equity": [100.0, 120.0],
                "current_assets": [80.0, 100.0],
                "current_liabilities": [40.0, 50.0],
                "cash_and_equivalents": [30.0, 42.0],
                "operating_cash_flow": [15.0, 22.0],
                "capex": [3.0, 4.0],
            }
        )
        res = compute_ratios(df)
        self.assertTrue(pd.isna(res.loc[0, "revenue_growth_%"]))
        self.assertAlmostEqual(res.loc[1, "revenue_growth_%"], 20.0)
        self.assertAlmostEqual(res.loc[1, "net_profit_growth_%"], 80.0)
        self.assertAlmostEqual(res.loc[1, "net_margin_%"], 15.0)
        self.assertAlmostEqual(res.loc[1, "debt_to_equity"], 0.1)
        self.assertAlmostEqual(res.loc[1, "roe_%"], 15.0)
        self.assertAlmostEqual(res.loc[1, "roa_%"], 7.5)
        self.assertAlmostEqual(res.loc[1, "asset_turnover"], 0.5)
        self.assertAlmostEqual(res.loc[1, "equity_multiplier"], 2.0)

        # DuPont identity: ROE (%) == Net Margin (%) * Asset Turnover * Equity Multiplier
        dupont_roe = (
            res.loc[1, "net_margin_%"]
            * res.loc[1, "asset_turnover"]
            * res.loc[1, "equity_multiplier"]
        )
        self.assertAlmostEqual(dupont_roe, res.loc[1, "roe_%"])

        # Average-balance ROE/ROA
        self.assertTrue(pd.isna(res.loc[0, "roe_avg_%"]))
        self.assertAlmostEqual(res.loc[1, "roe_avg_%"], 18.0 / 110.0 * 100)
        self.assertAlmostEqual(res.loc[1, "roa_avg_%"], 18.0 / 220.0 * 100)

        # Liquidity & cash flow
        self.assertAlmostEqual(res.loc[1, "current_ratio"], 2.0)
        self.assertAlmostEqual(res.loc[1, "net_debt"], -30.0)
        self.assertAlmostEqual(res.loc[1, "free_cash_flow"], 18.0)
        self.assertAlmostEqual(res.loc[1, "fcf_conversion_%"], 100.0)

    def test_chronological_sort_before_yoy_growth(self) -> None:
        df = pd.DataFrame(
            {
                "year": ["FY 2026", "FY 2024", "FY 2025"],
                "revenue": [121.0, 100.0, 110.0],
                "net_profit": [12.0, 10.0, 11.0],
                "total_assets": [200.0, 180.0, 190.0],
                "total_debt": [10.0, 10.0, 10.0],
                "equity": [100.0, 90.0, 95.0],
            }
        )
        res = compute_ratios(df)
        self.assertEqual(list(res["year"]), ["FY 2024", "FY 2025", "FY 2026"])
        self.assertTrue(pd.isna(res.loc[0, "revenue_growth_%"]))
        self.assertAlmostEqual(res.loc[1, "revenue_growth_%"], 10.0)
        self.assertAlmostEqual(res.loc[2, "revenue_growth_%"], 10.0)

    def test_compute_ratios_zero_denominators(self) -> None:
        df = pd.DataFrame(
            {
                "year": ["FY 2024"],
                "revenue": [0.0],
                "net_profit": [10.0],
                "total_assets": [0.0],
                "total_debt": [5.0],
                "equity": [0.0],
            }
        )
        res = compute_ratios(df)
        for col in [
            "net_margin_%",
            "debt_to_equity",
            "roe_%",
            "roa_%",
            "asset_turnover",
            "equity_multiplier",
        ]:
            self.assertTrue(pd.isna(res.loc[0, col]), f"Expected NaN for {col}")

    def test_compute_ratios_empty(self) -> None:
        df = pd.DataFrame(columns=["year", "revenue", "net_profit", "total_assets", "total_debt", "equity"])
        res = compute_ratios(df)
        self.assertTrue(res.empty)
        self.assertIn("roa_%", res.columns)
        self.assertIn("equity_multiplier", res.columns)

    def test_compute_cagr_summary(self) -> None:
        df = pd.DataFrame(
            {
                "year": ["FY 2026", "FY 2024"],
                "revenue": [121.0, 100.0],
                "net_profit": [14.4, 10.0],
                "total_assets": [200.0, 200.0],
            }
        )
        cagr = compute_cagr_summary(df)
        self.assertEqual(cagr["start_year"], "FY 2024")
        self.assertEqual(cagr["end_year"], "FY 2026")
        self.assertAlmostEqual(cagr["revenue_cagr_%"], 21.0)


class TestExtract(unittest.TestCase):
    def test_load_default_csv(self) -> None:
        df = load_verified_financials("data/infosys_financials.csv")
        self.assertEqual(len(df), 3)
        self.assertEqual(list(df["year"]), ["FY 2024", "FY 2025", "FY 2026"])
        self.assertIn("operating_cash_flow", df.columns)
        self.assertIn("current_assets", df.columns)

    def test_load_csv_missing_columns_raises(self) -> None:
        bad_csv = io.StringIO("year,revenue\nFY 2024,100\n")
        with self.assertRaises(ValueError):
            load_verified_financials(bad_csv)


class TestLLMSummary(unittest.TestCase):
    def test_offline_fallback_and_table_formatting(self) -> None:
        df = load_verified_financials("data/infosys_financials.csv")
        ratios = compute_ratios(df)
        table_md = format_ratios_table(ratios)
        self.assertIn("FY 2026", table_md)
        self.assertIn("equity_multiplier", table_md)
        self.assertIn("free_cash_flow", table_md)

        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            insights, mode = generate_insights(ratios, company_name="Infosys Limited", api_key="")
        self.assertIn("offline_fallback", mode)
        self.assertIn("1. Revenue:", insights)
        self.assertIn("3. DuPont / ROE:", insights)
        self.assertIn("5. Cash flow & liquidity", insights)

    def test_empty_dataframe_insights(self) -> None:
        empty = compute_ratios(
            pd.DataFrame(columns=["year", "revenue", "net_profit", "total_assets", "total_debt", "equity"])
        )
        insights, mode = generate_insights(empty, api_key="dummy")
        self.assertIn("empty table", mode)
        self.assertIn("No financial rows", insights)


class TestCharts(unittest.TestCase):
    def test_build_plotly_and_save_matplotlib(self) -> None:
        df = load_verified_financials("data/infosys_financials.csv")
        ratios = compute_ratios(df)
        figs = build_plotly_charts(ratios, company_name="Test Corp")
        self.assertEqual(len(figs), 3)
        for fig in figs:
            self.assertIn("Test Corp", fig.layout.title.text)

        fig_dupont = build_dupont_figure(ratios, company_name="Test Corp")
        self.assertIn("Test Corp", fig_dupont.layout.title.text)

        fig_cf = build_cashflow_liquidity_figure(ratios, company_name="Test Corp")
        self.assertIsNotNone(fig_cf)
        self.assertIn("Test Corp", fig_cf.layout.title.text)

        with tempfile.TemporaryDirectory() as tmpdir:
            saved = save_matplotlib_charts(ratios, output_dir=tmpdir, company_name="Test Corp")
            self.assertEqual(len(saved), 5)
            for p in saved:
                self.assertTrue(Path(p).exists())


if __name__ == "__main__":
    unittest.main()
