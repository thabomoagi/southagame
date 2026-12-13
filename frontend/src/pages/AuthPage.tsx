import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { signInWithEmail, signUpWithEmail } from "../auth/client";

interface AuthPageProps {
  adminMode?: boolean;
  onAuthenticated: () => void;
  onContinueAsGuest: () => void;
}

type Mode = "signIn" | "signUp";

type FieldErrors = {
  email?: string;
  password?: string;
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateEmail(value: string): string | undefined {
  if (!value.trim()) {
    return "Enter your email address.";
  }

  if (!EMAIL_PATTERN.test(value.trim())) {
    return "That does not look like a valid email address.";
  }

  return undefined;
}

function validatePassword(value: string): string | undefined {
  if (!value) {
    return "Enter your password.";
  }

  return undefined;
}

function EyeIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M2.5 12s3.5-7 9.5-7 9.5 7 9.5 7-3.5 7-9.5 7-9.5-7-9.5-7Z" />
      <circle cx="12" cy="12" r="2.75" />
    </svg>
  );
}

function EyeOffIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 3l18 18" />
      <path d="M10.6 5.2A9.9 9.9 0 0 1 12 5c6 0 9.5 7 9.5 7a17 17 0 0 1-2.6 3.5" />
      <path d="M6.4 6.5A17 17 0 0 0 2.5 12s3.5 7 9.5 7a9.7 9.7 0 0 0 4.1-.9" />
      <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
    </svg>
  );
}

function AlertIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7.5v5" />
      <path d="M12 16.4h.01" />
    </svg>
  );
}

