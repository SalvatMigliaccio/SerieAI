"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { href: "/",          label: "⚡ Predizioni" },
  { href: "/results",   label: "📋 Risultati"  },
  { href: "/standings", label: "📊 Classifica" },
  { href: "/accuracy",  label: "🤖 Modello"    },
];

export function Navbar() {
  const path = usePathname();

  return (
    <nav
      style={{
        borderBottom: "1px solid #1a2035",
        background: "rgba(8,11,20,.97)",
        backdropFilter: "blur(20px)",
        position: "sticky",
        top: 0,
        zIndex: 100,
        padding: "0 24px",
      }}
    >
      <div
        style={{
          maxWidth: 1200,
          margin: "0 auto",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          height: 62,
        }}
      >
        {/* Logo */}
        <Link
          href="/"
          style={{ display: "flex", alignItems: "center", gap: 10, textDecoration: "none" }}
        >
          <div
            style={{
              width: 34, height: 34,
              background: "linear-gradient(135deg,#00ff88,#00d4ff)",
              borderRadius: 8,
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 17,
            }}
          >
            ⚽
          </div>
          <div>
            <div
              style={{
                fontSize: 14, fontWeight: 800, color: "#fff",
                fontFamily: "'Space Mono',monospace", letterSpacing: -0.5,
              }}
            >
              SerieAI
            </div>
            <div
              style={{
                fontSize: 9, color: "#00ff88",
                letterSpacing: 3, textTransform: "uppercase",
                fontFamily: "'Space Mono',monospace",
              }}
            >
              Prediction Engine
            </div>
          </div>
        </Link>

        {/* Tabs */}
        <div style={{ display: "flex", gap: 3 }}>
          {TABS.map((t) => {
            const active = path === t.href;
            return (
              <Link
                key={t.href}
                href={t.href}
                style={{
                  padding: "7px 14px",
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 600,
                  fontFamily: "'Space Mono',monospace",
                  textDecoration: "none",
                  background: active ? "rgba(0,255,136,.1)" : "transparent",
                  color: active ? "#00ff88" : "#666",
                  borderBottom: active ? "2px solid #00ff88" : "2px solid transparent",
                  transition: "all .2s",
                }}
              >
                {t.label}
              </Link>
            );
          })}
        </div>

        {/* Live badge */}
        <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
          <div
            className="pulse"
            style={{
              width: 7, height: 7, borderRadius: "50%",
              background: "#00ff88", boxShadow: "0 0 8px #00ff88",
            }}
          />
          <span
            style={{
              fontSize: 10, color: "#00ff88",
              fontFamily: "'Space Mono',monospace",
            }}
          >
            LIVE · G28
          </span>
        </div>
      </div>
    </nav>
  );
}
