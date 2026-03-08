"""
Step 6 — Evaluate & produce a model report

Produces:
  - models/evaluation_report.json   (machine-readable metrics)
  - models/evaluation_report.txt    (human-readable)
  - Confusion matrix + calibration curve printed to stdout

Usage:
    python ml/06_evaluate.py
"""
import json
import warnings
import numpy as np
import pandas as pd
import joblib
from pathlib import Path

warnings.filterwarnings("ignore")

from sklearn.metrics import (
    accuracy_score, log_loss, f1_score,
    brier_score_loss, roc_auc_score, confusion_matrix,
    classification_report,
)
from sklearn.calibration import calibration_curve

PROC_DIR   = Path(__file__).parent / "data" / "processed"
MODELS_DIR = Path(__file__).parent / "models"

FEATURE_COLS = json.loads((MODELS_DIR / "metadata.json").read_text())["feature_cols"] \
    if (MODELS_DIR / "metadata.json").exists() else []


def evaluate():
    bundle_path = MODELS_DIR / "ensemble.joblib"
    if not bundle_path.exists():
        print("ensemble.joblib not found. Run 04_train_model.py first.")
        return

    print("Loading model and features…")
    bundle = joblib.load(bundle_path)
    meta   = json.loads((MODELS_DIR / "metadata.json").read_text())

    df = pd.read_parquet(PROC_DIR / "features.parquet")
    df = df.sort_values("date").reset_index(drop=True)
    df = df[df["home_f5_n"] >= 3]

    feat_cols = meta["feature_cols"]
    X = df[feat_cols]

    # Use same 20% test split as training
    split = int(len(df) * 0.80)
    X_test = X.iloc[split:]

    imputer = bundle["imputer"]
    X_test_imp = imputer.transform(X_test)

    report = {"trained_at": meta["trained_at"], "tasks": {}}
    lines  = [
        "=" * 60,
        "SerieAI — Model Evaluation Report",
        f"Model version : {meta['model_version']}",
        f"Trained at    : {meta['trained_at']}",
        f"Train / Test  : {meta['n_train']:,} / {meta['n_test']:,} matches",
        "=" * 60,
    ]

    TARGET_MAP = {"result": ("target", 3), "ou25": ("target_ou25", 2), "btts": ("target_btts", 2)}

    for task, (target_col, n_classes) in TARGET_MAP.items():
        y_test = df[target_col].values[split:]
        task_models = bundle["models"][task]

        xgb_p = task_models["xgb"].predict_proba(X_test_imp)
        lgb_p = task_models["lgb"].predict_proba(X_test_imp)
        meta_X = np.hstack([xgb_p, lgb_p])
        proba = task_models["meta_lr"].predict_proba(meta_X)

        y_pred = np.argmax(proba, axis=1) if n_classes > 2 else (proba[:,1] >= 0.5).astype(int)

        acc = accuracy_score(y_test, y_pred)
        ll  = log_loss(y_test, proba)
        f1  = f1_score(y_test, y_pred, average="macro", zero_division=0)

        task_report = {"accuracy": round(acc,4), "log_loss": round(ll,4), "f1_macro": round(f1,4)}
        if n_classes == 2:
            bs  = brier_score_loss(y_test, proba[:,1])
            auc = roc_auc_score(y_test, proba[:,1])
            task_report["brier_score"] = round(bs,4)
            task_report["roc_auc"]     = round(auc,4)

        report["tasks"][task] = task_report

        lines += [
            "",
            f"── {task.upper()} ──",
            f"  Accuracy    : {acc:.1%}",
            f"  Log Loss    : {ll:.4f}",
            f"  F1 (macro)  : {f1:.4f}",
        ]
        if n_classes == 2:
            lines += [f"  Brier Score : {task_report['brier_score']:.4f}",
                      f"  ROC-AUC     : {task_report['roc_auc']:.4f}"]

        if task == "result":
            labels = ["Home Win", "Draw", "Away Win"]
            cm = confusion_matrix(y_test, y_pred)
            lines.append(f"\n  Confusion Matrix:")
            lines.append(f"  {'':12} " + "  ".join(f"{l:8}" for l in labels))
            for i, row in enumerate(cm):
                lines.append(f"  {labels[i]:12} " + "  ".join(f"{v:8d}" for v in row))

            lines.append(f"\n  Classification Report:")
            cr = classification_report(y_test, y_pred, target_names=labels)
            for l in cr.split("\n"):
                lines.append(f"  {l}")

    # Season-by-season accuracy
    lines += ["", "── ACCURACY BY SEASON ──"]
    if "season" in df.columns:
        for season in df["season"].unique():
            mask = (df["season"] == season).values
            test_mask = mask[split:]
            if test_mask.sum() < 10:
                continue
            y_s = df["target"].values[split:][test_mask]
            X_s = X_test_imp[test_mask]
            xgb_p = bundle["models"]["result"]["xgb"].predict_proba(X_s)
            lgb_p = bundle["models"]["result"]["lgb"].predict_proba(X_s)
            p_s = bundle["models"]["result"]["meta_lr"].predict_proba(np.hstack([xgb_p, lgb_p]))
            acc_s = accuracy_score(y_s, np.argmax(p_s,1))
            lines.append(f"  {season}: {acc_s:.1%}  ({test_mask.sum()} matches)")

    # Save
    (MODELS_DIR / "evaluation_report.json").write_text(json.dumps(report, indent=2))
    report_text = "\n".join(lines)
    (MODELS_DIR / "evaluation_report.txt").write_text(report_text)
    print(report_text)
    print(f"\n✓ Reports saved in {MODELS_DIR}")


if __name__ == "__main__":
    evaluate()
