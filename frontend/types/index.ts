export type MatchStatus = "upcoming" | "live" | "finished";

export interface Match {
  match_id: string;
  matchday: number;
  date: string | null;
  time: string | null;
  home_team: string;
  away_team: string;
  home_team_code: string;
  away_team_code: string;
  home_goals: number | null;
  away_goals: number | null;
  status: MatchStatus;
  venue: string | null;
  broadcaster: string | null;
}

export interface TeamStats {
  team: string;
  team_code: string;
  position: number;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  goals_for: number;
  goals_against: number;
  goal_diff: number;
  points: number;
  form: string[];
  goals_per_game: number;
  conceded_per_game: number;
}

export interface Prediction {
  match_id: string;
  home_team: string;
  away_team: string;
  home_win_probability: number;
  draw_probability: number;
  away_win_probability: number;
  predicted_score: string;
  over25_probability: number;
  btts_probability: number;
  confidence: number;
  model_version: string;
  features_used: number;
  predicted_result: "home" | "draw" | "away" | null;
  actual_result: "home" | "draw" | "away" | null;
  is_correct: boolean | null;
  created_at: string;
}

export interface PredictionWithMatch {
  match: Match;
  prediction: Prediction;
  home_stats: TeamStats | null;
  away_stats: TeamStats | null;
}

export interface StandingsResponse {
  matchday: number;
  updated_at: string;
  standings: TeamStats[];
}

export interface AccuracyStats {
  total_evaluated: number;
  correct: number;
  accuracy: number;
  over25_accuracy: number;
  over25_evaluated: number;
}
