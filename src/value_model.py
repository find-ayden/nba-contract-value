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

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.model_selection import LeaveOneOut, cross_val_predict

from build_database import DATA, MIN_SALARY, VETERAN

MIN_MINUTES = 500
MISSED_TIME_GAMES = 50
MIN_SALARY_M = MIN_SALARY / 1e6  # $ millions
FEATURES = ["ppg", "bpm"]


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


def market_value(df, is_vet):
    """Predict pay from scoring and BPM, learning only from market-priced veterans.

    Each veteran is priced by a model trained on all the other veterans, so nobody's
    own salary influences their estimate.
    """
    model = LinearRegression()
    X, y = df.loc[is_vet, FEATURES], df.loc[is_vet, "salary_m"]
    value = pd.Series(model.fit(X, y).predict(df[FEATURES]), index=df.index)
    value[is_vet] = cross_val_predict(model, X, y, cv=LeaveOneOut())
    return value.clip(lower=MIN_SALARY_M)


def score(df):
    """Add both values, the gaps from actual pay, and a verdict for every player."""
    df = df.copy()
    is_vet = df["contract_group"] == VETERAN
    df["market_value_m"] = market_value(df, is_vet)

    # Split veteran pay above the minimum evenly across the VORP veterans produced.
    vorp = df["vorp"].clip(lower=0)
    price = (df.loc[is_vet, "salary_m"] - MIN_SALARY_M).sum() / vorp[is_vet].sum()
    df["impact_value_m"] = MIN_SALARY_M + price * vorp

    market_gap = df["market_gap_m"] = df["market_value_m"] - df["salary_m"]
    impact_gap = df["impact_gap_m"] = df["impact_value_m"] - df["salary_m"]

    # Use the smaller gap when both estimates point the same way, otherwise zero.
    same_direction = market_gap * impact_gap > 0
    smaller = np.where(market_gap.abs() < impact_gap.abs(), market_gap, impact_gap)
    df["agreed_gap_m"] = np.where(same_direction, smaller, 0)

    # The market model's typical miss. Smaller gaps could just be model error.
    typical_miss = market_gap[is_vet].abs().mean()
    overpaid = df["agreed_gap_m"] < -typical_miss
    df["verdict"] = np.select(  # the first rule that fits wins
        [df["agreed_gap_m"] > typical_miss, overpaid & (df["games"] < MISSED_TIME_GAMES), overpaid],
        ["Bargain", "Missed time", "Overpaid"],
        default="No clear call",
    )
    r2 = r2_score(df.loc[is_vet, "salary_m"], df.loc[is_vet, "market_value_m"])
    return df, {"typical_miss_m": typical_miss, "r2": r2, "price_per_vorp_m": price}


if __name__ == "__main__":
    results, info = score(load_sample())
    results = results.sort_values("agreed_gap_m", ascending=False).round(3)
    with sqlite3.connect(DATA / "nba.db") as con:
        results.to_sql("player_value", con, if_exists="replace", index=False)
    (DATA / "processed").mkdir(exist_ok=True)
    results.to_csv(DATA / "processed" / "value_results.csv", index=False)
    print({k: round(float(v), 2) for k, v in info.items()})
    print(results.groupby(["contract_group", "verdict"]).size().unstack(fill_value=0))
