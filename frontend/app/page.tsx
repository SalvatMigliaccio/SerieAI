"use client";

import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import type { PredictionWithMatch } from "@/types";
import { MatchCard } from "@/components/matches/MatchCard";
import { PredictionDetail } from "@/components/predictions/PredictionDetail";
import { Hero, SectionTitle, Loading, ErrorBox, Card } from "@/components/ui";

export default function PredictionsPage() {
  const [data, setData]       = useState<PredictionWithMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]     = useState<string | null>(null);
  const [selected, setSelected] = useState<PredictionWithMatch | null>(null);
  const [mdFilter, setMdFilter] = useState<number | null>(null);

  useEffect(() => {
    api
      .getUpcomingPredictions()
      .then((d) => {
        setData(d);
        if (d.length > 0) setMdFilter(d[0].match.matchday);
      })
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Errore sconosciuto")
      )
      .finally(() => setLoading(false));
  }, []);

  const allMatchdays = Array.from(new Set(data.map((d) => d.match.matchday))).sort(
    (a, b) => a - b
  );
  const filtered = mdFilter !== null
    ? data.filter((d) => d.match.matchday === mdFilter)
    : data;

  return (
    <div className="fade-in">
      <Hero
        badge="Dati ufficiali legaseriea.it · aggiornamento automatico"
        title={"Previsioni AI\nSerie A 2025/26"}
        subtitle="Predizioni con modello ELO + forma + statistiche. Aggiornamento ogni 6 ore."
      >
        {allMatchdays.length > 1 && (
          <div style={{ marginTop: 16, display: "flex", gap: 8, flexWrap: "wrap" }}>
            {allMatchdays.map((md) => (
              <button
                key={md}
                onClick={() => { setMdFilter(md); setSelected(null); }}
                style={{
                  padding: "6px 18px", borderRadius: 8,
                  border: `1px solid ${mdFilter === md ? "#00ff88" : "#1a2035"}`,
                  background: mdFilter === md ? "rgba(0,255,136,.1)" : "transparent",
                  color: mdFilter === md ? "#00ff88" : "#666",
                  fontSize: 12, fontFamily: "'Space Mono',monospace",
                  cursor: "pointer", fontWeight: 700,
                }}
              >
                Giornata {md}
              </button>
            ))}
          </div>
        )}
      </Hero>

      {loading && <Loading label="Caricamento predizioni dal backend..." />}
      {error && (
        <ErrorBox
          message={`Errore: ${error}. Assicurati che il backend sia avviato su localhost:8000`}
        />
      )}

      {!loading && !error && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
          {/* Left column — match list */}
          <div>
            <SectionTitle color="#00ff88">
              Partite · G{mdFilter} ({filtered.length} in programma)
            </SectionTitle>
            {filtered.length === 0 && (
              <Card>
                <div style={{ textAlign: "center", padding: 40, color: "#555", fontFamily: "'Space Mono',monospace", fontSize: 12 }}>
                  Nessuna partita in programma
                </div>
              </Card>
            )}
            {filtered.map((item) => (
              <MatchCard
                key={item.match.match_id}
                item={item}
                selected={selected?.match.match_id === item.match.match_id}
                onClick={() => setSelected(item)}
              />
            ))}
          </div>

          {/* Right column — detail */}
          <div>
            <SectionTitle color="#00d4ff">Analisi dettagliata</SectionTitle>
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
                <div style={{ fontSize: 44 }}>⚽</div>
                <div style={{ fontFamily: "'Space Mono',monospace", fontSize: 12, color: "#444", textAlign: "center" }}>
                  Seleziona una partita<br />per vedere l&apos;analisi AI
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
