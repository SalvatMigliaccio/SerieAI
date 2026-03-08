"""
prediction_engine.py — Auto-selects ML model if available, else rule-based fallback.
"""
import logging, math, os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

def _find_model() -> Optional[Path]:
    env_path = os.getenv("ML_MODEL_PATH")
    if env_path and Path(env_path).exists():
        return Path(env_path)
    here = Path(__file__).resolve()
    for _ in range(6):
        candidate = here / "ml" / "models" / "ensemble.joblib"
        if candidate.exists():
            return candidate
        here = here.parent
    return None

_ML_PATH = _find_model()
_ML_BUNDLE = None
_ML_META   = None

def _load_ml():
    global _ML_BUNDLE, _ML_META
    if _ML_BUNDLE is not None:
        return _ML_BUNDLE
    if _ML_PATH is None:
        return None
    try:
        import joblib, json
        _ML_BUNDLE = joblib.load(_ML_PATH)
        mp = _ML_PATH.parent / "metadata.json"
        if mp.exists():
            _ML_META = json.loads(mp.read_text())
        logger.info(f"ML model loaded from {_ML_PATH}")
        return _ML_BUNDLE
    except Exception as e:
        logger.warning(f"Could not load ML model: {e}")
        return None

BASE_ELO = {"INT":1820,"MIL":1760,"NAP":1755,"ROM":1710,"COM":1690,"ATA":1700,"LAZ":1685,"JUV":1680,"BOL":1660,"FIO":1640,"TOR":1615,"UDI":1600,"GEN":1590,"PIS":1580,"VER":1555,"CAG":1545,"PAR":1530,"LEC":1510,"CRE":1495,"SAS":1460}
FORM_PTS = {"W":3,"D":1,"L":0}

def _ep(a,b): return 1/(1+10**((b-a)/400))
def _fs(f): return sum(FORM_PTS.get(r,1) for r in f)/(len(f)*3) if f else 0.5
def _poi(lam,k):
    fc=1
    for i in range(2,k+1): fc*=i
    return (lam**k)*math.exp(-lam)/fc
def _o25(xg):  return round(1-sum(_poi(xg,k) for k in range(3)),3)
def _bt(h,a):  return round((1-_poi(h,0))*(1-_poi(a,0)),3)

def _rule(match, hs, as_):
    he = BASE_ELO.get(match.home_team_code,1600)+((getattr(hs,"points",40)-40)*2 if hs else 0)
    ae = BASE_ELO.get(match.away_team_code,1600)+((getattr(as_,"points",40)-40)*2 if as_ else 0)
    bh = _ep(he,ae)+0.08
    fd = (_fs(getattr(hs,"form",[]) if hs else [])-_fs(getattr(as_,"form",[]) if as_ else []))*0.10
    rh=min(max(bh+fd,0.05),0.85); ra=min(max(1-bh-fd,0.05),0.70); rd=0.24+max(0,0.32-abs(he-ae)/1000)
    t=rh+rd+ra; hp=round(rh/t,3); dp=round(rd/t,3); ap=round(1-hp-dp,3)
    hgf=getattr(hs,"goals_per_game",1.5) if hs else 1.5; agf=getattr(as_,"goals_per_game",1.3) if as_ else 1.3
    hga=getattr(hs,"conceded_per_game",1.2) if hs else 1.2; aga=getattr(as_,"conceded_per_game",1.2) if as_ else 1.2
    hxg=max((hgf*0.6+aga*0.4)*(1+fd),0.3); axg=max((agf*0.6+hga*0.4)*(1-fd),0.3)
    conf=min(95,int(50+((max(hp,dp,ap)-0.33)/(0.9-0.33))*45))
    return hp,dp,ap,f"{round(hxg)}-{round(axg)}",_o25(hxg+axg),_bt(hxg,axg),conf,"rule-based-v1.0",12

def _ml(bundle, match, hs, as_):
    import numpy as np
    try:
        def pts(s): return getattr(s,"points",40) if s else 40
        def gf(s):  return getattr(s,"goals_per_game",1.4) if s else 1.4
        def ga(s):  return getattr(s,"conceded_per_game",1.2) if s else 1.2
        def wr(s):  return getattr(s,"won",0)/max(getattr(s,"played",1),1) if s else 0.33
        def dr(s):  return getattr(s,"drawn",0)/max(getattr(s,"played",1),1) if s else 0.25
        def fp(s):
            f=getattr(s,"form",[]) if s else []
            return sum(FORM_PTS.get(r,1) for r in f)/max(len(f),1) if f else 1.0
        he=BASE_ELO.get(match.home_team_code,1600)+(pts(hs)-40)*2
        ae=BASE_ELO.get(match.away_team_code,1600)+(pts(as_)-40)*2
        nan=float("nan")
        X=np.array([[he,ae,he-ae,_ep(he+100,ae),gf(hs),ga(hs),fp(hs),wr(hs),dr(hs),gf(hs)*0.35,gf(hs)*0.4,gf(as_),ga(as_),fp(as_),wr(as_),dr(as_),gf(as_)*0.35,gf(as_)*0.4,gf(hs),ga(hs),fp(hs),wr(hs),gf(as_),ga(as_),fp(as_),wr(as_),gf(hs)-gf(as_),ga(hs)-ga(as_),fp(hs)-fp(as_),(gf(hs)-ga(hs)*0.5)-(gf(as_)-ga(as_)*0.5),0.0,gf(hs)-gf(as_),nan,nan,nan,nan,0,nan,nan,nan,nan,nan,nan,nan]],dtype=float)
        Xi=bundle["imputer"].transform(X)
        def pred(task):
            m=bundle["models"][task]
            return m["meta_lr"].predict_proba(np.hstack([m["xgb"].predict_proba(Xi),m["lgb"].predict_proba(Xi)]))[0]
        p1=pred("result"); p2=pred("ou25"); p3=pred("btts")
        hp,dp=round(float(p1[0]),3),round(float(p1[1]),3); ap=round(1-hp-dp,3)
        hxg=max((gf(hs)*0.6+ga(as_)*0.4),0.3); axg=max((gf(as_)*0.6+ga(hs)*0.4),0.3)
        conf=min(95,int(50+((max(hp,dp,ap)-0.33)/(0.9-0.33))*45))
        ver=(_ML_META or {}).get("model_version","xgb-lgb-ensemble-v1.0")
        nf=len((_ML_META or {}).get("feature_cols",[]) or [])+1 or 40
        return hp,dp,ap,f"{round(hxg)}-{round(axg)}",round(float(p2[1]),3),round(float(p3[1]),3),conf,ver,nf
    except Exception as e:
        logger.error(f"ML predict failed: {e}"); return None

def predict_match(match, home_stats, away_stats):
    from app.models.schemas import Prediction
    bundle=_load_ml()
    if bundle:
        r=_ml(bundle,match,home_stats,away_stats)
        if r: hp,dp,ap,score,o25,btts,conf,ver,nf=r
        else: hp,dp,ap,score,o25,btts,conf,ver,nf=_rule(match,home_stats,away_stats)
    else:
        hp,dp,ap,score,o25,btts,conf,ver,nf=_rule(match,home_stats,away_stats)
    return Prediction(match_id=match.match_id,home_team=match.home_team,away_team=match.away_team,home_win_probability=hp,draw_probability=dp,away_win_probability=ap,predicted_score=score,over25_probability=o25,btts_probability=btts,confidence=conf,model_version=ver,features_used=nf,created_at=datetime.utcnow())