export function AuthPage({
  adminMode = false,
  onAuthenticated,
  onContinueAsGuest,
}: AuthPageProps) {
  const [mode, setMode] = useState<Mode>("signIn");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);

  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const errorRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (error) {
      errorRef.current?.focus();
    }
  }, [error]);

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
    setFieldErrors({});
  }

  function handleTabKey(e: KeyboardEvent<HTMLButtonElement>) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") {
      return;
    }

    e.preventDefault();
    const next: Mode = mode === "signIn" ? "signUp" : "signIn";
    switchMode(next);
    requestAnimationFrame(() => {
      document.getElementById(`auth-tab-${next}`)?.focus();
    });
  }

  function handleEmailBlur() {
    setFieldErrors((prev) => ({ ...prev, email: validateEmail(email) }));
  }

  function handlePasswordBlur() {
    setFieldErrors((prev) => ({
      ...prev,
      password: validatePassword(password),
    }));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    const nextErrors: FieldErrors = {
      email: validateEmail(email),
      password: validatePassword(password),
    };
    setFieldErrors(nextErrors);

    if (nextErrors.email) {
      emailRef.current?.focus();
      return;
    }

    if (nextErrors.password) {
      passwordRef.current?.focus();
      return;
    }

    setBusy(true);

    try {
      const res =
        mode === "signUp"
          ? await signUpWithEmail(email, password, name)
          : await signInWithEmail(email, password);

      if (res?.error) {
        setError(res.error.message || "Authentication failed");
        return;
      }

      setPassword("");
      onAuthenticated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  const isSignUp = mode === "signUp";
  const submitLabel = isSignUp ? "Create account" : "Sign in";
  const busyLabel = isSignUp ? "Creating account..." : "Signing in...";

  return (
    <main className="auth-page">
      <section className="auth-brand" aria-labelledby="auth-brand-title">
        <div className="auth-brand-inner">
          <div className="auth-brand-top">
            <span className="auth-logo-tile">
              <img
                src="/logo.webp"
                alt=""
                width={64}
                height={64}
                loading="eager"
              />
            </span>
            <span className="auth-wordmark">Southa!</span>
          </div>

          <p className="eyebrow">A South African quiz</p>

          <h1 id="auth-brand-title" className="auth-headline">
            Know your <span>South Africa.</span>
          </h1>

          <p className="auth-lede">
            {adminMode
              ? "Sign in with your admin account to review and add quiz questions."
              : "Sign in to save your score, or jump straight in as a guest. No downloads, no fuss."}
          </p>

          {adminMode ? (
            <ul className="auth-points">
              <li>Draft new South African trivia</li>
              <li>Review similar questions before saving</li>
            </ul>
          ) : (
            <ul className="auth-points">
              <li>Play in your browser</li>
              <li>Jump in as a guest anytime</li>
            </ul>
          )}
        </div>
      </section>

      <div className="auth-form-side">
        <div className="auth-card">
          {!adminMode && (
            <div
              className="auth-tabs"
              role="tablist"
              aria-label="Account access"
            >
              <button
                type="button"
                id="auth-tab-signIn"
                className="auth-tab"
                role="tab"
                aria-selected={mode === "signIn"}
                aria-controls="auth-panel"
                tabIndex={mode === "signIn" ? 0 : -1}
                onClick={() => switchMode("signIn")}
                onKeyDown={handleTabKey}
              >
                Sign in
              </button>
              <button
                type="button"
                id="auth-tab-signUp"
                className="auth-tab"
                role="tab"
                aria-selected={isSignUp}
                aria-controls="auth-panel"
                tabIndex={isSignUp ? 0 : -1}
                onClick={() => switchMode("signUp")}
                onKeyDown={handleTabKey}
              >
                Create account
              </button>
            </div>
          )}

          <div
            id="auth-panel"
            role={adminMode ? undefined : "tabpanel"}
            aria-labelledby={adminMode ? undefined : `auth-tab-${mode}`}
          >
            <div className="auth-heading">
              <h2 className="auth-title">
                {adminMode
                  ? "Admin sign in"
                  : isSignUp
                    ? "Create your account"
                    : "Welcome back"}
              </h2>
              <p className="auth-subtitle">
                {adminMode
                  ? "Sign in to continue to the question workshop."
                  : isSignUp
                    ? "Save your progress and pick up right where you left off."
                    : "Sign in to keep your score and continue playing."}
              </p>
            </div>

            {error && (
              <div
                className="form-alert"
                role="alert"
                tabIndex={-1}
                ref={errorRef}
              >
                <AlertIcon />
                <span>{error}</span>
              </div>
            )}

            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              {isSignUp && (
                <div className="field">
                  <label className="field-label" htmlFor="auth-name">
                    <span>Display name</span>
                    <span className="field-optional">Optional</span>
                  </label>
                  <input
                    id="auth-name"
                    className="field-input"
                    type="text"
                    autoComplete="name"
                    placeholder="Thandi"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>
              )}

              <div className="field">
                <label className="field-label" htmlFor="auth-email">
                  <span>Email</span>
                </label>
                <input
                  id="auth-email"
                  className="field-input"
                  type="email"
                  inputMode="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  required
                  ref={emailRef}
                  value={email}
                  aria-invalid={Boolean(fieldErrors.email)}
                  aria-describedby={
                    fieldErrors.email ? "auth-email-error" : undefined
                  }
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (fieldErrors.email) {
                      setFieldErrors((prev) => ({
                        ...prev,
                        email: undefined,
                      }));
                    }
                  }}
                  onBlur={handleEmailBlur}
                />
                {fieldErrors.email && (
                  <p className="field-error" id="auth-email-error">
                    {fieldErrors.email}
                  </p>
                )}
              </div>

              <div className="field">
                <label className="field-label" htmlFor="auth-password">
                  <span>Password</span>
                </label>
                <div className="input-wrap">
                  <input
                    id="auth-password"
                    className="field-input"
                    type={showPassword ? "text" : "password"}
                    autoComplete={isSignUp ? "new-password" : "current-password"}
                    placeholder={isSignUp ? "Choose a password" : "Your password"}
                    required
                    ref={passwordRef}
                    value={password}
                    aria-invalid={Boolean(fieldErrors.password)}
                    aria-describedby={
                      fieldErrors.password ? "auth-password-error" : undefined
                    }
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (fieldErrors.password) {
                        setFieldErrors((prev) => ({
                          ...prev,
                          password: undefined,
                        }));
                      }
                    }}
                    onBlur={handlePasswordBlur}
                  />
                  <button
                    type="button"
                    className="icon-button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    aria-pressed={showPassword}
                    onClick={() => setShowPassword((value) => !value)}
                  >
                    {showPassword ? <EyeOffIcon /> : <EyeIcon />}
                  </button>
                </div>
                {fieldErrors.password && (
                  <p className="field-error" id="auth-password-error">
                    {fieldErrors.password}
                  </p>
                )}
              </div>

              <button
                type="submit"
                className="btn btn-primary btn-block"
                disabled={busy}
                aria-busy={busy}
              >
                {busy && <span className="spinner" aria-hidden="true" />}
                <span>{busy ? busyLabel : submitLabel}</span>
              </button>
            </form>

            {!adminMode && (
              <>
                <div className="auth-divider">
                  <span>or</span>
                </div>

                <button
                  type="button"
                  className="btn btn-secondary btn-block"
                  onClick={onContinueAsGuest}
                >
                  Continue as guest
                </button>
              </>
            )}

            {!adminMode && !isSignUp && (
              <p className="auth-note">
                You can create an account at any time.
              </p>
            )}

            <p className="sr-only" role="status" aria-live="polite">
              {busy ? busyLabel : ""}
            </p>
          </div>
        </div>
      </div>
    </main>
  );
}
