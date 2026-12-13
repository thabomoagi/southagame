import { apiRequest } from "./client";
import type {
  DraftAdminQuestionRequest,
  DraftAdminQuestionResponse,
  SaveAdminQuestionRequest,
  SaveAdminQuestionResponse,
} from "../types/admin";

export function draftAdminQuestion(
  payload: DraftAdminQuestionRequest,
): Promise<DraftAdminQuestionResponse> {
  return apiRequest<DraftAdminQuestionResponse>("/admin/questions/draft", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function saveAdminQuestion(
  payload: SaveAdminQuestionRequest,
): Promise<SaveAdminQuestionResponse> {
  return apiRequest<SaveAdminQuestionResponse>("/admin/questions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
