"""
Step 5 — ML Inference Adapter

Loads the trained ensemble.joblib and exposes the same interface
as the rule-based prediction_engine.py so the FastAPI backend
doesn't need any changes.

Drop this file in backend/app/services/ and set ML_MODEL_PATH in .env.
"""
import json
import math
import logging
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── Try to load the trained model ────────────────────────────────────────────
_DEFAULT_MODEL_PATH = Path(__file__).parent.parent.parent.parent / "ml" / "models" / "ensemble.joblib"

_bundle = None
_meta   = None


def _load_bundle(path: Optional[Path] = None):
    global _bundle, _meta
    if _bundle is not None:
        return _bundle

    candidate = path or _DEFAULT_MODEL_PATH
    if not candidate.exists():
        logger.warning(f"ML model not found at {candidate}. Falling back to rule-based engine.")
        return None

    try:
        import joblib
        _bundle = joblib.load(candidate)

        # Load metadata
        meta_path = candidate.parent / "metadata.json"
        if meta_path.exists():
            _meta = json.loads(meta_path.read_text())

        logger.info(f"ML model loaded from {candidate} (trained {_meta.get('trained_at','?')})")
        return _bundle
    except Exception as e:
        logger.error(f"Failed to load ML model: {e}")
        return None


# ── Rule-based fallback (copied from original prediction_engine.py) ───────────

BASE_ELO = {
    "INT":1820,"MIL":1760,"NAP":1755,"ROM":1710,"COM":1690,
    "ATA":1700,"LAZ":1685,"JUV":1680,"BOL":1660,"FIO":1640,
    "TOR":1615,"UDI":1600,"GEN":1590,"PIS":1580,"VER":1555,
    "CAG":1545,"PAR":1530,"LEC":1510,"CRE":1495,"SAS":1460,
}
FORM_PTS = {"W":3,"D":1,"L":0}

def _elo_win_prob(a, b): return 1/(1+10**((b-a)/400))
def _form_score(form): return sum(FORM_PTS.get(r,1) for r in form)/(len(form)*3) if form else 0.5
def _poisson_prob(lam, k):
    f=1
    for i in range(2,k+1): f*=i
    return (lam**k)*math.exp(-lam)/f
def _over25(xg): return round(1-sum(_poisson_prob(xg,k) for k in range(3)),3)
def _btts(hxg,axg): return round((1-_poisson_prob(hxg,0))*(1-_poisson_prob(axg,0)),3)

def _rule_based_predict(match, home_stats, away_stats):
    hc = match.home_team_code
    ac = match.away_team_code
    h_elo = BASE_ELO.get(hc,1600) + ((getattr(home_stats,"points",40)-40)*2 if home_stats else 0)
    a_elo = BASE_ELO.get(ac,1600) + ((getattr(away_stats,"points",40)-40)*2 if away_stats else 0)
    
    base_h = _elo_win_prob(h_elo,a_elo)+0.08
    hf = _form_score(getattr(home_stats,"form",[]) if home_stats else [])
    af = _form_score(getattr(away_stats,"form",[]) if away_stats else [])
    fd = (hf-af)*0.15  # Aumentato per più variabilità
    
    raw_h = min(max(base_h+fd,0.05),0.90)
    raw_a = min(max(1-base_h-fd,0.05),0.85)
    
    # Pareggio variabile basato su ELO
    elo_diff = abs(h_elo-a_elo)
    if elo_diff < 50:
        base_draw = 0.35
    elif elo_diff < 100:
        base_draw = 0.28
    elif elo_diff > 200:
        base_draw = 0.18
    else:
        base_draw = 0.25
    
    raw_d = base_draw + max(0, 0.10 - elo_diff/2000)
    
    tot = raw_h+raw_d+raw_a
    hp = round(raw_h/tot,3)
    dp = round(raw_d/tot,3)
    ap = round(1-hp-dp,3)
    
    # xG migliorato
    hgf = getattr(home_stats,"goals_per_game",1.5) if home_stats else 1.5
    agf = getattr(away_stats,"goals_per_game",1.3) if away_stats else 1.3
    hga = getattr(home_stats,"conceded_per_game",1.2) if home_stats else 1.2
    aga = getattr(away_stats,"conceded_per_game",1.2) if away_stats else 1.2
    
    hxg_base = (hgf*0.55 + aga*0.45)
    hxg_form_boost = fd * 0.8
    hxg = max(hxg_base * (1 + hxg_form_boost), 0.3)
    
    axg_base = (agf*0.50 + hga*0.50) * 0.92
    axg_form_boost = -fd * 0.8
    axg = max(axg_base * (1 + axg_form_boost), 0.2)
    
    if elo_diff > 150:
        if h_elo > a_elo:
            hxg *= 1.15
            axg *= 0.85
        else:
            axg *= 1.10
            hxg *= 0.90
    
    hxg = min(max(hxg, 0.4), 3.5)
    axg = min(max(axg, 0.3), 3.0)
    
    def smart_round(xg):
        base = int(xg)
        decimal = xg - base
        if decimal >= 0.65:
            return base + 1
        elif decimal >= 0.35:
            return base + (1 if (base + decimal) > (base + 0.5) else 0)
        else:
            return base
    
    hxg_rounded = smart_round(hxg)
    axg_rounded = smart_round(axg)
    
    maxp = max(hp,dp,ap)
    conf = min(95,int(50+((maxp-0.33)/(0.85-0.33))*45))
    
    return hp,dp,ap,f"{hxg_rounded}-{axg_rounded}",_over25(hxg+axg),_btts(hxg,axg),conf,"rule-based-v2.0",15


