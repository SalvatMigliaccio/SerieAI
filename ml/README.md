# SerieAI — ML Pipeline

Pipeline in 6 step per addestrare il modello XGBoost + LightGBM ensemble.

## Setup

```bash
cd ml
pip install -r requirements.txt
```

## Esecuzione (in ordine)

### Step 1 — Scarica dati storici
```bash
python 01_download_data.py
```
Scarica 20 stagioni di Serie A (2005/06 → 2024/25) da **football-data.co.uk**.
Output: `data/raw/serie_a_YYRR.csv` (~20 file CSV, ~5MB totale)

### Step 2 — Pulizia e merge
```bash
python 02_clean_data.py
```
Unifica tutti i CSV, normalizza colonne, gestisce encoding.
Output: `data/processed/matches_clean.parquet` (~7,600 partite)

### Step 3 — Feature engineering
```bash
python 03_feature_engineering.py
```
Genera 40+ feature per partita (ELO, forma rolling, H2H, stanchezza, quote implicite).
⚠️ Questo step è lento (~10-30 min su CPU) perché calcola finestre rolling per ogni partita.
Output: `data/processed/features.parquet`

### Step 4 — Training
```bash
python 04_train_model.py
```
Addestra XGBoost + LightGBM + Logistic Regression (meta-learner) su 3 target:
- `result` (1X2): Home win / Draw / Away win
- `ou25` (Over/Under 2.5 gol)
- `btts` (Both Teams To Score)

Split: 80% train / 20% test (chronological, no data leakage).
Output: `models/ensemble.joblib` + `models/metadata.json`

**Target accuracy attesa: 62–66% (1X2)**

### Step 5 — Integrazione con il backend
Il file `05_inference_adapter.py` è già stato copiato in
`backend/app/services/prediction_engine_ml.py`.

Il backend (`prediction_engine.py`) rileva automaticamente il modello:
```
seriea-prediction/
├── ml/
│   └── models/
│       └── ensemble.joblib   ← il backend lo trova qui automaticamente
└── backend/
    └── app/services/prediction_engine.py
```

Non serve modificare nulla nel backend: se il file esiste, usa il modello ML;
altrimenti usa il fallback rule-based.

### Step 6 — Valutazione
```bash
python 06_evaluate.py
```
Produce report completo con accuracy, confusion matrix, metriche per stagione.
Output: `models/evaluation_report.txt` + `models/evaluation_report.json`

---

## Feature del modello (40 feature)

| Gruppo              | Feature                                              |
|---------------------|------------------------------------------------------|
| ELO                 | home_elo, away_elo, elo_diff, elo_win_prob           |
| Forma last 5 (home) | gf_avg, ga_avg, pts_avg, win_rate, draw_rate, xg_avg |
| Forma last 5 (away) | stesse feature per la squadra ospite                 |
| Forma last 10       | gf_avg, ga_avg, pts_avg, win_rate (home + away)      |
| Differenziali       | f5_gf_diff, f5_pts_diff, f10_pts_diff, …             |
| Head-to-Head        | h2h_home_wins, h2h_draws, h2h_avg_goals              |
| Stanchezza          | home_days_rest, away_days_rest, rest_diff            |
| Quote mercato       | imp_home_norm, imp_draw_norm, imp_away_norm          |

---

## Architettura ensemble

```
         XGBoost (500 trees)   ──┐
                                  ├─→ Logistic Regression (meta-learner)
         LightGBM (500 trees)  ──┘
```

---

## Note sulla qualità dei dati

- Le stagioni più vecchie (pre-2012) non hanno le colonne `shots_on_target`
  e `odds`: queste feature vengono imputate con la mediana.
- Le quote Bet365 (`B365H/D/A`) sono disponibili dal 2005/06 in poi.
- L'ELO viene calcolato dinamicamente dall'inizio del dataset (cold-start
  nelle prime ~200 partite, filtrate fuori dal training).
