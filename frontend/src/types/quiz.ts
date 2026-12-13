export interface QuizQuestion {
  id: number;
  prompt: string;
  options: string[];
}

export interface StartRoundResponse {
  round_token: string;
  started_at: string;
  expires_at: string;
  time_limit_seconds: number;
  questions: QuizQuestion[];
}

export interface AnswerInput {
  question_id: number;
  selected_option_index: number | null;
}

export interface CompleteRoundRequest {
  round_token: string;
  answers: AnswerInput[];
}

export interface CompleteRoundResponse {
  score: number;
  total: number;
  elapsed_seconds: number;
  quota_counted: boolean;
}