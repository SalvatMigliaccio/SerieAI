"use client";

import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import type { PredictionWithMatch } from "@/types";
import { PredictionDetail } from "@/components/predictions/PredictionDetail";
import { Hero, SectionTitle, Loading, ErrorBox, Card } from "@/components/ui";

export default function ResultsPage() {
  const [data, setData]       = useState<PredictionWithMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState<string | null>(null);
  const [selected, setSelected] = useState<PredictionWithMatch | null>(null);

  useEffect(() => {
    api
      .getPredictionResults()
      .then(setData)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Errore sconosciuto")
      )
      .finally(() => setLoading(false));
  }, []);

  const evaluated = data.filter((d) => d.prediction.is_correct !== null);
  const correct   = evaluated.filter((d) => d.prediction.is_correct === true).length;
  const accuracy  = evaluated.length > 0 ? Math.round((correct / evaluated.length) * 100) : null;

  return (
    <div className="fade-in">
      <Hero
        badge="Storico risultati · accuracy tracciata automaticamente"
        title={"Risultati &\nAccuracy"}
        subtitle="Le predizioni vengono valutate automaticamente dopo ogni partita."
        accentColor="#00d4ff"
      >
        {accuracy !== null && (
          <div style={{ marginTop: 16, display: "flex", gap: 16, flexWrap: "wrap" }}>
            <StatChip label="Accuracy" value={`${accuracy}%`} color="#00ff88" />
            <StatChip label="Corrette" value={`${correct}/${evaluated.length}`} color="#00d4ff" />
          </div>
        )}
      </Hero>

      {loading && <Loading label="Caricamento risultati..." />}
      {error && <ErrorBox message={error} />}

      {!loading && !error && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
          {/* Left */}
          <div>
            <SectionTitle color="#00d4ff">Partite giocate ({data.length})</SectionTitle>

            {data.length === 0 && (
              <Card>
                <div style={{ textAlign: "center", padding: 40, color: "#555", fontFamily: "'Space Mono',monospace", fontSize: 12 }}>
                  Nessun risultato disponibile
                </div>
              </Card>
            )}

            {data.map((item) => {
              const { match: m, prediction: p } = item;
              const isSel = selected?.match.match_id === m.match_id;
              return (
                <div
                  key={m.match_id}
                  onClick={() => setSelected(item)}
                  style={{
                    background: isSel ? "rgba(0,212,255,.05)" : "#0d1526",
                    border: isSel ? "1px solid rgba(0,212,255,.4)" : "1px solid #1a2035",
                    borderRadius: 14, padding: 16, marginBottom: 10,
                    cursor: "pointer", transition: "all .2s",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                        <span style={{ fontSize: 14, fontWeight: 700, color: "#fff" }}>{m.home_team}</span>
                        <span style={{ fontSize: 10, color: "#555", fontFamily: "'Space Mono',monospace", padding: "2px 6px", background: "#1a2035", borderRadius: 4 }}>vs</span>
                        <span style={{ fontSize: 14, fontWeight: 700, color: "#fff" }}>{m.away_team}</span>
                      </div>
                      <div style={{ fontSize: 10, color: "#555", fontFamily: "'Space Mono',monospace" }}>
                        {m.date ?? "—"} · G{m.matchday}
                      </div>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 6 }}>
                      <div style={{ fontSize: 18, fontWeight: 800, color: "#fff", fontFamily: "'Space Mono',monospace" }}>
                        {m.home_goals} <span style={{ color: "#444" }}>-</span> {m.away_goals}
                      </div>
                      {p.is_correct !== null && (
                        <ResultBadge isCorrect={p.is_correct} />
                      )}
                    </div>
                  </div>

                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#555", fontFamily: "'Space Mono',monospace" }}>
                    <span>Predetto: <span style={{ color: "#94a3b8" }}>{p.predicted_score} · {p.predicted_result ?? "—"}</span></span>
                    <span>Effettivo: <span style={{ color: "#94a3b8" }}>{p.actual_result ?? "—"}</span></span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Right */}
          <div>
            <SectionTitle color="#a78bfa">Dettaglio predizione</SectionTitle>
            {selected ? (
              <PredictionDetail item={selected} />
            ) : (
              <Card
                style={{
                  display: "flex", flexDirection: "column",
                  alignItems: "center", justifyContent: "center",
                  minHeight: 380, gap: 12,
                }}
              >
                <div style={{ fontSize: 44 }}>📋</div>
                <div style={{ fontFamily: "'Space Mono',monospace", fontSize: 12, color: "#444", textAlign: "center" }}>
                  Seleziona una partita<br />per vedere i dettagli
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function StatChip({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div
      style={{
        background: `${color}1a`,
        border: `1px solid ${color}40`,
        borderRadius: 10, padding: "10px 18px",
      }}
    >
      <div style={{ fontSize: 24, fontWeight: 800, color, fontFamily: "'Space Mono',monospace" }}>{value}</div>
      <div style={{ fontSize: 10, color: "#666", fontFamily: "'Space Mono',monospace", textTransform: "uppercase", letterSpacing: 1 }}>{label}</div>
    </div>
  );
}

function ResultBadge({ isCorrect }: { isCorrect: boolean }) {
  const col = isCorrect ? "#00ff88" : "#f87171";
  return (
    <div
      style={{
        fontSize: 10, fontWeight: 700, padding: "2px 10px", borderRadius: 6,
        fontFamily: "'Space Mono',monospace",
        background: isCorrect ? "rgba(0,255,136,.1)" : "rgba(248,113,113,.1)",
        color: col,
        border: `1px solid ${isCorrect ? "rgba(0,255,136,.3)" : "rgba(248,113,113,.3)"}`,
      }}
    >
      {isCorrect ? "✓ CORRETTO" : "✗ ERRATO"}
    </div>
  );
}
