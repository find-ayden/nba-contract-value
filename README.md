# NBA Contract Value, 2025-26

**Which NBA players give their teams the most and least value per dollar?**

**[Explore the interactive Tableau dashboard](https://public.tableau.com/app/profile/ayden.adejobi/viz/PlayerContractValue/NBAContractValue)**

![Best and worst contract value among veterans](dashboard/best_and_worst_value.png)

## Findings

- **Teams pay for scoring.** Among veterans, each extra point per game goes with about $1.8M more salary. Once scoring is accounted for, all-around impact (BPM) has no clear link to pay.
- **Best veteran bargain:** Deni Avdija, worth at least $26M more than the $14.4M salary by both estimates.
- **Most overpaid veteran with 50+ games:** Khris Middleton, worth at least $22M less than the $33.9M salary by both estimates.

## Method

1. **Market value:** a regression on 220 veterans predicts pay from points per game and BPM. Each veteran is priced by a model trained on the other 219, so no one's own salary influences their estimate. It explains 64% of the differences in pay, with a typical miss of $7.4M.
2. **Impact value:** a fixed price per unit of VORP, which measures total impact over the season.
3. **Verdict:** a player is a bargain or an overpay only when both estimates differ from actual salary by more than $7.4M in the same direction. Overpays with under 50 games are labeled "Missed time."

## Data

| Source | What it provides |
|---|---|
| [NBA.com](https://www.nba.com/stats), via [nba_api](https://github.com/swar/nba_api) | Season stats and draft history for 582 players |
| [Kaggle dataset by jacksonparker04](https://www.kaggle.com/datasets/jacksonparker04/nba-player-stats-and-salaries-2018-2026) | Salaries (from ESPN) and advanced stats (from [Basketball-Reference](https://www.basketball-reference.com/)) for 456 players |

The data files are not stored in this repository. The scripts below download and rebuild them.

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/collect_data.py
.venv/bin/python src/build_database.py
.venv/bin/python src/value_model.py
.venv/bin/jupyter lab notebooks/
```

## Files

- `src/collect_data.py` downloads the raw data
- `src/build_database.py` matches players across sources and builds a SQLite database
- `sql/explore.sql` has starter queries
- `notebooks/01_explore.ipynb` checks the data and takes a first look at pay and production
- `src/value_model.py` estimates each player's worth and assigns a verdict
- `src/chart_style.py` holds the colors and formatting the charts share
- `notebooks/02_value_model.ipynb` explains the model, tests it, and shows the rankings

## Limitations

- 126 players have no salary on file. They played 4.8% of league minutes.
- 27 salaries are below the full-season minimum, so they cover only part of a season. They are flagged `partial_season_pay`.
- Other salaries could also be incomplete, such as for players who were bought out and signed elsewhere.
- BPM and VORP come from box scores, so they undercount defense.
- Expensive players lean toward "overpaid" and cheap players toward "bargain" in any model that can't explain all of pay.
- The results cover one season, not the full length of a contract.
- Contract groups are estimated from draft history because the data has no contract terms.
