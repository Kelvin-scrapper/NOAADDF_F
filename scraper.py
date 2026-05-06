"""
NOAADDF_F scraper — NOAA Degree Day Forecast (7-Day Forecast part)
Source: https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_forecasts_7day/

Navigation flow:
  1. List year directories → pick the latest
  2. List month directories → pick the latest
  3. List day directories → pick the latest
  4. Download Population.Cooling.txt, Population.Heating.txt, UtilityGas.Heating.txt
  5. Parse CONUS row, Total column from each file
  6. Period = first date in Region header row (YYYYMMDD → YYYY-MM-DD)

Returns:
  {
    "date": "YYYY-MM-DD",
    "cooling": float,
    "heating": float,
    "heating_gas": float,
    "release_dt": "DD-Mon-YYYY HH:MM"   ← from Last-Modified header
  }
  or {} if extraction failed.

Usage:
  from scraper import fetch_forecast
  data = fetch_forecast()
"""

import os
import re
import sys
from datetime import datetime

import requests
from bs4 import BeautifulSoup

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://ftp.cpc.ncep.noaa.gov/htdocs/degree_days/weighted/daily_forecasts_7day/"
FILES = ["Population.Cooling.txt", "Population.Heating.txt", "UtilityGas.Heating.txt"]
_HEADERS = {"User-Agent": "Mozilla/5.0"}


def _latest_numeric_entry(url: str) -> tuple[str, str]:
    """
    Return (name, last_modified_str) of the last purely-numeric directory entry
    in an Apache directory listing at `url`. Used for year/month/day navigation.
    """
    r = requests.get(url, headers=_HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    entries = []
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        a = cells[0].find("a", href=True)
        if not a:
            continue
        href = a["href"].rstrip("/")
        if not re.match(r"^\d+$", href):
            continue
        modified = cells[1].get_text(strip=True)
        entries.append((href, modified))
    if not entries:
        raise ValueError(f"No numeric entries found at {url}")
    # Sort numerically and return the last (largest) entry
    entries.sort(key=lambda x: int(x[0]))
    return entries[-1]


def _parse_txt(text: str) -> tuple[float, str]:
    """
    Parse a degree-day forecast txt file.
    Returns (total_conus, period_date) where period_date is YYYY-MM-DD.
    """
    lines = text.strip().splitlines()

    period_date = None
    total_val = None

    for line in lines:
        parts = line.strip().split("|")
        if len(parts) < 2:
            continue

        label = parts[0].strip()

        # Region header row — first date column gives the period
        if label == "Region" and period_date is None:
            # parts[1] is the first date, e.g. "20260505"
            raw_date = parts[1].strip()
            if re.match(r"^\d{8}$", raw_date):
                period_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"

        # CONUS row — last column is Total
        if label == "CONUS":
            try:
                total_val = float(parts[-1].strip())
            except ValueError:
                pass

    if period_date is None or total_val is None:
        raise ValueError(f"Could not parse file: period={period_date} total={total_val}")

    return total_val, period_date


def fetch_forecast(downloads_dir: str = "downloads") -> dict:
    """
    Find the latest 7-day forecast, download the three target files,
    parse CONUS Total values, and return a data dict.
    """
    os.makedirs(downloads_dir, exist_ok=True)

    # ── Navigate to latest year / month / day ────────────────────────────────
    year_name, _ = _latest_numeric_entry(BASE_URL)
    year_url = BASE_URL + year_name + "/"
    print(f"[scraper] Latest year: {year_name}")

    month_name, _ = _latest_numeric_entry(year_url)
    month_url = year_url + month_name + "/"
    print(f"[scraper] Latest month: {month_name}")

    day_name, day_modified = _latest_numeric_entry(month_url)
    day_url = month_url + day_name + "/"
    print(f"[scraper] Latest day: {day_name}  (modified: {day_modified})")

    release_dt = day_modified  # e.g. "05-May-2026 15:00"

    # ── Download and parse each file ─────────────────────────────────────────
    results = {}
    period_date = None

    for fname in FILES:
        url = day_url + fname
        r = requests.get(url, headers=_HEADERS, timeout=30)
        r.raise_for_status()
        # Save raw file
        save_path = os.path.join(downloads_dir, f"{year_name}{month_name}{day_name}_{fname}")
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(r.text)
        print(f"[scraper] Downloaded: {fname} ({len(r.text)} bytes)")

        val, pdate = _parse_txt(r.text)
        if period_date is None:
            period_date = pdate
        results[fname] = val
        print(f"[scraper]   {fname}: period={pdate} total={val}")

    return {
        "date": period_date,
        "cooling": results["Population.Cooling.txt"],
        "heating": results["Population.Heating.txt"],
        "heating_gas": results["UtilityGas.Heating.txt"],
        "release_dt": release_dt,
    }


if __name__ == "__main__":
    data = fetch_forecast()
    print("Result:", data)
