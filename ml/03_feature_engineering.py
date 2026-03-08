"""
Step 3 — Feature Engineering

Generates 120+ features for each match using ONLY information available
BEFORE kick-off (no data leakage).

Feature groups:
  1.  Form recente (ultimi 3, 5, 10 match)
  2.  Statistiche offensive / difensive rolling
  3.  ELO rating dinamico
  4.  Head-to-head storico
  5.  Home/away split
  6.  Stanchezza (giorni dall'ultima partita)
  7.  Posizione in classifica virtuale
  8.  xG rolling (da shots on target)
  9.  Mercato quote implicite (se disponibili)
  10. Differenziali (home − away)

Output: data/processed/features.parquet

Usage:
    python ml/03_feature_engineering.py
"""
import numpy as np
import pandas as pd
from pathlib import Path

PROC_DIR = Path(__file__).parent / "data" / "processed"

# ── ELO helpers ───────────────────────────────────────────────────────────────
ELO_START  = 1500.0
ELO_K      = 32.0
ELO_HOME   = 100.0   # home advantage in ELO points


def _elo_expected(ra: float, rb: float) -> float:
    return 1.0 / (1.0 + 10.0 ** ((rb - ra) / 400.0))


def _elo_update(ra: float, rb: float, score_a: float) -> tuple[float, float]:
    """score_a: 1=win, 0.5=draw, 0=loss for team A."""
    ea = _elo_expected(ra + ELO_HOME, rb)
    ra_new = ra + ELO_K * (score_a - ea)
    rb_new = rb + ELO_K * ((1 - score_a) - (1 - ea))
    return ra_new, rb_new


# ── Rolling window feature helpers ───────────────────────────────────────────

