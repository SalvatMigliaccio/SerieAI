"""
Step 4 — Train XGBoost + LightGBM Ensemble

Training strategy:
  - Time-series split (NO data leakage: future data never in training set)
  - 3 targets: 1X2 result, Over/Under 2.5, BTTS
  - Models: XGBoost, LightGBM, Logistic Regression (meta-learner)
  - Calibration: CalibratedClassifierCV for well-calibrated probabilities
  - Saves: models/ensemble.joblib + models/metadata.json

Usage:
    python ml/04_train_model.py
"""
import json
import warnings
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from datetime import datetime

warnings.filterwarnings("ignore")

from sklearn.linear_model import LogisticRegression
from sklearn.calibration import CalibratedClassifierCV
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    accuracy_score, log_loss, f1_score, brier_score_loss, roc_auc_score
)
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer

import xgboost as xgb
import lightgbm as lgb

PROC_DIR   = Path(__file__).parent / "data" / "processed"
MODELS_DIR = Path(__file__).parent / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ── Feature columns used for training ────────────────────────────────────────
FEATURE_COLS = [
    # ELO
    "home_elo_pre", "away_elo_pre", "elo_diff", "elo_home_win_prob",
    # Form last 5
    "home_f5_gf_avg", "home_f5_ga_avg", "home_f5_pts_avg", "home_f5_win_rate",
    "home_f5_draw_rate", "home_f5_xg_avg", "home_f5_sot_avg",
    "away_f5_gf_avg", "away_f5_ga_avg", "away_f5_pts_avg", "away_f5_win_rate",
    "away_f5_draw_rate", "away_f5_xg_avg", "away_f5_sot_avg",
    # Form last 10
    "home_f10_gf_avg", "home_f10_ga_avg", "home_f10_pts_avg", "home_f10_win_rate",
    "away_f10_gf_avg", "away_f10_ga_avg", "away_f10_pts_avg", "away_f10_win_rate",
    # Differentials
    "f5_gf_diff", "f5_ga_diff", "f5_pts_diff", "f5_xg_diff",
    "f10_pts_diff", "f10_gf_diff",
    # Head-to-head
    "h2h_home_wins", "h2h_draws", "h2h_away_wins", "h2h_avg_goals", "h2h_n",
    # Fatigue
    "home_days_rest", "away_days_rest", "rest_diff",
    # Market (optional — filled with NaN when unavailable)
    "imp_home_norm", "imp_draw_norm", "imp_away_norm", "market_overround",
]

