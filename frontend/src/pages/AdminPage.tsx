import { useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import { draftAdminQuestion, saveAdminQuestion } from "../api/admin";
import type {
  AdminChatMessage,
  AdminQuestionDraft,
  DraftAdminQuestionResponse,
} from "../types/admin";

interface AdminPageProps {
  userLabel: string | null;
  onSignOut: () => void;
}

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function AdminPage({ userLabel, onSignOut }: AdminPageProps) {
  const [messages, setMessages] = useState<AdminChatMessage[]>([]);
  const [prompt, setPrompt] = useState("");
  const [draft, setDraft] = useState<AdminQuestionDraft | null>(null);
  const [review, setReview] = useState<DraftAdminQuestionResponse | null>(null);
  const [isDrafting, setIsDrafting] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accessError, setAccessError] = useState<"unauthorized" | "forbidden" | null>(
    null,
  );
  const [savedMessage, setSavedMessage] = useState<string | null>(null);

  const canInteract = !isDrafting && !isSaving && !accessError;

  function recordRequestError(requestError: unknown) {
    if (requestError instanceof ApiError && requestError.status === 401) {
      setAccessError("unauthorized");
      setError(null);
      return;
    }

    if (requestError instanceof ApiError && requestError.status === 403) {
      setAccessError("forbidden");
      setError(null);
      return;
    }

    setError(getErrorMessage(requestError));
  }

  async function handleDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = prompt.trim();
    if (!content || !canInteract) {
      return;
    }

    const nextMessages = [...messages, { role: "user" as const, content }];
    setMessages(nextMessages);
    setPrompt("");
    setError(null);
    setSavedMessage(null);
    setIsDrafting(true);

    try {
      const response = await draftAdminQuestion({
        messages: nextMessages,
        current_draft: draft,
      });
      setMessages([
        ...nextMessages,
        { role: "assistant", content: response.assistant_message },
      ]);
      setDraft(response.draft);
      setReview(response);
    } catch (requestError) {
      recordRequestError(requestError);
    } finally {
      setIsDrafting(false);
    }
  }

  async function handleSave() {
    if (!draft || !canInteract) {
      return;
    }

    const trimmedPrompt = draft.prompt.trim();
    const trimmedOptions = draft.options.map((option) => option.trim());
    if (trimmedPrompt.length < 5) {
      setError("The question must be at least 5 characters long.");
      return;
    }
    if (
      trimmedOptions.length !== 4 ||
      trimmedOptions.some((option) => !option) ||
      new Set(trimmedOptions).size !== 4
    ) {
      setError("Enter four non-empty, unique answer options.");
      return;
    }
    if (draft.correct_option_index < 0 || draft.correct_option_index > 3) {
      setError("Choose the correct answer before saving.");
      return;
    }

    setError(null);
    setIsSaving(true);
    try {
      const saved = await saveAdminQuestion({
        prompt: trimmedPrompt,
        options: trimmedOptions,
        correct_option_index: draft.correct_option_index,
      });
      setSavedMessage(`Question #${saved.id} saved to the quiz pool.`);
      setMessages([]);
      setDraft(null);
      setReview(null);
    } catch (requestError) {
      recordRequestError(requestError);
    } finally {
      setIsSaving(false);
    }
  }

  function updateDraft(patch: Partial<AdminQuestionDraft>) {
    setDraft((current) => (current ? { ...current, ...patch } : current));
    setError(null);
  }

  const accessMessage =
    accessError === "unauthorized"
      ? "Your session has expired. Sign in again to continue."
      : accessError === "forbidden"
        ? "This account does not have admin access. Your question was not saved."
        : null;

  return (
    <section className="screen admin-screen">
      <header className="page-head admin-page-head">
        <div className="page-head-text">
          <p className="eyebrow">Question workshop</p>
          <h1 className="page-title">Build the quiz, one good question at a time.</h1>
          <p className="page-sub">
            Draft with AI, review possible duplicates, then approve what belongs
            in the Southa! question pool.
          </p>
        </div>
        <div className="page-actions admin-account">
          <span className="status-pill">{userLabel ?? "Admin"}</span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onSignOut}
          >
            Sign out
          </button>
        </div>
      </header>

      {accessMessage && (
        <div className="admin-alert admin-alert--error" role="alert">
          <p>{accessMessage}</p>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onSignOut}
          >
            {accessError === "unauthorized" ? "Sign in again" : "Sign out"}
          </button>
        </div>
      )}
      {error && (
        <p className="admin-alert admin-alert--error" role="alert">
          {error}
        </p>
      )}
      {savedMessage && (
        <p className="admin-alert admin-alert--success" role="status">
          {savedMessage}
        </p>
      )}

      <div className="admin-workspace">
        <section className="card admin-chat" aria-labelledby="admin-chat-title">
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">01 · Draft</p>
              <h2 id="admin-chat-title">Question chat</h2>
            </div>
            <span className="admin-step-tag">AI assisted</span>
          </div>

          <div className="admin-chat-history" aria-live="polite">
            {messages.length === 0 && !isDrafting ? (
              <div className="admin-chat-empty">
                <span className="admin-chat-mark" aria-hidden="true">
                  S
                </span>
                <h3>What should the next question explore?</h3>
                <p>
                  Try a topic, place, person, or difficulty. You can ask for
                  changes after the first draft.
                </p>
              </div>
            ) : (
              messages.map((message, index) => (
                <article
                  className={`admin-chat-message admin-chat-message--${message.role}`}
                  key={`${message.role}-${index}`}
                >
                  <p className="admin-message-label">
                    {message.role === "user" ? "You" : "Southa assistant"}
                  </p>
                  <p>{message.content}</p>
                </article>
              ))
            )}
            {isDrafting && (
              <p className="admin-thinking" role="status">
                <span className="spinner spinner-green" aria-hidden="true" />
                Preparing a draft and checking for similar questions…
              </p>
            )}
          </div>

          <form className="admin-chat-form" onSubmit={handleDraft}>
            <label className="field-label" htmlFor="admin-chat-prompt">
              Describe the question or refinement
            </label>
            <textarea
              id="admin-chat-prompt"
              className="field-input admin-chat-input"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="For example: Make it a little harder and focus on South African music."
              rows={3}
              disabled={!canInteract}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!canInteract || !prompt.trim()}
              aria-busy={isDrafting}
            >
              {isDrafting ? "Working…" : draft ? "Refine draft" : "Create draft"}
            </button>
          </form>
        </section>

        <section
          className="card admin-review"
          aria-labelledby="admin-review-title"
        >
          <div className="admin-section-heading">
            <div>
              <p className="eyebrow">02 · Review</p>
              <h2 id="admin-review-title">Approval preview</h2>
            </div>
            {draft && <span className="admin-step-tag">Not saved</span>}
          </div>

          {!draft ? (
            <div className="admin-review-empty">
              <div className="admin-empty-rule" aria-hidden="true" />
              <h3>Your draft will appear here</h3>
              <p>
                Check every answer and the duplicate review before adding a
                question to the game.
              </p>
            </div>
          ) : (
            <div className="admin-draft-form">
              {review?.duplicate_assessment.is_duplicate && (
                <div className="duplicate-warning" role="status">
                  <strong>Possible duplicate</strong>
                  <p>{review.duplicate_assessment.reason}</p>
                </div>
              )}

              <div className="field">
                <label className="field-label" htmlFor="draft-prompt">
                  Question
                </label>
                <textarea
                  id="draft-prompt"
                  className="field-input admin-draft-prompt"
                  value={draft.prompt}
                  onChange={(event) => updateDraft({ prompt: event.target.value })}
                  rows={3}
                  disabled={!canInteract}
                />
              </div>

              <fieldset className="admin-answer-set" disabled={!canInteract}>
                <legend className="field-label">
                  Answers <span>Choose the correct answer</span>
                </legend>
                {draft.options.map((option, index) => (
                  <div className="admin-answer-row" key={`draft-option-${index}`}>
                    <label className="admin-correct-choice">
                      <input
                        type="radio"
                        name="correct-answer"
                        checked={draft.correct_option_index === index}
                        onChange={() =>
                          updateDraft({ correct_option_index: index })
                        }
                        aria-label={`Mark option ${index + 1} as correct`}
                      />
                      <span className="sr-only">Correct answer</span>
                    </label>
                    <span className="quiz-option-letter" aria-hidden="true">
                      {String.fromCharCode(65 + index)}
                    </span>
                    <input
                      className="field-input admin-answer-input"
                      type="text"
                      value={option}
                      onChange={(event) => {
                        const nextOptions = [...draft.options];
                        nextOptions[index] = event.target.value;
                        updateDraft({ options: nextOptions });
                      }}
                      aria-label={`Answer option ${index + 1}`}
                    />
                  </div>
                ))}
              </fieldset>

              {draft.explanation && (
                <div className="admin-explanation">
                  <p className="field-label">Fact check note</p>
                  <p>{draft.explanation}</p>
                </div>
              )}

              {review && review.similar_questions.length > 0 && (
                <section className="similar-questions">
                  <div className="similar-heading">
                    <h3>Similar questions</h3>
                    <span>{review.similar_questions.length} found</span>
                  </div>
                  <ul>
                    {review.similar_questions.map((question) => (
                      <li key={question.id}>
                        <p>{question.prompt}</p>
                        <span>
                          {Math.round(question.similarity * 100)}% similar
                        </span>
                      </li>
                    ))}
                  </ul>
                  {!review.duplicate_assessment.is_duplicate && (
                    <p className="similar-note">
                      Similarity is a review aid; it does not prevent saving.
                    </p>
                  )}
                </section>
              )}

              <button
                type="button"
                className="btn btn-primary admin-save-button"
                onClick={handleSave}
                disabled={!canInteract}
                aria-busy={isSaving}
              >
                {isSaving && <span className="spinner" aria-hidden="true" />}
                {isSaving ? "Saving question…" : "Approve & save question"}
              </button>
            </div>
          )}
        </section>
      </div>
    </section>
  );
}
