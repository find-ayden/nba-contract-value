-- Run from the project folder: sqlite3 -header -column data/nba.db < sql/explore.sql

-- 1. What does one win share cost, by contract group?
SELECT p.contract_group,
       COUNT(*)                                        AS players,
       ROUND(AVG(s.salary) / 1e6, 1)                   AS avg_salary_m,
       ROUND(SUM(s.salary) / SUM(t.win_shares) / 1e6, 2) AS cost_per_win_share_m
FROM players p
JOIN salaries s USING (player_id)
JOIN stats t    USING (player_id)
GROUP BY p.contract_group
ORDER BY cost_per_win_share_m;

-- 2. The 10 highest-paid players and what they produced
SELECT p.name, p.team, ROUND(s.salary / 1e6, 1) AS salary_m, t.games, t.win_shares
FROM salaries s
JOIN players p USING (player_id)
JOIN stats t   USING (player_id)
ORDER BY s.salary DESC
LIMIT 10;

-- 3. Players with the most minutes but no salary on file (a data gap to know about)
SELECT p.name, p.team, t.games, ROUND(t.minutes) AS minutes
FROM stats t
JOIN players p       USING (player_id)
LEFT JOIN salaries s USING (player_id)
WHERE s.player_id IS NULL
ORDER BY t.minutes DESC
LIMIT 10;
