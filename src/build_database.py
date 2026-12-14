"""Clean the raw files, match players across sources, and build data/nba.db.

Tables
- players: one row per player (who they are, draft info, contract group)
- stats:   one row per player (2025-26 production)
- salaries: one row per player with a known 2025-26 salary
"""
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
RAW = DATA / "raw"

# The two sources spell this player's first name differently.
NAME_FIXES = {"Ron Holland": "Ronald Holland"}

# The lowest full-season salary in 2025-26 (rookie minimum). Anything below it is
# pay for part of a season, so it understates what the player costs.
MIN_SALARY = 1_272_870

VETERAN = "Veteran or undrafted"


def name_key(name):
    """Reduce a name to plain letters so 'Nikola Jokić' and 'Nikola Jokic' match."""
    name = NAME_FIXES.get(name, name)
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    name = re.sub(r"[^a-z ]", "", name).strip()
    name = re.sub(r" (jr|sr|ii|iii|iv|v)$", "", name)
    return name.replace(" ", "")


def contract_group(draft_year, draft_round):
    """Estimate the contract type from draft history (the data has no contract terms).

    First-round picks are normally on fixed-price rookie deals for four seasons,
    so 2022-2025 first-rounders had not reached a market-priced deal in 2025-26.
    """
    recent = draft_year >= 2022
    return np.select([recent & (draft_round == 1), recent],
                     ["Rookie scale", "Second-round pick, 2022+"], default=VETERAN)


def build():
    totals = pd.read_csv(RAW / "nba_totals.csv")
    advanced = pd.read_csv(RAW / "nba_advanced.csv")
    bio = pd.read_csv(RAW / "nba_bio.csv")
    salaries = pd.read_excel(RAW / "salaries.xlsx", sheet_name="Unique_Player_Seasons")
    salaries = salaries[salaries["Season"] == "2025-2026"].copy()

    # Match Kaggle names to NBA.com player IDs
    totals["key"] = totals["PLAYER_NAME"].map(name_key)
    salaries["key"] = salaries["Player"].map(name_key)
    salaries = salaries.merge(totals[["key", "PLAYER_ID", "GP"]], on="key", how="left",
                              validate="one_to_one")
    assert salaries["PLAYER_ID"].notna().all(), "A salary has no matching NBA.com player"
    assert (salaries["G"] == salaries["GP"]).all(), "Games played disagree: wrong match?"

    # rename() lists each new name beside the old one, so columns can't be mislabeled
    players = bio.rename(columns={
        "PLAYER_ID": "player_id", "PLAYER_NAME": "name", "TEAM_ABBREVIATION": "team", "AGE": "age",
    })[["player_id", "name", "team", "age"]]
    for col in ["draft_year", "draft_round", "draft_number"]:
        players[col] = pd.to_numeric(bio[col.upper()], errors="coerce")  # undrafted = blank
    players["contract_group"] = contract_group(players["draft_year"], players["draft_round"])
    players["position"] = players["player_id"].map(salaries.set_index("PLAYER_ID")["Pos"])

    stat_names = {
        "PLAYER_ID": "player_id", "GP": "games", "MIN": "minutes", "PTS": "points",
        "REB": "rebounds", "AST": "assists", "STL": "steals", "BLK": "blocks", "TOV": "turnovers",
        "NET_RATING": "net_rating", "USG_PCT": "usage_pct", "TS_PCT": "true_shooting_pct",
        "WS": "win_shares", "BPM": "bpm", "VORP": "vorp",
    }
    stats = (
        totals[["PLAYER_ID", "GP", "MIN", "PTS", "REB", "AST", "STL", "BLK", "TOV"]]
        .merge(advanced[["PLAYER_ID", "NET_RATING", "USG_PCT", "TS_PCT"]], on="PLAYER_ID",
               validate="one_to_one")
        .merge(salaries[["PLAYER_ID", "WS", "BPM", "VORP"]], on="PLAYER_ID", how="left")
        .rename(columns=stat_names)
    )

    salary = salaries.rename(columns={
        "PLAYER_ID": "player_id", "Salary": "salary", "Percent of Cap": "pct_of_cap",
    })[["player_id", "salary", "pct_of_cap"]]
    salary["partial_season_pay"] = (salary["salary"] < MIN_SALARY).astype(int)

    with sqlite3.connect(DATA / "nba.db") as con:
        for name, df in {"players": players, "stats": stats, "salaries": salary}.items():
            df.to_sql(name, con, if_exists="replace", index=False)
            print(f"{name}: {len(df)} rows")

    missing = stats[~stats["player_id"].isin(salary["player_id"])]
    share = missing["minutes"].sum() / stats["minutes"].sum()
    print(f"No salary found: {len(missing)} players, {share:.1%} of league minutes")


if __name__ == "__main__":
    build()
