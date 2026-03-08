"use client";

import React from "react";

/* ── FormBadge ────────────────────────────────────────────────────────────── */
interface FormBadgeProps { result: string }
export function FormBadge({ result }: FormBadgeProps) {
  const styles: Record<string, [string, string, string]> = {
    W: ["rgba(0,255,136,.12)",  "#00ff88", "#00ff88"],
    D: ["rgba(245,158,11,.12)", "#f59e0b", "#f59e0b"],
    L: ["rgba(248,113,113,.12)","#ef4444", "#f87171"],
  };
  const [bg, border, color] = styles[result] ?? styles["D"];
  return (
    <span
      style={{
        width: 22, height: 22, borderRadius: 4,
        background: bg, border: `1px solid ${border}`, color,
        fontSize: 10, fontWeight: 700,
        display: "inline-flex", alignItems: "center", justifyContent: "center",
        fontFamily: "'Space Mono',monospace",
      }}
    >
      {result}
    </span>
  );
}

/* ── ProbBar ──────────────────────────────────────────────────────────────── */
interface ProbBarProps {
  home: number; draw: number; away: number;
  homeCode: string; awayCode: string;
}
export function ProbBar({ home, draw, away, homeCode, awayCode }: ProbBarProps) {
  return (
    <div>
      <div
        style={{
          display: "flex", justifyContent: "space-between",
          marginBottom: 5, fontSize: 10, color: "#777",
          fontFamily: "'Space Mono',monospace",
          textTransform: "uppercase", letterSpacing: 1,
        }}
      >
        <span>{homeCode}</span>
        <span>X</span>
        <span>{awayCode}</span>
      </div>
      <div style={{ display: "flex", height: 9, borderRadius: 5, overflow: "hidden", gap: 2 }}>
        <div style={{ width: `${home * 100}%`, background: "linear-gradient(90deg,#00ff88,#00cc6a)", borderRadius: "5px 0 0 5px" }} />
        <div style={{ width: `${draw * 100}%`, background: "linear-gradient(90deg,#f59e0b,#d97706)" }} />
        <div style={{ width: `${away * 100}%`, background: "linear-gradient(90deg,#f87171,#ef4444)", borderRadius: "0 5px 5px 0" }} />
      </div>
      <div
        style={{
          display: "flex", justifyContent: "space-between",
          marginTop: 5, fontSize: 12,
          fontFamily: "'Space Mono',monospace",
        }}
      >
        <span style={{ color: "#00ff88", fontWeight: 700 }}>{Math.round(home * 100)}%</span>
        <span style={{ color: "#f59e0b", fontWeight: 700 }}>{Math.round(draw * 100)}%</span>
        <span style={{ color: "#f87171", fontWeight: 700 }}>{Math.round(away * 100)}%</span>
      </div>
    </div>
  );
}

/* ── ConfidenceMeter ──────────────────────────────────────────────────────── */
export function ConfidenceMeter({ value }: { value: number }) {
  const color = value >= 80 ? "#00ff88" : value >= 65 ? "#f59e0b" : "#f87171";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ flex: 1, height: 4, background: "#1a1a2e", borderRadius: 2, overflow: "hidden" }}>
        <div style={{ width: `${value}%`, height: "100%", background: color, borderRadius: 2 }} />
      </div>
      <span style={{ fontSize: 11, color, fontFamily: "'Space Mono',monospace", fontWeight: 700, minWidth: 34 }}>
        {value}%
      </span>
    </div>
  );
}

/* ── Loading ──────────────────────────────────────────────────────────────── */
export function Loading({ label = "Caricamento..." }: { label?: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", padding: 64, gap: 16 }}>
      <div
        className="spin"
        style={{
          width: 36, height: 36,
          border: "3px solid #1a2035",
          borderTop: "3px solid #00ff88",
          borderRadius: "50%",
        }}
      />
      <span style={{ color: "#666", fontFamily: "'Space Mono',monospace", fontSize: 11 }}>
        {label}
      </span>
    </div>
  );
}

/* ── ErrorBox ─────────────────────────────────────────────────────────────── */
export function ErrorBox({ message }: { message: string }) {
  return (
    <div
      style={{
        padding: 20,
        background: "rgba(248,113,113,.08)",
        border: "1px solid rgba(248,113,113,.3)",
        borderRadius: 12, color: "#f87171",
        fontFamily: "'Space Mono',monospace", fontSize: 12,
      }}
    >
      ⚠ {message}
    </div>
  );
}

/* ── Card ─────────────────────────────────────────────────────────────────── */
export function Card({
  children,
  style,
}: {
  children: React.ReactNode;
  style?: React.CSSProperties;
}) {
  return (
    <div
      style={{
        background: "#0d1526",
        border: "1px solid #1a2035",
        borderRadius: 14,
        padding: 20,
        ...style,
      }}
    >
      {children}
    </div>
  );
}

/* ── Hero ─────────────────────────────────────────────────────────────────── */
export function Hero({
  badge,
  title,
  subtitle,
  accentColor = "#00ff88",
  children,
}: {
  badge: string;
  title: string;
  subtitle?: string;
  accentColor?: string;
  children?: React.ReactNode;
}) {
  return (
    <div
      style={{
        marginBottom: 28, padding: 28,
        background: "linear-gradient(135deg,#0d1526,#111827,#0d1526)",
        borderRadius: 16, border: "1px solid #1a2035",
        position: "relative", overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "absolute", top: -50, right: -50,
          width: 180, height: 180,
          background: `radial-gradient(circle,${accentColor}08 0%,transparent 70%)`,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          display: "inline-flex", alignItems: "center", gap: 6,
          background: `${accentColor}18`,
          border: `1px solid ${accentColor}40`,
          color: accentColor,
          padding: "3px 12px", borderRadius: 20,
          fontSize: 10, fontFamily: "'Space Mono',monospace",
          fontWeight: 700, letterSpacing: 1, marginBottom: 14,
          textTransform: "uppercase",
        }}
      >
        <span>●</span> {badge}
      </div>
      <div
        style={{
          fontSize: 26, fontWeight: 800,
          fontFamily: "'Space Mono',monospace", letterSpacing: -1,
          background: "linear-gradient(135deg,#fff,#94a3b8)",
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          marginBottom: subtitle ? 8 : 0,
          whiteSpace: "pre-line",
        }}
      >
        {title}
      </div>
      {subtitle && (
        <p style={{ color: "#94a3b8", fontSize: 13, maxWidth: 520 }}>{subtitle}</p>
      )}
      {children}
    </div>
  );
}

/* ── SectionTitle ─────────────────────────────────────────────────────────── */
export function SectionTitle({
  color = "#00ff88",
  children,
}: {
  color?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      style={{
        fontSize: 11, fontWeight: 700, color: "#555",
        textTransform: "uppercase", letterSpacing: 3,
        fontFamily: "'Space Mono',monospace",
        marginBottom: 14,
        display: "flex", alignItems: "center", gap: 8,
      }}
    >
      <div
        style={{
          width: 6, height: 6, borderRadius: "50%",
          background: color, boxShadow: `0 0 8px ${color}`,
        }}
      />
      {children}
    </div>
  );
}