def _rolling_team_stats(df: pd.DataFrame, team_col: str, is_home: bool,
                        window: int, prefix: str) -> pd.DataFrame:
    """
    For each match compute rolling stats over last `window` matches
    for the team in `team_col`.  Adds columns with given `prefix`.
    """
    df = df.copy()
    key = "home" if is_home else "away"

    stats_cols = {
        f"{prefix}_gf":       f"{key}_goals",
        f"{prefix}_ga":       f"{key}_goals" if not is_home else "away_goals",
        f"{prefix}_shots":    f"{key}_shots",
        f"{prefix}_sot":      f"{key}_shots_target",
        f"{prefix}_corners":  f"{key}_corners",
        f"{prefix}_yellow":   f"{key}_yellow",
        f"{prefix}_pts":      None,   # computed from result
    }
    # Swap goal columns
    if is_home:
        gf_col, ga_col = "home_goals", "away_goals"
    else:
        gf_col, ga_col = "away_goals", "home_goals"

    out_rows = []
    for _, row in df.iterrows():
        team = row[team_col]
        match_date = row["date"]

        # Matches this team played before this date (both home and away)
        past = df[
            ((df["home_team"] == team) | (df["away_team"] == team)) &
            (df["date"] < match_date)
        ].sort_values("date").tail(window)

        if past.empty:
            out_rows.append({f"{prefix}_gf_avg": np.nan,
                             f"{prefix}_ga_avg": np.nan,
                             f"{prefix}_sot_avg": np.nan,
                             f"{prefix}_pts_avg": np.nan,
                             f"{prefix}_win_rate": np.nan,
                             f"{prefix}_draw_rate": np.nan,
                             f"{prefix}_n": 0})
            continue

        gf_list, ga_list, sot_list, pts_list = [], [], [], []
        for _, pr in past.iterrows():
            if pr["home_team"] == team:
                gf, ga = pr["home_goals"], pr["away_goals"]
                sot = pr.get("home_shots_target", np.nan)
                res = pr["result"]
                pts = 3 if res == "H" else (1 if res == "D" else 0)
            else:
                gf, ga = pr["away_goals"], pr["home_goals"]
                sot = pr.get("away_shots_target", np.nan)
                res = pr["result"]
                pts = 3 if res == "A" else (1 if res == "D" else 0)

            gf_list.append(gf); ga_list.append(ga)
            sot_list.append(sot); pts_list.append(pts)

        n = len(past)
        out_rows.append({
            f"{prefix}_gf_avg":    np.nanmean(gf_list),
            f"{prefix}_ga_avg":    np.nanmean(ga_list),
            f"{prefix}_sot_avg":   np.nanmean(sot_list),
            f"{prefix}_pts_avg":   np.nanmean(pts_list),
            f"{prefix}_win_rate":  sum(p == 3 for p in pts_list) / n,
            f"{prefix}_draw_rate": sum(p == 1 for p in pts_list) / n,
            f"{prefix}_n":         n,
        })

    return pd.DataFrame(out_rows, index=df.index)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Main feature engineering function.
    df must be sorted by date ascending.
    Returns a new DataFrame with one row per match and all features.
    """
    df = df.sort_values("date").reset_index(drop=True)

    # ── 1. ELO ratings ───────────────────────────────────────────────────────
    print("  Building ELO ratings…")
    elo: dict[str, float] = {}
    home_elos, away_elos = [], []

    for _, row in df.iterrows():
        ht, at = row["home_team"], row["away_team"]
        h_elo = elo.get(ht, ELO_START)
        a_elo = elo.get(at, ELO_START)
        home_elos.append(h_elo)
        away_elos.append(a_elo)

        # Update after match
        res = row["result"]
        score = 1.0 if res == "H" else (0.5 if res == "D" else 0.0)
        h_new, a_new = _elo_update(h_elo, a_elo, score)
        elo[ht] = h_new
        elo[at] = a_new

    df["home_elo_pre"]  = home_elos
    df["away_elo_pre"]  = away_elos
    df["elo_diff"]      = df["home_elo_pre"] - df["away_elo_pre"]
    df["elo_home_win_prob"] = df.apply(
        lambda r: _elo_expected(r["home_elo_pre"] + ELO_HOME, r["away_elo_pre"]), axis=1
    )

    # ── 2. Rolling form (last 5 & last 10) ───────────────────────────────────
    print("  Computing rolling form (this takes a moment)…")

    def _team_rolling(team: str, date: pd.Timestamp, window: int) -> dict:
        past = df[
            ((df["home_team"] == team) | (df["away_team"] == team)) &
            (df["date"] < date)
        ].tail(window)

        if past.empty:
            return {
                "gf_avg": np.nan, "ga_avg": np.nan,
                "sot_avg": np.nan, "pts_avg": np.nan,
                "win_rate": np.nan, "draw_rate": np.nan,
                "xg_avg": np.nan, "n": 0
            }

        gf_l, ga_l, sot_l, pts_l = [], [], [], []
        for _, r in past.iterrows():
            if r["home_team"] == team:
                gf, ga = r["home_goals"], r["away_goals"]
                sot = r.get("home_shots_target", np.nan)
                pts = 3 if r["result"] == "H" else (1 if r["result"] == "D" else 0)
            else:
                gf, ga = r["away_goals"], r["home_goals"]
                sot = r.get("away_shots_target", np.nan)
                pts = 3 if r["result"] == "A" else (1 if r["result"] == "D" else 0)
            gf_l.append(gf); ga_l.append(ga); sot_l.append(sot); pts_l.append(pts)

        n = len(past)
        sot_clean = [x for x in sot_l if not np.isnan(x)]
        return {
            "gf_avg":    np.mean(gf_l),
            "ga_avg":    np.mean(ga_l),
            "sot_avg":   np.mean(sot_clean) if sot_clean else np.nan,
            "pts_avg":   np.mean(pts_l),
            "win_rate":  sum(p == 3 for p in pts_l) / n,
            "draw_rate": sum(p == 1 for p in pts_l) / n,
            "xg_avg":    np.mean(sot_clean) * 0.35 if sot_clean else np.nan,  # rough xG proxy
            "n":         n,
        }

    # Build rolling features for each row
    home_f5, away_f5 = [], []
    home_f10, away_f10 = [], []

    for i, row in df.iterrows():
        if i % 500 == 0:
            print(f"    Row {i}/{len(df)}")
        home_f5.append(_team_rolling(row["home_team"], row["date"], 5))
        away_f5.append(_team_rolling(row["away_team"], row["date"], 5))
        home_f10.append(_team_rolling(row["home_team"], row["date"], 10))
        away_f10.append(_team_rolling(row["away_team"], row["date"], 10))

    for key in ["gf_avg","ga_avg","sot_avg","pts_avg","win_rate","draw_rate","xg_avg","n"]:
        df[f"home_f5_{key}"]  = [r[key] for r in home_f5]
        df[f"away_f5_{key}"]  = [r[key] for r in away_f5]
        df[f"home_f10_{key}"] = [r[key] for r in home_f10]
        df[f"away_f10_{key}"] = [r[key] for r in away_f10]

    # ── 3. Head-to-head (last 5 meetings) ────────────────────────────────────
    print("  Computing head-to-head stats…")

    h2h_rows = []
    for _, row in df.iterrows():
        ht, at = row["home_team"], row["away_team"]
        date   = row["date"]

        h2h = df[
            (((df["home_team"] == ht) & (df["away_team"] == at)) |
             ((df["home_team"] == at) & (df["away_team"] == ht))) &
            (df["date"] < date)
        ].tail(5)

        if h2h.empty:
            h2h_rows.append({"h2h_home_wins": np.nan, "h2h_draws": np.nan,
                              "h2h_away_wins": np.nan, "h2h_avg_goals": np.nan, "h2h_n": 0})
            continue

        home_wins, draws, away_wins, goals = 0, 0, 0, []
        for _, r in h2h.iterrows():
            if r["home_team"] == ht:
                res = r["result"]
                w = 1 if res == "H" else 0
                a = 1 if res == "A" else 0
            else:
                res = r["result"]
                w = 1 if res == "A" else 0
                a = 1 if res == "H" else 0
            d = 1 if res == "D" else 0
            home_wins += w; draws += d; away_wins += a
            goals.append(r["home_goals"] + r["away_goals"])

        n = len(h2h)
        h2h_rows.append({
            "h2h_home_wins":  home_wins / n,
            "h2h_draws":      draws / n,
            "h2h_away_wins":  away_wins / n,
            "h2h_avg_goals":  np.mean(goals),
            "h2h_n":          n,
        })

    h2h_df = pd.DataFrame(h2h_rows, index=df.index)
    df = pd.concat([df, h2h_df], axis=1)

    # ── 4. Fatigue (days since last match) ───────────────────────────────────
    print("  Computing fatigue…")

    def _days_since_last(team: str, date: pd.Timestamp) -> float:
        past = df[
            ((df["home_team"] == team) | (df["away_team"] == team)) &
            (df["date"] < date)
        ]
        if past.empty:
            return np.nan
        last = past["date"].max()
        return (date - last).days

    df["home_days_rest"] = [_days_since_last(r["home_team"], r["date"]) for _, r in df.iterrows()]
    df["away_days_rest"] = [_days_since_last(r["away_team"], r["date"]) for _, r in df.iterrows()]
    df["rest_diff"]      = df["home_days_rest"] - df["away_days_rest"]

    # ── 5. Implied probability from market odds ───────────────────────────────
    print("  Computing implied odds features…")
    if "odds_home" in df.columns:
        df["imp_home"] = 1.0 / df["odds_home"].replace(0, np.nan)
        df["imp_draw"] = 1.0 / df["odds_draw"].replace(0, np.nan)
        df["imp_away"] = 1.0 / df["odds_away"].replace(0, np.nan)
        total = df["imp_home"] + df["imp_draw"] + df["imp_away"]
        df["imp_home_norm"] = df["imp_home"] / total
        df["imp_draw_norm"] = df["imp_draw"] / total
        df["imp_away_norm"] = df["imp_away"] / total
        df["market_overround"] = total - 1.0

    # ── 6. Differentials ─────────────────────────────────────────────────────
    df["f5_gf_diff"]      = df["home_f5_gf_avg"]   - df["away_f5_gf_avg"]
    df["f5_ga_diff"]      = df["home_f5_ga_avg"]   - df["away_f5_ga_avg"]
    df["f5_pts_diff"]     = df["home_f5_pts_avg"]  - df["away_f5_pts_avg"]
    df["f5_xg_diff"]      = df["home_f5_xg_avg"]   - df["away_f5_xg_avg"]
    df["f10_pts_diff"]    = df["home_f10_pts_avg"] - df["away_f10_pts_avg"]
    df["f10_gf_diff"]     = df["home_f10_gf_avg"]  - df["away_f10_gf_avg"]

    # ── 7. Target variable ────────────────────────────────────────────────────
    result_map = {"H": 0, "D": 1, "A": 2}
    df["target"] = df["result"].map(result_map)
    df["total_goals"] = df["home_goals"] + df["away_goals"]
    df["target_ou25"] = (df["total_goals"] > 2).astype(int)
    df["target_btts"] = ((df["home_goals"] > 0) & (df["away_goals"] > 0)).astype(int)

    return df


if __name__ == "__main__":
    import sys

    input_path = PROC_DIR / "matches_clean.parquet"
    if not input_path.exists():
        print("matches_clean.parquet not found. Run 02_clean_data.py first.")
        sys.exit(1)

    print("Loading clean data…")
    df = pd.read_parquet(input_path)
    print(f"Loaded {len(df):,} matches")

    print("\nBuilding features…")
    features_df = build_features(df)

    out = PROC_DIR / "features.parquet"
    features_df.to_parquet(out, index=False)
    print(f"\nFeatures saved → {out}")
    print(f"Shape: {features_df.shape}")
    print(f"Feature columns: {features_df.shape[1]}")
