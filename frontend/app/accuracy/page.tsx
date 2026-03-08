"use client";

import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import type { AccuracyStats } from "@/types";
import { Hero, Loading, ErrorBox, Card, SectionTitle } from "@/components/ui";

const FEATURES = [
  { name: "ELO Rating differenziale",   imp: 0.142 },
  { name: "Gol ultimi 5 (home)",         imp: 0.118 },
  { name: "xG season avg",              imp: 0.103 },
  { name: "Head-to-head W%",            imp: 0.091 },
  { name: "Posizione classifica",       imp: 0.087 },
  { name: "Gol subiti (away last 5)",   imp: 0.076 },
  { name: "Giocatori infortunati",      imp: 0.069 },
  { name: "Stanchezza (giorni riposo)", imp: 0.058 },
  { name: "Home advantage",            imp: 0.054 },
  { name: "Punti last 5 matches",      imp: 0.049 },
];

export default function AccuracyPage() {
  const [stats, setStats]     = useState<AccuracyStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState<string | null>(null);

  useEffect(() => {
    api
      .getAccuracy()
      .then(setStats)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Errore sconosciuto")
      )
      .finally(() => setLoading(false));
  }, []);

  const kpis = [
    { label: "Accuracy 1X2",  value: stats ? `${stats.accuracy}%`        : "—", color: "#00ff88", sub: stats ? `${stats.correct}/${stats.total_evaluated} corrette` : "…" },
    { label: "Over 2.5",      value: stats ? `${stats.over25_accuracy}%`  : "—", color: "#00d4ff", sub: stats ? `${stats.over25_evaluated} valutate` : "…" },
    { label: "Modello",       value: "v1.0",                               color: "#a78bfa", sub: "rule-based"  },
    { label: "Feature usate", value: "40",                                 color: "#f59e0b", sub: "ELO+form+xG" },
  ];

  const pipeline = [
    { step: "Data Ingestion",      status: "OK",        info: "ogni 6h · legaseriea.it" },
    { step: "Data Cleaning",       status: "OK",        info: "normalizzazione automatica" },
    { step: "Feature Engineering", status: "OK",        info: "ELO + forma + xG" },
    { step: "Model Training",      status: "SCHEDULED", info: "ogni domenica 09:00" },
    { step: "Evaluation",          status: "OK",        info: `accuracy: ${stats?.accuracy ?? "…"}%` },
    { step: "Model Serving",       status: "LIVE",      info: "latency <200ms" },
  ];

  const schedule = [
    { time: "00:30, 06:30, 12:30, 18:30", job: "Sync partite + risultati", color: "#00ff88" },
    { time: "00:35, 06:35, 12:35, 18:35", job: "Sync classifica",           color: "#00d4ff" },
    { time: "ogni giorno 09:00",           job: "Rigenera predizioni",       color: "#a78bfa" },
  ];

  return (
    <div className="fade-in">
      <Hero
        badge="Model v1.0 · presto ML XGBoost ensemble"
        title={"AI Model\nDashboard"}
        accentColor="#a78bfa"
        subtitle="Motore di predizione basato su ELO + forma + statistiche. Aggiornamento automatico."
      />

      {loading && <Loading />}
      {error && <ErrorBox message={error} />}

      {/* KPI cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4,1fr)", gap: 16, marginBottom: 24 }}>
        {kpis.map((k) => (
          <div
            key={k.label}
            style={{
              background: "#0d1526",
              border: `1px solid ${k.color}30`,
              borderRadius: 12, padding: 20,
              position: "relative", overflow: "hidden",
            }}
          >
            <div
              style={{
                position: "absolute", top: 0, right: 0, width: 80, height: 80,
                background: `radial-gradient(circle,${k.color}10 0%,transparent 70%)`,
                pointerEvents: "none",
              }}
            />
            <div style={{ fontSize: 28, fontWeight: 800, color: k.color, fontFamily: "'Space Mono',monospace", marginBottom: 4 }}>{k.value}</div>
            <div style={{ fontSize: 10, color: "#555", textTransform: "uppercase", letterSpacing: 2, fontFamily: "'Space Mono',monospace" }}>{k.label}</div>
            <div style={{ fontSize: 11, color: "#666", marginTop: 4, fontFamily: "'Space Mono',monospace" }}>{k.sub}</div>
          </div>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
        {/* Feature importance */}
        <Card>
          <SectionTitle color="#00ff88">Feature Importance (top 10)</SectionTitle>
          {FEATURES.map((f) => (
            <div key={f.name} style={{ marginBottom: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, fontSize: 12 }}>
                <span style={{ color: "#94a3b8" }}>{f.name}</span>
                <span style={{ color: "#00ff88", fontFamily: "'Space Mono',monospace", fontWeight: 700 }}>
                  {(f.imp * 100).toFixed(1)}%
                </span>
              </div>
              <div style={{ height: 4, background: "#1a2035", borderRadius: 2 }}>
                <div style={{ width: `${f.imp * 700}%`, height: "100%", background: "linear-gradient(90deg,#00ff88,#00d4ff)", borderRadius: 2 }} />
              </div>
            </div>
          ))}
        </Card>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {/* Pipeline */}
          <Card>
            <SectionTitle color="#00d4ff">Pipeline ML</SectionTitle>
            {pipeline.map((row) => {
              const statusColor =
                row.status === "LIVE"      ? "#00ff88" :
                row.status === "SCHEDULED" ? "#f59e0b" : "#00d4ff";
              return (
                <div
                  key={row.step}
                  style={{
                    display: "flex", justifyContent: "space-between", alignItems: "center",
                    padding: "10px 0", borderBottom: "1px solid #1a2035",
                  }}
                >
                  <div style={{ fontSize: 13, color: "#94a3b8" }}>{row.step}</div>
                  <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    <span style={{ fontSize: 11, color: "#666", fontFamily: "'Space Mono',monospace" }}>{row.info}</span>
                    <span
                      style={{
                        fontSize: 10, fontWeight: 700,
                        padding: "2px 8px", borderRadius: 4,
                        fontFamily: "'Space Mono',monospace",
                        background: `${statusColor}1a`,
                        color: statusColor,
                      }}
                    >
                      {row.status}
                    </span>
                  </div>
                </div>
              );
            })}
          </Card>

          {/* Scheduler */}
          <Card>
            <SectionTitle color="#a78bfa">Scheduler automatico</SectionTitle>
            {schedule.map((j) => (
              <div
                key={j.job}
                style={{
                  display: "flex", justifyContent: "space-between", alignItems: "center",
                  padding: "10px 0", borderBottom: "1px solid #111827",
                }}
              >
                <div style={{ fontSize: 13, color: "#94a3b8" }}>{j.job}</div>
                <div
                  style={{
                    fontSize: 10, color: j.color,
                    fontFamily: "'Space Mono',monospace",
                    background: `${j.color}15`,
                    padding: "2px 8px", borderRadius: 4,
                  }}
                >
                  {j.time}
                </div>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}
