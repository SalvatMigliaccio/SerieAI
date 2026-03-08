/**
 * API client — always uses relative /api/* paths.
 * 
 * In the browser:  fetch("/api/...") → Next.js server (same origin, no CORS)
 * In the server:   Next.js rewrites /api/* → http://backend:8000/api/*
 * 
 * This avoids all CORS issues and works identically in Docker and local dev.
 */
import type {
  Match,
  PredictionWithMatch,
  StandingsResponse,
  AccuracyStats,
} from "@/types";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`API error ${res.status}: ${path}`);
  }
  return res.json() as Promise<T>;
}

async function post(path: string): Promise<unknown> {
  const res = await fetch(path, { method: "POST" });
  return res.json();
}

export const api = {
  getUpcomingPredictions: () =>
    get<PredictionWithMatch[]>("/api/predictions/upcoming"),
  getPredictionResults: () =>
    get<PredictionWithMatch[]>("/api/predictions/results"),
  getStandings: () =>
    get<StandingsResponse>("/api/standings"),
  getAccuracy: () =>
    get<AccuracyStats>("/api/accuracy"),
  getAllMatches: (matchday?: number, status?: string) => {
    const params = new URLSearchParams();
    if (matchday !== undefined) params.set("matchday", String(matchday));
    if (status) params.set("status", status);
    const qs = params.toString();
    return get<Match[]>(`/api/matches/all${qs ? `?${qs}` : ""}`);
  },
  refreshMatches:   () => post("/api/matches/refresh"),
  refreshStandings: () => post("/api/standings/refresh"),
};
