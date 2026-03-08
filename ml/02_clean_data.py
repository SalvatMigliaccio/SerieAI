"""
Step 2 — Clean & merge all raw CSVs into one master Parquet file.

football-data.co.uk column reference (Serie A / I1.csv):
  Div, Date, HomeTeam, AwayTeam, FTHG, FTAG, FTR, HTHG, HTAG, HTR,
  Referee, HS, AS, HST, AST, HF, AF, HC, AC, HY, AY, HR, AR,
  B365H, B365D, B365A  (Bet365 closing odds – very valuable feature!)

Output: data/processed/matches_clean.parquet

Usage:
    python ml/02_clean_data.py
"""
import re
import pandas as pd
from pathlib import Path

RAW_DIR   = Path(__file__).parent / "data" / "raw"
PROC_DIR  = Path(__file__).parent / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

# Canonical column mapping (different seasons use slightly different names)
COL_MAP = {
    # Identifiers
    "Div":      "div",
    "Date":     "date",
    "Time":     "time",
    "HomeTeam": "home_team",
    "AwayTeam": "away_team",
    # Full-time
    "FTHG": "home_goals",
    "FTAG": "away_goals",
    "FTR":  "result",       # H / D / A
    # Half-time
    "HTHG": "ht_home_goals",
    "HTAG": "ht_away_goals",
    "HTR":  "ht_result",
    # Match stats
    "HS":  "home_shots",
    "AS":  "away_shots",
    "HST": "home_shots_target",
    "AST": "away_shots_target",
    "HC":  "home_corners",
    "AC":  "away_corners",
    "HF":  "home_fouls",
    "AF":  "away_fouls",
    "HY":  "home_yellow",
    "AY":  "away_yellow",
    "HR":  "home_red",
    "AR":  "away_red",
    # Bet365 closing odds (if present)
    "B365H": "odds_home",
    "B365D": "odds_draw",
    "B365A": "odds_away",
    # Fallback odds columns
    "BbAvH": "odds_home",
    "BbAvD": "odds_draw",
    "BbAvA": "odds_away",
}

REQUIRED = ["date", "home_team", "away_team", "home_goals", "away_goals", "result"]


def _parse_date(s: str) -> pd.Timestamp:
    """Handle dd/mm/yy and dd/mm/yyyy formats."""
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return pd.to_datetime(s, format=fmt)
        except Exception:
            pass
    return pd.NaT


def load_season(path: Path, season_label: str) -> pd.DataFrame:
    # Try reading with different encodings
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            df = pd.read_csv(path, encoding=enc, on_bad_lines="skip")
            break
        except Exception:
            continue
    else:
        print(f"  [fail] could not read {path.name}")
        return pd.DataFrame()

    # Drop completely empty rows
    df = df.dropna(how="all")

    # Rename known columns
    rename = {c: COL_MAP[c] for c in df.columns if c in COL_MAP}
    df = df.rename(columns=rename)

    # Check required columns exist
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        print(f"  [warn] {path.name} missing columns: {missing}")
        return pd.DataFrame()

    df["season"] = season_label

    # Parse date
    df["date"] = df["date"].astype(str).apply(_parse_date)
    df = df.dropna(subset=["date"])

    # Numeric coercion
    num_cols = ["home_goals","away_goals","ht_home_goals","ht_away_goals",
                "home_shots","away_shots","home_shots_target","away_shots_target",
                "home_corners","away_corners","home_fouls","away_fouls",
                "home_yellow","away_yellow","home_red","away_red",
                "odds_home","odds_draw","odds_away"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Keep only rows with valid scoreline
    df = df.dropna(subset=["home_goals", "away_goals"])
    df["home_goals"] = df["home_goals"].astype(int)
    df["away_goals"] = df["away_goals"].astype(int)

    # Normalise result (some files use 1/2/X instead of H/D/A)
    if "result" in df.columns:
        df["result"] = df["result"].str.strip().str.upper()
        df["result"] = df["result"].replace({"1": "H", "X": "D", "2": "A"})

    return df


def clean_all():
    csv_files = sorted(RAW_DIR.glob("serie_a_*.csv"))
    if not csv_files:
        print("No raw CSV files found. Run 01_download_data.py first.")
        return

    frames = []
    for path in csv_files:
        # Extract season label from filename: serie_a_0506.csv → 2005/06
        m = re.search(r"(\d{4})\.csv$", path.name)
        code = m.group(1) if m else "unknown"
        season_label = f"20{code[:2]}/{code[2:]}" if code != "unknown" else "unknown"

        df = load_season(path, season_label)
        if df.empty:
            continue

        frames.append(df)
        print(f"  [ok]  {path.name:25s} → {len(df):4d} matches  ({season_label})")

    if not frames:
        print("No data loaded.")
        return

    master = pd.concat(frames, ignore_index=True)
    master = master.sort_values("date").reset_index(drop=True)
    master["match_id"] = master.index   # simple integer ID

    out = PROC_DIR / "matches_clean.parquet"
    master.to_parquet(out, index=False)

    print(f"\nTotal: {len(master):,} matches across {len(frames)} seasons")
    print(f"Date range: {master['date'].min().date()} → {master['date'].max().date()}")
    print(f"Saved → {out}")
    print(f"\nColumns: {list(master.columns)}")


if __name__ == "__main__":
    print("Cleaning & merging raw CSVs…\n")
    clean_all()
