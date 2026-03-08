"use client";

import type { PredictionWithMatch } from "@/types";
import { ProbBar, ConfidenceMeter } from "@/components/ui";

interface Props {
  item: PredictionWithMatch;
  selected: boolean;
  onClick: () => void;
}

export function MatchCard({ item, selected, onClick }: Props) {
  const { match: m, prediction: p } = item;

  return (
    <div
      onClick={onClick}
      style={{
        background: selected ? "rgba(0,255,136,.05)" : "#0d1526",
        border: selected ? "1px solid rgba(0,255,136,.4)" : "1px solid #1a2035",
        borderRadius: 14, padding: 18, marginBottom: 10,
        cursor: "pointer", transition: "all .2s",
      }}
    >
      {/* Teams */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 13 }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 9, marginBottom: 5 }}>
            <span style={{ fontSize: 14, fontWeight: 700, color: "#fff" }}>{m.home_team}</span>
            <span
              style={{
                fontSize: 10, color: "#555",
                fontFamily: "'Space Mono',monospace",
                padding: "2px 7px", background: "#1a2035", borderRadius: 4,
              }}
            >
              vs
            </span>
            <span style={{ fontSize: 14, fontWeight: 700, color: "#fff" }}>{m.away_team}</span>
          </div>
          <div style={{ fontSize: 10, color: "#555", fontFamily: "'Space Mono',monospace" }}>
            {m.date ?? "—"} · {m.time ?? "—"} · G{m.matchday}
          </div>
        </div>
        {/* Predicted score */}
        <div
          style={{
            background: "rgba(0,212,255,.1)",
            border: "1px solid rgba(0,212,255,.3)",
            color: "#00d4ff", fontSize: 12, fontWeight: 700,
            fontFamily: "'Space Mono',monospace",
            padding: "4px 11px", borderRadius: 8,
          }}
        >
          {p.predicted_score}
        </div>
      </div>

      <ProbBar
        home={p.home_win_probability}
        draw={p.draw_probability}
        away={p.away_win_probability}
        homeCode={m.home_team_code}
        awayCode={m.away_team_code}
      />

      <div style={{ marginTop: 11, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontSize: 10, color: "#555" }}>Confidenza</span>
        <div style={{ width: 150 }}>
          <ConfidenceMeter value={p.confidence} />
        </div>
      </div>
    </div>
  );
}
