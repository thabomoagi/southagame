import { useCallback, useEffect, useRef, useState } from "react";
import { completeQuizRound, startQuizRound } from "../api/quiz";
import type {
  AnswerInput,
  CompleteRoundResponse,
  StartRoundResponse,
} from "../types/quiz";

interface PlayPageProps {
  isAuthenticated: boolean;
  onRoundCompleted: (result: CompleteRoundResponse) => void;
  onSignOut: () => void;
  onGoToAuth: () => void;
}

const QUESTION_COUNT = 5;

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function PlayPage({
  isAuthenticated,
  onRoundCompleted,
  onSignOut,
  onGoToAuth,
}: PlayPageProps) {
  const [round, setRound] = useState<StartRoundResponse | null>(null);
  const [answers, setAnswers] = useState<AnswerInput[]>([]);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [isStarting, setIsStarting] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const answersRef = useRef<AnswerInput[]>([]);
  const questionIndexRef = useRef(0);
  const submittingRef = useRef(false);
  const questionPromptRef = useRef<HTMLHeadingElement>(null);

  const finishRound = useCallback(
    async (submittedAnswers: AnswerInput[]) => {
      if (!round || submittingRef.current) {
        return;
      }

      submittingRef.current = true;
      setIsSubmitting(true);
      setError(null);

      const completeAnswers = round.questions.map(
        (question) =>
          submittedAnswers.find((answer) => answer.question_id === question.id) ??
          { question_id: question.id, selected_option_index: null },
      );

      try {
        const result = await completeQuizRound({
          round_token: round.round_token,
          answers: completeAnswers,
        });
        onRoundCompleted(result);
      } catch (submitError) {
        submittingRef.current = false;
        setIsSubmitting(false);
        setError(getErrorMessage(submitError));
      }
    },
    [onRoundCompleted, round],
  );

  useEffect(() => {
    if (!round || isSubmitting || secondsLeft === 0) {
      return;
    }

    const expiresAt = new Date(round.expires_at).getTime();
    const timerId = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
      setSecondsLeft(remaining);

      if (remaining === 0) {
        window.clearInterval(timerId);
        void finishRound(answersRef.current);
      }
    }, 250);

    return () => window.clearInterval(timerId);
  }, [finishRound, isSubmitting, round, secondsLeft]);

  useEffect(() => {
    if (round) {
      questionPromptRef.current?.focus();
    }
  }, [questionIndex, round]);

  async function handleStartRound() {
    setIsStarting(true);
    setError(null);

    try {
      const nextRound = await startQuizRound();
      if (nextRound.questions.length !== QUESTION_COUNT) {
        throw new Error("This round could not be started. Please try again.");
      }

      answersRef.current = [];
      questionIndexRef.current = 0;
      submittingRef.current = false;
      setAnswers([]);
      setQuestionIndex(0);
      setSecondsLeft(nextRound.time_limit_seconds);
      setRound(nextRound);
    } catch (startError) {
      setError(getErrorMessage(startError));
    } finally {
      setIsStarting(false);
    }
  }

  function handleSelectAnswer(selectedOptionIndex: number) {
    if (!round || submittingRef.current) {
      return;
    }

    const currentIndex = questionIndexRef.current;
    const question = round.questions[currentIndex];
    if (!question) {
      return;
    }

    const nextAnswers = [
      ...answersRef.current,
      { question_id: question.id, selected_option_index: selectedOptionIndex },
    ];
    answersRef.current = nextAnswers;
    setAnswers(nextAnswers);

    const nextIndex = currentIndex + 1;
    questionIndexRef.current = nextIndex;
    if (nextIndex === round.questions.length) {
      void finishRound(nextAnswers);
      return;
    }

    setQuestionIndex(nextIndex);
  }

  const currentQuestion = round?.questions[questionIndex];

  return (
    <section className="screen">
      <header className="page-head">
        <div className="page-head-text">
          <p className="eyebrow">{round ? "Round in progress" : "Southa! quiz"}</p>
          <h1 className="page-title">
            {round ? "Your questions" : "Ready for a quick round?"}
          </h1>
          <p className="page-sub">
            {round
              ? "Choose an answer to move straight to the next question."
              : "Five questions. Thirty seconds. How well do you know South Africa?"}
          </p>
        </div>

        <div className="page-actions">
          {isAuthenticated ? (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={onSignOut}
            >
              Sign out
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onGoToAuth}
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      {!round ? (
        <div className="card round-ready">
          <div className="play-figure" aria-hidden="true">
            ?
          </div>
          <div className="play-copy">
            <h2>Five questions, one quick round</h2>
            <p>
              Your 30-second timer starts when the questions are ready. Pick an
              answer and the next question appears automatically.
            </p>
          </div>
          {error && (
            <p className="error-text round-error" role="alert">
              {error}
            </p>
          )}
          <button
            type="button"
            className="btn btn-primary round-start"
            onClick={handleStartRound}
            disabled={isStarting}
            aria-busy={isStarting}
          >
            {isStarting && <span className="spinner" aria-hidden="true" />}
            {isStarting ? "Getting questions..." : "Start round"}
          </button>
        </div>
      ) : (
        <>
          <div className="quiz-meta">
            <ol className="quiz-progress" aria-label="Question progress">
              {round.questions.map((question, index) => (
                <li
                  key={question.id}
                  className={
                    index < questionIndex
                      ? "quiz-step is-complete"
                      : index === questionIndex
                        ? "quiz-step is-current"
                        : "quiz-step"
                  }
                  aria-current={index === questionIndex ? "step" : undefined}
                >
                  <span className="sr-only">
                    Question {index + 1}
                    {index < questionIndex
                      ? ", answered"
                      : index === questionIndex
                        ? ", current"
                        : ", not yet answered"}
                  </span>
                  <span aria-hidden="true">{index + 1}</span>
                </li>
              ))}
            </ol>
            <p
              className={`quiz-timer${secondsLeft <= 10 ? " is-low" : ""}`}
              role="timer"
              aria-label={`${secondsLeft} seconds remaining`}
            >
              <span className="quiz-timer-dot" aria-hidden="true" />
              0:{String(secondsLeft).padStart(2, "0")}
            </p>
          </div>

          {currentQuestion && (
            <article className="card quiz-card" aria-labelledby="question-prompt">
              <div className="quiz-card-top">
                <p className="eyebrow">
                  Question {questionIndex + 1} of {round.questions.length}
                </p>
                <span className="quiz-answered">
                  {answers.length}/{round.questions.length} answered
                </span>
              </div>
              <h2
                id="question-prompt"
                className="quiz-prompt"
                ref={questionPromptRef}
                tabIndex={-1}
              >
                {currentQuestion.prompt}
              </h2>
              <div className="quiz-options">
                {currentQuestion.options.map((option, index) => (
                  <button
                    key={`${currentQuestion.id}-${index}`}
                    type="button"
                    className="quiz-option"
                    onClick={() => handleSelectAnswer(index)}
                    disabled={
                      isSubmitting ||
                      secondsLeft === 0 ||
                      answers.length === round.questions.length
                    }
                  >
                    <span className="quiz-option-letter" aria-hidden="true">
                      {String.fromCharCode(65 + index)}
                    </span>
                    <span>{option}</span>
                  </button>
                ))}
              </div>
              {isSubmitting && (
                <p className="quiz-submitting" role="status">
                  <span className="spinner spinner-green" aria-hidden="true" />
                  Checking your answers...
                </p>
              )}
              {error && (
                <div className="quiz-submit-error" role="alert">
                  <p>{error}</p>
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => void finishRound(answersRef.current)}
                  >
                    Try again
                  </button>
                </div>
              )}
            </article>
          )}
        </>
      )}
    </section>
  );
}
