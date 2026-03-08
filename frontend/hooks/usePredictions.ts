import { useState, useEffect, useCallback } from "react";
import { api } from "@/lib/api";
import type { PredictionWithMatch, StandingsResponse } from "@/types";

export function usePredictions() {
  const [data, setData] = useState<PredictionWithMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await api.getUpcomingPredictions();
      setData(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Errore sconosciuto");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, loading, error, refetch: load };
}

export function useStandings() {
  const [data, setData] = useState<StandingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getStandings()
      .then(setData)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Errore")
      )
      .finally(() => setLoading(false));
  }, []);

  return { data, loading, error };
}
