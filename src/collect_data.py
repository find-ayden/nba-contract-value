"""Download the raw data for the 2025-26 season into data/raw/.

Sources
- NBA.com, through the nba_api package: season stats, advanced stats, draft info
- Kaggle (jacksonparker04): salaries from ESPN, advanced stats from Basketball-Reference
"""
import io
import time
import urllib.request
import zipfile
from pathlib import Path

from nba_api.stats.endpoints import leaguedashplayerbiostats, leaguedashplayerstats

SEASON = "2025-26"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
KAGGLE_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "jacksonparker04/nba-player-stats-and-salaries-2018-2026"
)


def collect_nba_stats():
    """Save one CSV per NBA.com table, with one row per player."""
    tables = {
        "nba_totals": lambda: leaguedashplayerstats.LeagueDashPlayerStats(
            season=SEASON, per_mode_detailed="Totals", timeout=60),
        "nba_advanced": lambda: leaguedashplayerstats.LeagueDashPlayerStats(
            season=SEASON, measure_type_detailed_defense="Advanced", timeout=60),
        "nba_bio": lambda: leaguedashplayerbiostats.LeagueDashPlayerBioStats(
            season=SEASON, timeout=60),
    }
    for name, fetch in tables.items():
        df = fetch().get_data_frames()[0]
        df.to_csv(RAW / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} players")
        time.sleep(1)  # be polite to NBA.com


def collect_salaries():
    """Save the salary workbook from Kaggle."""
    with urllib.request.urlopen(KAGGLE_URL, timeout=60) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    workbook = next(n for n in archive.namelist() if n.endswith(".xlsx"))
    (RAW / "salaries.xlsx").write_bytes(archive.read(workbook))
    print(f"salaries: saved {workbook}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    collect_nba_stats()
    collect_salaries()
