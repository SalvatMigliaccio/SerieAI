# SerieAI — Prediction Engine

Piattaforma AI per la predizione delle partite di Serie A.
Dati ufficiali da **legaseriea.it**, aggiornamento automatico ogni 6 ore, tracking accuracy predizioni.

---

## Stack

| Layer     | Tecnologia                                      |
|-----------|-------------------------------------------------|
| Backend   | Python · FastAPI · SQLAlchemy (async) · APScheduler |
| Database  | PostgreSQL 16                                   |
| Frontend  | Next.js 14 · TypeScript · React                 |
| Scraping  | httpx · BeautifulSoup4                          |
| ML        | ELO + forma + xG (→ XGBoost ensemble roadmap)  |

---

## Struttura progetto

```
seriea-prediction/
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py                  ← FastAPI + lifespan (DB init + scheduler)
│       ├── core/
│       │   ├── config.py            ← Settings da env vars
│       │   └── cache.py             ← In-memory cache con TTL
│       ├── db/
│       │   ├── database.py          ← Async SQLAlchemy engine + session
│       │   ├── models.py            ← ORM: Team, Match, Standing, Prediction
│       │   └── repository.py        ← Tutte le operazioni DB
│       ├── scrapers/
│       │   └── serie_a.py           ← Scraper legaseriea.it + fallback dati
│       ├── services/
│       │   └── prediction_engine.py ← Motore ELO + forma + xG
│       ├── jobs/
│       │   └── scheduler.py         ← APScheduler: sync ogni 6h, predizioni 9:00
│       ├── api/
│       │   ├── matches.py           ← GET /api/matches/upcoming|all|{id}
│       │   ├── predictions.py       ← GET /api/predictions/upcoming|results|{id}
│       │   ├── standings.py         ← GET /api/standings
│       │   └── accuracy.py          ← GET /api/accuracy
│       └── models/
│           └── schemas.py           ← Pydantic schemas
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── next.config.js
    ├── app/
    │   ├── layout.tsx               ← Root layout con Navbar
    │   ├── page.tsx                 ← Home: predizioni prossime partite
    │   ├── results/page.tsx         ← Risultati + accuracy tracking
    │   ├── standings/page.tsx       ← Classifica Serie A
    │   └── accuracy/page.tsx        ← Dashboard modello AI
    ├── components/
    │   ├── layout/Navbar.tsx
    │   ├── ui/index.tsx             ← FormBadge, ProbBar, Card, Hero…
    │   ├── matches/MatchCard.tsx
    │   └── predictions/PredictionDetail.tsx
    ├── hooks/
    │   └── usePredictions.ts
    ├── lib/
    │   └── api.ts                   ← Client HTTP verso il backend
    └── types/
        └── index.ts                 ← TypeScript types
```

---

## Avvio rapido con Docker

```bash
# 1. Clona e avvia tutto lo stack
git clone <repo>
cd seriea-prediction

docker-compose up --build

# Frontend:  http://localhost:3000
# Backend:   http://localhost:8000
# API docs:  http://localhost:8000/docs
```

---

## Avvio sviluppo locale

### Backend

```bash
cd backend

# Crea .env
cp .env.example .env
# Modifica DATABASE_URL se necessario

# PostgreSQL locale (o usa Docker)
docker run -d --name pg -e POSTGRES_USER=seriea -e POSTGRES_PASSWORD=seriea -e POSTGRES_DB=seriea_db -p 5432:5432 postgres:16-alpine

# Installa dipendenze
pip install -r requirements.txt

# Avvia server (crea tabelle + sync dati all'avvio)
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend

npm install
# .env.local già configurato con NEXT_PUBLIC_API_URL=http://localhost:8000

npm run dev
# http://localhost:3000
```

---

## API Endpoints

```
GET  /api/matches/upcoming          Partite non ancora giocate
GET  /api/matches/all               Tutte le partite (filtri: matchday, status)
GET  /api/matches/{id}              Singola partita
POST /api/matches/refresh           Forza re-sync immediato

GET  /api/predictions/upcoming      Predizioni AI per partite future
GET  /api/predictions/results       Predizioni con esito reale (is_correct)
GET  /api/predictions/{id}          Predizione per singola partita

GET  /api/standings                 Classifica aggiornata
POST /api/standings/refresh         Forza aggiornamento classifica

GET  /api/accuracy                  Stats accuracy modello
GET  /health                        Health check
```

---

## Scheduler automatico (APScheduler)

| Orario (Roma)                | Job                                          |
|------------------------------|----------------------------------------------|
| 00:30, 06:30, 12:30, 18:30  | Sync partite e risultati da legaseriea.it   |
| 00:35, 06:35, 12:35, 18:35  | Sync classifica                              |
| ogni giorno 09:00            | Rigenera predizioni per partite future       |

Dopo ogni partita terminata, il sistema:
1. Aggiorna il punteggio nel DB
2. Valuta la predizione (is_correct, over25_correct, btts_correct)
3. Aggiorna le statistiche accuracy

---

## Come funziona il motore di predizione

1. **ELO Rating** — calcolato da punti in classifica (base 1600, aggiustato ±2 per punto)
2. **Home advantage** — +8% probabilità vittoria in casa
3. **Forma recente** — ultimi 5 risultati pesati ±10%
4. **xGoals** — stima gol da medie offensive/difensive
5. **Normalizzazione** — le probabilità 1X2 sommano a 100%
6. **Over 2.5 / BTTS** — via approssimazione Poisson

> **Roadmap ML**: sostituire `prediction_engine.py` con modello XGBoost/LightGBM
> addestrato su 15+ anni di dati Serie A. Il framework è già pronto.

---

## Database Schema

```
teams         → team_id, code, name, city, stadium
matches       → match_id, matchday, date, time, home/away_team_id, goals, status
standings     → team_id, season, matchday, points, form, …
predictions   → match_id, probs, predicted_score, is_correct, actual_result, …
```

---

## KPIs target (dal PRD)

- Prediction accuracy 1X2 > 60% ✓ (obiettivo stagionale)
- API latency < 200ms ✓
- Uptime > 99% (con Docker + health check)
- Aggiornamento dataset < 6h ✓ (scheduler ogni 6h)