# ── ML-based predict ─────────────────────────────────────────────────────────

def _build_feature_vector(match, home_stats, away_stats) -> np.ndarray:
    """
    Builds the same feature vector structure used during training.
    Uses current-season standings as a proxy for rolling stats when
    full historical data isn't available at inference time.
    """
    hs = home_stats
    as_ = away_stats

    def pts(s): return getattr(s,"points",40) if s else 40
    def gf(s):  return getattr(s,"goals_per_game",1.4) if s else 1.4
    def ga(s):  return getattr(s,"conceded_per_game",1.2) if s else 1.2
    def wr(s):  return getattr(s,"won",0)/max(getattr(s,"played",1),1) if s else 0.33
    def dr(s):  return getattr(s,"drawn",0)/max(getattr(s,"played",1),1) if s else 0.25
    def form_pts_avg(s):
        f = getattr(s,"form",[]) if s else []
        return sum(FORM_PTS.get(r,1) for r in f)/max(len(f),1) if f else 1.0

    hc = match.home_team_code
    ac = match.away_team_code
    h_elo = BASE_ELO.get(hc,1600) + (pts(hs)-40)*2
    a_elo = BASE_ELO.get(ac,1600) + (pts(as_)-40)*2
    elo_diff = h_elo - a_elo
    elo_win_prob = _elo_win_prob(h_elo+100, a_elo)

    features = [
        # ELO
        h_elo, a_elo, elo_diff, elo_win_prob,
        # home form last 5 (proxied from season stats)
        gf(hs), ga(hs), form_pts_avg(hs), wr(hs), dr(hs), gf(hs)*0.35, gf(hs)*0.4,
        # away form last 5
        gf(as_), ga(as_), form_pts_avg(as_), wr(as_), dr(as_), gf(as_)*0.35, gf(as_)*0.4,
        # home form last 10 (same proxy)
        gf(hs), ga(hs), form_pts_avg(hs), wr(hs),
        # away form last 10
        gf(as_), ga(as_), form_pts_avg(as_), wr(as_),
        # differentials
        gf(hs)-gf(as_), ga(hs)-ga(as_), form_pts_avg(hs)-form_pts_avg(as_),
        (gf(hs)-ga(hs)*0.5)-(gf(as_)-ga(as_)*0.5), 0.0,
        gf(hs)-gf(as_),
        # h2h (unknown at inference → median imputed)
        np.nan, np.nan, np.nan, np.nan, 0,
        # fatigue (unknown → NaN imputed)
        np.nan, np.nan, np.nan,
        # market odds (unknown → NaN imputed)
        np.nan, np.nan, np.nan, np.nan,
    ]
    return np.array(features, dtype=float).reshape(1, -1)


