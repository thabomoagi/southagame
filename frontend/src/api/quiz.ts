import { apiRequest } from "./client";
import type {
  CompleteRoundRequest,
  CompleteRoundResponse,
  StartRoundResponse,
} from "../types/quiz";

export function startQuizRound(token?: string | null): Promise<StartRoundResponse> {
  return apiRequest<StartRoundResponse>("/rounds/start", {
    method: "POST",
    token,
  });
}

export function completeQuizRound(
  payload: CompleteRoundRequest,
  token?: string | null
): Promise<CompleteRoundResponse> {
  return apiRequest<CompleteRoundResponse>("/rounds/complete", {
    method: "POST",
    body: JSON.stringify(payload),
    token,
  });
}