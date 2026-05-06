"""
NOAADDF_F mapper — NOAA 7-Day Degree Day Forecast

Raw source: three pipe-delimited .txt files from NOAA FTP.
Each file contributes one value (CONUS row, Total column) for one date.

Output format: AfricaAI 2-header-row, daily-append model.
  Row 0: timeseries CODEs
  Row 1: timeseries descriptions
  Row 2+: YYYY-MM-DD | cooling | heating | heating_gas

Columns:
  [0] date (no code/description)
  [1] NOAADDF.COOLING.FORECAST.D
  [2] NOAADDF.HEATING.FORECAST.D
  [3] NOAADDF.HEATINGGAS.FORECAST.D
"""

import sys
from datetime import datetime

import openpyxl
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COLUMN_HEADERS = {
    "codes": [
        None,
        "NOAADDF.COOLING.FORECAST.D",
        "NOAADDF.HEATING.FORECAST.D",
        "NOAADDF.HEATINGGAS.FORECAST.D",
    ],
    "descriptions": [
        None,
        "Daily Cooling Degree Days Forecast (7 day forecast including current day): Population Weighted",
        "Daily Heating Degree Days Forecast (7 day forecast including current day): Population Weighted",
        "Daily Heating Degree Days Forecast (7 day forecast including current day): Utility Gas Weighted",
    ],
}


def _load_existing(existing_path: str) -> list[list]:
    """Load data rows (row 2+) from existing xlsx. Returns list of [date_str, v1, v2, v3]."""
    wb = openpyxl.load_workbook(existing_path)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if row[0] is not None:
            rows.append(list(row[:4]))
    return rows


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Merge scraped data into existing history and return a sorted DataFrame
    in AfricaAI 2-header-row format.

    scraped: {"date": "YYYY-MM-DD", "cooling": float, "heating": float, "heating_gas": float}
    """
    rows = []

    if existing_path:
        rows = _load_existing(existing_path)
        print(f"[mapper] Loaded {len(rows)} existing rows")

    if scraped:
        new_date = scraped["date"]
        existing_dates = {str(r[0]) for r in rows}
        if new_date in existing_dates:
            print(f"[mapper] Date {new_date} already in dataset — skipping")
        else:
            new_row = [
                new_date,
                scraped["cooling"],
                scraped["heating"],
                scraped["heating_gas"],
            ]
            rows.append(new_row)
            rows.sort(key=lambda r: str(r[0]))
            print(f"[mapper] Appended row for {new_date}: {new_row[1:]}")

    # Build output DataFrame
    header_codes = COLUMN_HEADERS["codes"]
    header_descs = COLUMN_HEADERS["descriptions"]
    out_rows = [header_codes, header_descs] + rows
    return pd.DataFrame(out_rows)


def build_metadata_rows() -> list[dict]:
    meta = []
    for code, desc in zip(COLUMN_HEADERS["codes"][1:], COLUMN_HEADERS["descriptions"][1:]):
        meta.append({
            "CODE": code,
            "DESCRIPTION": desc,
            "FREQUENCY": "D",
            "UNIT": "Degree Days",
            "SOURCE": "National Oceanic and Atmospheric Administration (NOAA)",
            "SOURCE_URL": "https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_forecasts_7day/",
            "NEXT_RELEASE_DATE": "",
        })
    return meta
