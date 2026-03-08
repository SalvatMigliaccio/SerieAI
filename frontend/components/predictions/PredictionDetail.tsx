"use client";

import type { PredictionWithMatch, TeamStats } from "@/types";
import { FormBadge, Card } from "@/components/ui";

interface Props { item: PredictionWithMatch }

export function PredictionDetail({ item }: Props) {
  const { match: m, prediction: p, home_stats, away_stats } = item;

  return (
    <Card>
      {/* Score box */}
      <div style={{ textAlign: "center", marginBottom: 22, padding: 16, background: "#080b14", borderRadius: 10 }}>
        <div style={{ fontSize: 18, fontWeight: 800, fontFamily: "'Space Mono',monospace", marginBottom: 3 }}>
          {m.home_team} <span style={{ color: "#444" }}>vs</span> {m.away_team}
        </div>
        <div style={{ fontSize: 9, color: "#555", fontFamily: "'Space Mono',monospace", letterSpacing: 3, textTransform: "uppercase", marginBottom: 3 }}>
          Score predetto
        </div>
        <div style={{ fontSize: 36, fontWeight: 800, color: "#00d4ff", fontFamily: "'Space Mono',monospace" }}>
          {p.predicted_score}
        </div>

        {m.status === "finished" && m.home_goals !== null && m.away_goals !== null && (
          <FinalResult
            homeGoals={m.home_goals}
            awayGoals={m.away_goals}
            isCorrect={p.is_correct}
          />
        )}
      </div>

      {/* 1X2 bars */}
      {[
        { label: `Vince ${m.home_team}`, value: p.home_win_probability, color: "#00ff88" },
        { label: "Pareggio",             value: p.draw_probability,      color: "#f59e0b" },
        { label: `Vince ${m.away_team}`, value: p.away_win_probability,  color: "#f87171" },
      ].map((row) => (
        <div key={row.label} style={{ marginBottom: 11 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <span style={{ fontSize: 12, color: "#94a3b8" }}>{row.label}</span>
            <span style={{ fontSize: 12, fontWeight: 700, color: row.color, fontFamily: "'Space Mono',monospace" }}>
              {(row.value * 100).toFixed(1)}%
            </span>
          </div>
          <div style={{ height: 5, background: "#1a2035", borderRadius: 3, overflow: "hidden" }}>
            <div style={{ width: `${row.value * 100}%`, height: "100%", background: row.color, borderRadius: 3 }} />
          </div>
        </div>
      ))}

      {/* Goal markets */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, margin: "18px 0" }}>
        {([
          { l: "Over 2.5", v: p.over25_probability },
          { l: "BTTS",     v: p.btts_probability   },
        ] as const).map((mk) => {
          const pct = Math.round(mk.v * 100);
          const c   = pct >= 60 ? "#00ff88" : pct >= 45 ? "#f59e0b" : "#f87171";
          return (
            <div key={mk.l} style={{ background: "#080b14", borderRadius: 10, padding: 12, textAlign: "center" }}>
              <div style={{ fontSize: 10, color: "#555", fontFamily: "'Space Mono',monospace", marginBottom: 5 }}>{mk.l}</div>
              <div style={{ fontSize: 22, fontWeight: 800, color: c, fontFamily: "'Space Mono',monospace" }}>{pct}%</div>
            </div>
          );
        })}
      </div>

      {/* Stats + Form */}
      {home_stats && away_stats && (
        <StatsBlock
          homeTeam={m.home_team}
          awayTeam={m.away_team}
          homeStats={home_stats}
          awayStats={away_stats}
        />
      )}
    </Card>
  );
}

/* ── Sub-components ───────────────────────────────────────────────────────── */

function FinalResult({
  homeGoals,
  awayGoals,
  isCorrect,
}: {
  homeGoals: number;
  awayGoals: number;
  isCorrect: boolean | null;
}) {
  const correct = isCorrect === true;
  const col = correct ? "#00ff88" : "#f87171";
  return (
    <div style={{ marginTop: 8 }}>
      <div style={{ fontSize: 9, color: "#555", fontFamily: "'Space Mono',monospace", letterSpacing: 3, textTransform: "uppercase", marginBottom: 3 }}>
        Risultato finale
      </div>
      <div style={{ fontSize: 28, fontWeight: 800, color: col, fontFamily: "'Space Mono',monospace" }}>
        {homeGoals} - {awayGoals}
      </div>
      <div
        style={{
          marginTop: 6,
          display: "inline-flex", alignItems: "center", gap: 6,
          padding: "3px 12px", borderRadius: 20,
          fontSize: 11, fontWeight: 700, fontFamily: "'Space Mono',monospace",
          background: correct ? "rgba(0,255,136,.1)" : "rgba(248,113,113,.1)",
          color: col,
          border: `1px solid ${correct ? "rgba(0,255,136,.3)" : "rgba(248,113,113,.3)"}`,
        }}
      >
        {correct ? "✓ PREDIZIONE CORRETTA" : "✗ PREDIZIONE ERRATA"}
      </div>
    </div>
  );
}

function StatsBlock({
  homeTeam,
  awayTeam,
  homeStats,
  awayStats,
}: {
  homeTeam: string;
  awayTeam: string;
  homeStats: TeamStats;
  awayStats: TeamStats;
}) {
  const statRows = [
    { label: "Punti",       h: homeStats.points,         a: awayStats.points,         max: 70 },
    { label: "Gol/partita", h: homeStats.goals_per_game, a: awayStats.goals_per_game, max: 3  },
  ];

  return (
    <>
      <div style={{ marginBottom: 16 }}>
        <div style={{ fontSize: 10, color: "#555", textTransform: "uppercase", letterSpacing: 2, fontFamily: "'Space Mono',monospace", marginBottom: 10 }}>
          Statistiche
        </div>
        {statRows.map((s) => (
          <div key={s.label} style={{ marginBottom: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 4 }}>
              <span style={{ color: "#00ff88", fontWeight: 700, fontFamily: "'Space Mono',monospace" }}>{s.h}</span>
              <span style={{ color: "#666" }}>{s.label}</span>
              <span style={{ color: "#f87171", fontWeight: 700, fontFamily: "'Space Mono',monospace" }}>{s.a}</span>
            </div>
            <div style={{ display: "flex", height: 5, gap: 2, borderRadius: 3, overflow: "hidden" }}>
              <div style={{ flex: s.h / s.max,                             background: "#00ff88", borderRadius: "3px 0 0 3px" }} />
              <div style={{ flex: Math.max(0, 1 - s.h / s.max - s.a / s.max), background: "#1a2035" }} />
              <div style={{ flex: s.a / s.max,                             background: "#f87171", borderRadius: "0 3px 3px 0" }} />
            </div>
          </div>
        ))}
      </div>

      <div>
        <div style={{ fontSize: 10, color: "#555", textTransform: "uppercase", letterSpacing: 2, fontFamily: "'Space Mono',monospace", marginBottom: 10 }}>
          Forma recente
        </div>
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontSize: 11, color: "#94a3b8", marginBottom: 6 }}>{homeTeam}</div>
            <div style={{ display: "flex", gap: 4 }}>
              {homeStats.form.map((r, i) => <FormBadge key={i} result={r} />)}
            </div>
          </div>
          <div style={{ textAlign: "right" }}>
            <div style={{ fontSize: 11, color: "#94a3b8", marginBottom: 6 }}>{awayTeam}</div>
            <div style={{ display: "flex", gap: 4 }}>
              {awayStats.form.map((r, i) => <FormBadge key={i} result={r} />)}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
