"""
NOAADDF_F main — NOAA Degree Day Forecast (7-Day Forecast) pipeline

Downloads the latest 7-day degree day forecast from the NOAA FTP site,
appends to historical data, and produces output files.

Output (relative to NOAADDF_F/):
  output/NOAADDF_F_DATA_YYYYMMDD.xlsx
  output/NOAADDF_F_META_YYYYMMDD.xlsx
  output/NOAADDF_F_YYYYMMDD.ZIP

Usage:
  cd NOAADDF_F
  python main.py
"""

import glob
import os
import sys
import zipfile
from datetime import date, timedelta

import openpyxl
import pandas as pd

import mapper
import scraper

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUTPUT_DIR = "output"
DOWNLOADS_DIR = "downloads"
OUTPUT_PREFIX = "NOAADDF_F"


def _datestamp() -> str:
    return date.today().strftime("%Y%m%d")


def _apply_number_format(filepath: str) -> None:
    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    for row in ws.iter_rows(min_row=3, min_col=2):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.##"
    wb.save(filepath)


def _find_existing_data() -> str | None:
    pattern = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_DATA_*.xlsx")
    files = sorted(glob.glob(pattern))
    return files[-1] if files else None


def _save_data(df: pd.DataFrame, datestamp: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_DATA_{datestamp}.xlsx")
    df.to_excel(filepath, index=False, header=False)
    _apply_number_format(filepath)
    print(f"[main] DATA saved: {filepath}")
    return filepath


def _save_metadata(datestamp: str, release_dt: str = "") -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_META_{datestamp}.xlsx")
    next_day = date.today() + timedelta(days=1)
    next_release = next_day.strftime("%Y-%m-%dT15:00:00")  # NOAA publishes ~15:00 UTC

    rows = mapper.build_metadata_rows()
    for row in rows:
        row["NEXT_RELEASE_DATE"] = next_release
    pd.DataFrame(rows).to_excel(filepath, index=False)
    print(f"[main] META saved: {filepath}")
    return filepath


def _create_zip(data_path: str, meta_path: str, datestamp: str) -> str:
    zip_path = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_{datestamp}.ZIP")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(data_path, arcname=os.path.basename(data_path))
        zf.write(meta_path, arcname=os.path.basename(meta_path))
    print(f"[main] ZIP created: {zip_path}")
    return zip_path


def run() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)

    existing_path = _find_existing_data()
    if existing_path:
        print(f"[main] Found existing data: {existing_path}")
    else:
        print("[main] No existing data — starting fresh")

    print("[main] Step 1: Fetching NOAA 7-day forecast...")
    scraped = scraper.fetch_forecast(downloads_dir=DOWNLOADS_DIR)

    if scraped:
        print(f"[main] Scraped: date={scraped['date']} cooling={scraped['cooling']} "
              f"heating={scraped['heating']} heating_gas={scraped['heating_gas']}")
    else:
        print("[main] WARNING: Scrape returned no data — saving with existing history only")

    print("[main] Step 2: Building output DataFrame...")
    out_df = mapper.map_to_output(scraped, existing_path=existing_path)
    data_rows = out_df.shape[0] - 2
    print(f"[main] Output: {data_rows} data rows")
    if data_rows > 0:
        print(f"[main] Date range: {out_df.iloc[2, 0]} → {out_df.iloc[-1, 0]}")

    print("[main] Step 3: Saving files...")
    datestamp = _datestamp()
    release_dt = scraped.get("release_dt", "") if scraped else ""
    data_path = _save_data(out_df, datestamp)
    meta_path = _save_metadata(datestamp, release_dt)
    _create_zip(data_path, meta_path, datestamp)

    print("[main] Done.")


if __name__ == "__main__":
    run()
