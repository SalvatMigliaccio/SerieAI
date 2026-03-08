"""
Step 1 — Download historical Serie A data from football-data.co.uk

URL pattern: https://www.football-data.co.uk/mmz4281/YYRR/I1.csv
  YYRR = last 2 digits of start/end year, e.g. 0910 = 2009/10, 2425 = 2024/25

Covers seasons 2005/06 → 2024/25 (20 seasons, ~7,600 matches)

Usage:
    python ml/01_download_data.py
"""
import os
import time
import httpx
from pathlib import Path

RAW_DIR = Path(__file__).parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 20 seasons: 2005/06 → 2024/25
SEASONS = [
    ("0506", "2005/06"), ("0607", "2006/07"), ("0708", "2007/08"),
    ("0809", "2008/09"), ("0910", "2009/10"), ("1011", "2010/11"),
    ("1112", "2011/12"), ("1213", "2012/13"), ("1314", "2013/14"),
    ("1415", "2014/15"), ("1516", "2015/16"), ("1617", "2016/17"),
    ("1718", "2017/18"), ("1819", "2018/19"), ("1920", "2019/20"),
    ("2021", "2020/21"), ("2122", "2021/22"), ("2223", "2022/23"),
    ("2324", "2023/24"), ("2425", "2024/25"),
]

BASE_URL = "https://www.football-data.co.uk/mmz4281/{code}/I1.csv"


def download_all():
    downloaded, skipped, failed = 0, 0, 0

    for code, label in SEASONS:
        out_path = RAW_DIR / f"serie_a_{code}.csv"

        if out_path.exists():
            print(f"  [skip]  {label} — already downloaded")
            skipped += 1
            continue

        url = BASE_URL.format(code=code)
        try:
            r = httpx.get(url, timeout=15, follow_redirects=True)
            r.raise_for_status()

            # Sanity check: file should have comma-separated header
            text = r.text
            if "HomeTeam" not in text and "HT" not in text:
                print(f"  [warn]  {label} — unexpected content, skipping")
                failed += 1
                continue

            out_path.write_text(text, encoding="utf-8", errors="replace")
            size = len(text) // 1024
            print(f"  [ok]    {label} — {size}KB saved → {out_path.name}")
            downloaded += 1
            time.sleep(0.4)          # be polite to the server

        except Exception as e:
            print(f"  [fail]  {label} — {e}")
            failed += 1

    print(f"\nDone: {downloaded} downloaded, {skipped} skipped, {failed} failed")
    print(f"Raw data directory: {RAW_DIR}")


if __name__ == "__main__":
    print("Downloading Serie A historical data (football-data.co.uk)…\n")
    download_all()