def _ml_predict(bundle, match, home_stats, away_stats):
    """Use trained ensemble to generate probabilities."""
    try:
        X = _build_feature_vector(match, home_stats, away_stats)

        # Impute
        imputer = bundle["imputer"]
        X_imp   = imputer.transform(X)

        # 1X2 result
        task = bundle["models"]["result"]
        xgb_p = task["xgb"].predict_proba(X_imp)
        lgb_p = task["lgb"].predict_proba(X_imp)
        meta_X = np.hstack([xgb_p, lgb_p])
        proba_1x2 = task["meta_lr"].predict_proba(meta_X)[0]   # [H, D, A]

        # Over/Under 2.5
        task_ou = bundle["models"]["ou25"]
        xgb_ou  = task_ou["xgb"].predict_proba(X_imp)
        lgb_ou  = task_ou["lgb"].predict_proba(X_imp)
        proba_ou = task_ou["meta_lr"].predict_proba(np.hstack([xgb_ou, lgb_ou]))[0]
        over25 = round(float(proba_ou[1]), 3)

        # BTTS
        task_bt = bundle["models"]["btts"]
        xgb_bt  = task_bt["xgb"].predict_proba(X_imp)
        lgb_bt  = task_bt["lgb"].predict_proba(X_imp)
        proba_bt = task_bt["meta_lr"].predict_proba(np.hstack([xgb_bt, lgb_bt]))[0]
        btts = round(float(proba_bt[1]), 3)

        hp = round(float(proba_1x2[0]), 3)
        dp = round(float(proba_1x2[1]), 3)
        ap = round(1 - hp - dp, 3)

        # Predicted score via xG migliorato (più variabile)
        hgf = getattr(home_stats,"goals_per_game",1.4) if home_stats else 1.4
        agf = getattr(away_stats,"goals_per_game",1.3) if away_stats else 1.3
        hga = getattr(home_stats,"conceded_per_game",1.2) if home_stats else 1.2
        aga = getattr(away_stats,"conceded_per_game",1.2) if away_stats else 1.2
        
        # Forma recente
        def form_pts(s):
            f = getattr(s,"form",[]) if s else []
            return sum(FORM_PTS.get(r,1) for r in f)/max(len(f),1) if f else 1.0
        
        hf = form_pts(home_stats)
        af = form_pts(away_stats)
        fd = (hf-af)/3  # Differenziale forma normalizzato
        
        # ELO per boost/penalità
        hc = match.home_team_code
        ac = match.away_team_code
        h_elo = BASE_ELO.get(hc,1600)
        a_elo = BASE_ELO.get(ac,1600)
        elo_diff = h_elo - a_elo
        
        # xG casa: attacco casa + difesa trasferta + forma + ELO
        hxg_base = (hgf*0.55 + aga*0.45)
        hxg_boost = fd * 0.8 + (elo_diff/1000) * 0.5
        hxg = max(hxg_base * (1 + hxg_boost), 0.4)
        
        # xG trasferta: attacco trasferta + difesa casa, penalità trasferta
        axg_base = (agf*0.50 + hga*0.50) * 0.92
        axg_boost = -fd * 0.8 - (elo_diff/1000) * 0.5
        axg = max(axg_base * (1 + axg_boost), 0.3)
        
        # Limita range
        hxg = min(max(hxg, 0.4), 3.5)
        axg = min(max(axg, 0.3), 3.0)
        
        # Smart rounding basato su probabilità
        def smart_round(xg, prob_high):
            base = int(xg)
            decimal = xg - base
            # Se la probabilità di vittoria è alta, arrotonda per eccesso più facilmente
            threshold = 0.55 - (prob_high - 0.5) * 0.3
            return base + 1 if decimal >= threshold else base
        
        hxg_rounded = smart_round(hxg, hp)
        axg_rounded = smart_round(axg, ap)
        score = f"{hxg_rounded}-{axg_rounded}"

        maxp = max(hp, dp, ap)
        conf = min(95, int(50 + ((maxp-0.33)/(0.85-0.33))*45))

        meta_trained = _meta or {}
        model_version = meta_trained.get("model_version", "xgb-lgb-ensemble-v2.0")
        n_features    = len(meta_trained.get("feature_cols", [])) or 40

        return hp, dp, ap, score, over25, btts, conf, model_version, n_features

    except Exception as e:
        logger.error(f"ML inference failed: {e} — falling back to rule-based")
        return None


# ── Public API (same interface as original prediction_engine.py) ──────────────

MODEL_VERSION = "xgb-lgb-ensemble-v1.0"
FEATURES_USED = 40


def predict_match(match, home_stats, away_stats):
    from app.models.schemas import Prediction

    bundle = _load_bundle()

    if bundle:
        result = _ml_predict(bundle, match, home_stats, away_stats)
        if result:
            hp, dp, ap, score, over25, btts, conf, version, n_feat = result
        else:
            hp, dp, ap, score, over25, btts, conf, version, n_feat = \
                _rule_based_predict(match, home_stats, away_stats)
    else:
        hp, dp, ap, score, over25, btts, conf, version, n_feat = \
            _rule_based_predict(match, home_stats, away_stats)

    return Prediction(
        match_id=match.match_id,
        home_team=match.home_team,
        away_team=match.away_team,
        home_win_probability=hp,
        draw_probability=dp,
        away_win_probability=ap,
        predicted_score=score,
        over25_probability=over25,
        btts_probability=btts,
        confidence=conf,
        model_version=version,
        features_used=n_feat,
        created_at=datetime.utcnow(),
    )