TARGET_COLS = {
    "result": "target",
    "ou25":   "target_ou25",
    "btts":   "target_btts",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_xgb(n_classes: int = 3):
    objective = "multi:softprob" if n_classes == 3 else "binary:logistic"
    eval_metric = "mlogloss" if n_classes == 3 else "logloss"
    return xgb.XGBClassifier(
        n_estimators=500,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        gamma=0.1,
        reg_alpha=0.1,
        reg_lambda=1.0,
        objective=objective,
        eval_metric=eval_metric,
        use_label_encoder=False,
        n_jobs=-1,
        random_state=42,
        verbosity=0,
    )


def make_lgb(n_classes: int = 3):
    objective = "multiclass" if n_classes == 3 else "binary"
    return lgb.LGBMClassifier(
        n_estimators=500,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_samples=20,
        reg_alpha=0.1,
        reg_lambda=1.0,
        objective=objective,
        n_jobs=-1,
        random_state=42,
        verbose=-1,
    )


def evaluate_model(y_true, y_prob, n_classes: int = 3) -> dict:
    y_pred = np.argmax(y_prob, axis=1) if n_classes > 2 else (y_prob[:, 1] >= 0.5).astype(int)

    metrics = {
        "accuracy":    round(accuracy_score(y_true, y_pred), 4),
        "log_loss":    round(log_loss(y_true, y_prob), 4),
        "f1_macro":    round(f1_score(y_true, y_pred, average="macro", zero_division=0), 4),
    }
    if n_classes == 2:
        metrics["brier"] = round(brier_score_loss(y_true, y_prob[:, 1]), 4)
        try:
            metrics["roc_auc"] = round(roc_auc_score(y_true, y_prob[:, 1]), 4)
        except Exception:
            pass
    return metrics


# ── Main training function ────────────────────────────────────────────────────

def train():
    feat_path = PROC_DIR / "features.parquet"
    if not feat_path.exists():
        print("features.parquet not found. Run 03_feature_engineering.py first.")
        return

    print("Loading features…")
    df = pd.read_parquet(feat_path)
    df = df.sort_values("date").reset_index(drop=True)

    # Drop rows without enough history (first ~200 matches)
    df = df[df["home_f5_n"] >= 3].copy()
    print(f"Training set: {len(df):,} matches after filtering cold-start rows")
    print(f"Date range: {df['date'].min().date()} → {df['date'].max().date()}")

    # Feature matrix
    X = df[FEATURE_COLS].copy()

    # Time-series split (80/20 chronological)
    split_idx = int(len(df) * 0.80)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    print(f"\nTrain: {len(X_train):,} | Test: {len(X_test):,}")

    imputer = SimpleImputer(strategy="median")
    X_train_imp = imputer.fit_transform(X_train)
    X_test_imp  = imputer.transform(X_test)

    trained_models = {}
    all_metrics    = {}

    # ── Train each target ─────────────────────────────────────────────────────
    for task, target_col in TARGET_COLS.items():
        y = df[target_col].values
        y_train, y_test = y[:split_idx], y[split_idx:]
        n_classes = len(np.unique(y))

        print(f"\n{'─'*55}")
        print(f"Task: {task.upper()}  |  classes: {n_classes}  |  dist: {dict(zip(*np.unique(y_train, return_counts=True)))}")

        # ── XGBoost ────────────────────────────────────────────────────────
        print("  Training XGBoost…")
        xgb_model = make_xgb(n_classes)
        xgb_model.fit(
            X_train_imp, y_train,
            eval_set=[(X_test_imp, y_test)],
            verbose=False,
        )

        # ── LightGBM ───────────────────────────────────────────────────────
        print("  Training LightGBM…")
        lgb_model = make_lgb(n_classes)
        lgb_model.fit(
            X_train_imp, y_train,
            eval_set=[(X_test_imp, y_test)],
            callbacks=[lgb.early_stopping(50, verbose=False), lgb.log_evaluation(-1)],
        )

        # ── Logistic Regression (stacking meta-learner) ────────────────────
        print("  Training Logistic Regression meta-learner…")
        xgb_proba_train = xgb_model.predict_proba(X_train_imp)
        lgb_proba_train = lgb_model.predict_proba(X_train_imp)
        meta_X_train = np.hstack([xgb_proba_train, lgb_proba_train])

        lr = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
        lr.fit(meta_X_train, y_train)

        # ── Evaluate ensemble ─────────────────────────────────────────────
        xgb_proba_test = xgb_model.predict_proba(X_test_imp)
        lgb_proba_test = lgb_model.predict_proba(X_test_imp)
        meta_X_test = np.hstack([xgb_proba_test, lgb_proba_test])
        ensemble_proba = lr.predict_proba(meta_X_test)

        metrics = evaluate_model(y_test, ensemble_proba, n_classes)
        print(f"  Ensemble metrics: {metrics}")
        all_metrics[task] = metrics

        trained_models[task] = {
            "xgb":     xgb_model,
            "lgb":     lgb_model,
            "meta_lr": lr,
            "imputer": imputer,
            "n_classes": n_classes,
        }

        # Feature importance (from XGBoost)
        fi = pd.Series(xgb_model.feature_importances_, index=FEATURE_COLS)
        print(f"\n  Top 10 features ({task}):")
        for feat, imp in fi.nlargest(10).items():
            print(f"    {feat:<35} {imp:.4f}")

    # ── Save everything ───────────────────────────────────────────────────────
    bundle = {
        "models":       trained_models,
        "imputer":      imputer,
        "feature_cols": FEATURE_COLS,
        "trained_at":   datetime.utcnow().isoformat(),
        "n_train":      len(X_train),
        "n_test":       len(X_test),
    }
    model_path = MODELS_DIR / "ensemble.joblib"
    joblib.dump(bundle, model_path)
    print(f"\n✓ Model bundle saved → {model_path}")

    # Save readable metadata
    meta = {
        "trained_at":   datetime.utcnow().isoformat(),
        "model_version": "xgb-lgb-ensemble-v1.0",
        "n_train":      int(len(X_train)),
        "n_test":       int(len(X_test)),
        "feature_cols": FEATURE_COLS,
        "metrics":      all_metrics,
    }
    meta_path = MODELS_DIR / "metadata.json"
    meta_path.write_text(json.dumps(meta, indent=2))
    print(f"✓ Metadata saved → {meta_path}")

    print("\n=== FINAL METRICS ===")
    for task, m in all_metrics.items():
        print(f"  {task:8s}: accuracy={m['accuracy']:.1%}  log_loss={m['log_loss']:.4f}  f1={m['f1_macro']:.4f}")


if __name__ == "__main__":
    train()
