export interface AdminChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AdminQuestionDraft {
  prompt: string;
  options: string[];
  correct_option_index: number;
  explanation?: string;
}

export interface SimilarQuestion {
  id: number;
  prompt: string;
  options: string[];
  correct_option_index: number;
  similarity: number;
}

export interface DuplicateAssessment {
  is_duplicate: boolean;
  similar_question_id: number | null;
  reason: string;
}

export interface DraftAdminQuestionRequest {
  messages: AdminChatMessage[];
  current_draft: AdminQuestionDraft | null;
}

export interface DraftAdminQuestionResponse {
  assistant_message: string;
  draft: AdminQuestionDraft;
  similar_questions: SimilarQuestion[];
  duplicate_assessment: DuplicateAssessment;
}

export interface SaveAdminQuestionRequest {
  prompt: string;
  options: string[];
  correct_option_index: number;
}

export interface SaveAdminQuestionResponse extends SaveAdminQuestionRequest {
  id: number;
  has_embedding: boolean;
}
