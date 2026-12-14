"""Estimate what each player's 2025-26 production was worth, and compare it with pay.

Two estimates, because "worth" has two meanings:
- market_value: what teams usually pay a player this good (regression on veterans)
- impact_value: what the whole season was worth (a fixed price per unit of VORP)

A player is called a bargain or an overpay only when both estimates agree.
Overpays who played under 50 games are labeled "Missed time" instead, because
injuries and other absences are a different problem from a bad contract.
Results go to the `player_value` table and data/processed/value_results.csv.
"""
import sqlite3
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import RepeatedKFold

DATA = Path(__file__).resolve().parents[1] / "data"
MIN_MINUTES = 500
MISSED_TIME_GAMES = 50
MIN_SALARY = 1.27287  # $ millions, the lowest full-season salary in 2025-26
FEATURES = ["ppg", "bpm"]
VETERAN = "Veteran or undrafted"


def load_sample():
    """Players with 500+ minutes and full-season pay. Money is in $ millions."""
    with sqlite3.connect(DATA / "nba.db") as con:
        df = pd.read_sql("""
            SELECT p.player_id, p.name, p.team, p.position, p.age, p.contract_group,
                   t.games, t.minutes, t.points * 1.0 / t.games AS ppg,
                   t.bpm, t.vorp, t.win_shares, s.salary / 1e6 AS salary_m
            FROM players p
            JOIN stats t    USING (player_id)
            JOIN salaries s USING (player_id)
            WHERE t.minutes >= ? AND s.partial_season_pay = 0
        """, con, params=[MIN_MINUTES])
    return df


def market_value(df):
    """Predict pay from scoring and BPM, learning only from market-priced veterans.

    Each veteran is priced by models that never saw that player's own salary.
    """
    vets = df[df["contract_group"] == VETERAN]
    value = pd.Series(LinearRegression().fit(vets[FEATURES], vets["salary_m"])
                      .predict(df[FEATURES]), index=df.index)
    folds = RepeatedKFold(n_splits=5, n_repeats=20, random_state=0)
    held_out = [pd.Series(LinearRegression().fit(vets[FEATURES].iloc[train],
                                                 vets["salary_m"].iloc[train])
                          .predict(vets[FEATURES].iloc[test]), index=vets.index[test])
                for train, test in folds.split(vets)]
    value.loc[vets.index] = pd.concat(held_out).groupby(level=0).mean()
    return value.clip(lower=MIN_SALARY)


def impact_value(df):
    """Split veteran pay above the minimum evenly across the VORP veterans produced."""
    vets = df[df["contract_group"] == VETERAN]
    price = (vets["salary_m"] - MIN_SALARY).sum() / vets["vorp"].clip(lower=0).sum()
    return MIN_SALARY + price * df["vorp"].clip(lower=0), price


def score(df):
    """Add both values, the gaps from actual pay, and a verdict for every player."""
    df = df.copy()
    df["market_value_m"] = market_value(df)
    df["impact_value_m"], price = impact_value(df)
    df["market_gap_m"] = df["market_value_m"] - df["salary_m"]
    df["impact_gap_m"] = df["impact_value_m"] - df["salary_m"]

    # The market model's typical miss. Smaller gaps could just be model error.
    vets = df[df["contract_group"] == VETERAN]
    typical_miss = vets["market_gap_m"].abs().mean()
    gaps = df[["market_gap_m", "impact_gap_m"]]
    # The smaller of the two gaps when they point the same way, otherwise zero.
    df["agreed_gap_m"] = gaps.min(axis=1).clip(lower=0) + gaps.max(axis=1).clip(upper=0)
    df["verdict"] = "No clear call"
    df.loc[df["agreed_gap_m"] > typical_miss, "verdict"] = "Bargain"
    df.loc[df["agreed_gap_m"] < -typical_miss, "verdict"] = "Overpaid"
    df.loc[(df["verdict"] == "Overpaid") & (df["games"] < MISSED_TIME_GAMES), "verdict"] = "Missed time"
    r2 = 1 - (vets["market_gap_m"] ** 2).sum() / ((vets["salary_m"] - vets["salary_m"].mean()) ** 2).sum()
    return df, {"typical_miss_m": typical_miss, "r2": r2, "price_per_vorp_m": price}


if __name__ == "__main__":
    results, info = score(load_sample())
    results = results.sort_values("agreed_gap_m", ascending=False).round(3)
    with sqlite3.connect(DATA / "nba.db") as con:
        results.to_sql("player_value", con, if_exists="replace", index=False)
    results.to_csv(DATA / "processed" / "value_results.csv", index=False)
    print({k: round(float(v), 2) for k, v in info.items()})
    print(results.groupby(["contract_group", "verdict"]).size().unstack(fill_value=0))
