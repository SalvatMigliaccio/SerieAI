"use client";

import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import type { StandingsResponse, TeamStats } from "@/types";
import { Hero, Loading, ErrorBox, Card, FormBadge } from "@/components/ui";

export default function StandingsPage() {
  const [data, setData]       = useState<StandingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState<string | null>(null);

  useEffect(() => {
    api
      .getStandings()
      .then(setData)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Errore sconosciuto")
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="fade-in">
      <Hero
        badge="Classifica ufficiale Serie A"
        title={"Classifica\nSerie A 2025/26"}
        accentColor="#a78bfa"
        subtitle={data ? `Aggiornata dopo la giornata ${data.matchday}` : undefined}
      />

      {loading && <Loading />}
      {error && <ErrorBox message={error} />}

      {data && (
        <Card>
          <TableHeader />
          {data.standings.map((team, i) => (
            <TeamRow key={team.team_code} team={team} index={i} />
          ))}
          <Legend />
        </Card>
      )}
    </div>
  );
}

function TableHeader() {
  const cols = ["#", "Squadra", "PG", "PTS", "GF", "GS", "DR", "Forma"];
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "28px 1fr 44px 44px 44px 44px 44px 96px",
        gap: 6, padding: "8px 12px",
        fontSize: 9, color: "#555",
        textTransform: "uppercase", letterSpacing: 2,
        fontFamily: "'Space Mono',monospace",
        borderBottom: "1px solid #1a2035", marginBottom: 4,
      }}
    >
      {cols.map((c, i) => (
        <div key={i} style={{ textAlign: i >= 2 ? "center" : "left" }}>{c}</div>
      ))}
    </div>
  );
}

function TeamRow({ team: t, index: i }: { team: TeamStats; index: number }) {
  const champZone  = t.position <= 4;
  const euroZone   = t.position === 5 || t.position === 6;
  const relegZone  = t.position >= 18;
  const posColor   = champZone ? "#00ff88" : euroZone ? "#f59e0b" : relegZone ? "#f87171" : "#666";
  const gd         = t.goal_diff;

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "28px 1fr 44px 44px 44px 44px 44px 96px",
        gap: 6, padding: "10px 12px", borderRadius: 8,
        background: i % 2 === 0 ? "rgba(255,255,255,.015)" : "transparent",
        alignItems: "center",
        borderLeft: champZone
          ? "2px solid rgba(0,255,136,.2)"
          : euroZone
          ? "2px solid rgba(245,158,11,.2)"
          : "2px solid transparent",
      }}
    >
      <div style={{ fontSize: 12, fontWeight: 700, color: posColor, fontFamily: "'Space Mono',monospace" }}>
        {t.position}
      </div>
      <div style={{ fontSize: 13, fontWeight: 600, color: "#fff" }}>{t.team}</div>
      <div style={{ textAlign: "center", fontSize: 12, color: "#555", fontFamily: "'Space Mono',monospace" }}>{t.played}</div>
      <div style={{ textAlign: "center", fontSize: 13, fontWeight: 800, color: "#fff", fontFamily: "'Space Mono',monospace" }}>{t.points}</div>
      <div style={{ textAlign: "center", fontSize: 12, color: "#94a3b8", fontFamily: "'Space Mono',monospace" }}>{t.goals_for}</div>
      <div style={{ textAlign: "center", fontSize: 12, color: "#94a3b8", fontFamily: "'Space Mono',monospace" }}>{t.goals_against}</div>
      <div style={{ textAlign: "center", fontSize: 12, fontFamily: "'Space Mono',monospace", color: gd > 0 ? "#00ff88" : gd < 0 ? "#f87171" : "#666" }}>
        {gd > 0 ? "+" : ""}{gd}
      </div>
      <div style={{ display: "flex", gap: 3, justifyContent: "flex-end" }}>
        {t.form.map((r, j) => <FormBadge key={j} result={r} />)}
      </div>
    </div>
  );
}

function Legend() {
  const items = [
    { color: "#00ff88", label: "Champions League" },
    { color: "#f59e0b", label: "Europa League"    },
    { color: "#f87171", label: "Retrocessione"    },
  ];
  return (
    <div
      style={{
        marginTop: 14, padding: "12px 12px 0",
        borderTop: "1px solid #1a2035",
        display: "flex", gap: 18,
        fontSize: 10, color: "#555", fontFamily: "'Space Mono',monospace",
      }}
    >
      {items.map((it) => (
        <span key={it.label}>
          <span style={{ color: it.color }}>■</span> {it.label}
        </span>
      ))}
    </div>
  );
}
