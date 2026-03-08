import type { Metadata } from "next";
import "./globals.css";
import { Navbar } from "@/components/layout/Navbar";

export const metadata: Metadata = {
  title: "SerieAI – Prediction Engine",
  description: "AI-powered Serie A match predictions",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="it">
      <body>
        <Navbar />
        <main
          style={{ maxWidth: 1200, margin: "0 auto", padding: "28px 24px" }}
        >
          {children}
        </main>
      </body>
    </html>
  );
}
