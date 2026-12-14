# How Southa Are You?

Southa is a South African trivia and party game celebrating local culture, history, slang, and general knowledge. Test your knowledge across multiple game modes, beat the timer, and see how South African you really are.

![Frontend Sign In](public/11.frontend-signin-page.png)

A South African trivia and party game. Originally a Java / Spring Boot backend with a
SvelteKit frontend; the backend has been rebuilt in Python (FastAPI + PostgreSQL) while
the SvelteKit frontend has been rebuilt in React.

**Status:** frontend live (React rewrite completed with Auth & Admin Question Workshop); backend in progress - FastAPI app, models, health check, migrations, question seeding, Neon Auth JWK verification, and admin AI question ingestion/drafting in place.

## Frontend Overview & Admin Question Workshop

The React frontend features complete user authentication, guest limits, gameplay rounds, and a dedicated **Admin Question Workshop** (`frontend/src/pages/AdminPage.tsx`) powered by AI chatbot interactions:
- **01 · Draft**: AI-assisted question chat where admins can prompt topics, places, persons, or difficulties (e.g. asking for South African music or history questions and getting immediate live AI suggestions and drafts).
- **02 · Review**: Approval preview and duplicate review using pgvector embeddings before approving and adding questions to the Southa! question pool.

### Frontend Screenshots

| Frontend Sign In | Guest Limit | Admin Question Workshop | Gameplay | Registration / Auth |
| :---: | :---: | :---: | :---: | :---: |
| ![Sign In](public/11.frontend-signin-page.png) | ![Guest Limit](public/12.frontend-guest-limit.png) | ![Admin Chatbot](public/15.admin-page-ai-chatbot.png) | ![Gameplay](public/3.alembic-migration-initial.png) | ![Register](public/1.health-check-ssl-mode-error.png) |

| Admin Ingestion Setup | End-to-End Admin Test |
| :---: | :---: |
| ![LangChain Install](public/13.langchain-install.png) | ![Admin E2E Test](public/14.end-to-end-test-admin.png) |

## Backend Rebuild Log

Screenshots for each step are in [`public/`](public).

### 1. Health check and SSL

The first `GET /health` failed because the connection used SSL and the database rejected
it; matching the SSL setting fixed it. It now also reports the pgvector version.

![SSL mode error](public/1.health-check-ssl-mode-error.png)
![Healthy database connection](public/2.1.terminal-healthy-db-connection.png)
![Health check succeeding](public/2.browser-healthcheck-success-ssl-removed.png)

### 2. Initial Alembic migration

Alembic reads the URL from app settings, so credentials stay in `.env`. The first revision
creates `questions` (768-dimension pgvector `embedding`), `user_profiles` and
`guest_sessions`. Gotcha: the revision imports `pgvector.sqlalchemy`; without it,
autogenerate output fails.

![Initial migration](public/3.alembic-migration-initial.png)
![Successful migration](public/3.1terminal-successful-initial-migration-remember-pgvector-import.png)

### 3. Seeding questions into Neon

`backend/data/questions.json` holds the questions as a list:

```json
[{"prompt": "Which colour is NOT on the South African flag?", "correct_option_index": 0,
  "options": ["Orange", "Green", "Black", "Blue"]}]
```

`backend/scripts/seed_questions.py` validates each entry (non-empty prompt, four options,
index 0-3) and inserts through the API's async session; existing prompts are skipped, so
re-running is safe:

```powershell
python -m scripts.seed_questions             # data/questions.json
python -m scripts.seed_questions path.json   # any other file
```

![Seeding into Neon](public/4.seeding-script-success.png)

The first run loaded all 10 questions into Neon; re-runs report them as skipped.

### 4. Tests for the round rules

`backend/tests/test_quiz.py` covers the guest one-round limit, the 30-second limit (a late
round is rejected without burning quota), the 20-rounds-per-24h player limit and the admin
bypass, running the API against an in-memory SQLite session. Run `python -m pytest` from
`backend/`.

![All four round tests passing](public/5.test-guest-admin-round.png)

### 5. Neon Auth tokens and their tests

`backend/app/core/auth.py` adds `get_optional_auth_user_id`. With a Bearer token it fetches
the signing key from `NEON_AUTH_URL/.well-known/jwks.json` (cached for five minutes),
verifies the JWT (RS256/ES256/EdDSA, issuer and audience must match the auth origin) and
returns the `sub`. No header means guest, a malformed header is 401, and a missing
`NEON_AUTH_URL` is 503. The round endpoints still accept `X-Auth-User-Id` for now.

`backend/tests/test_auth.py` covers the guest path, the 401 and 503 cases and valid versus
expired RS256 tokens:

![Auth dependency added, round tests still passing](public/6.new-auth-dependency-test-passed.png)

Gotcha: `PyJWK.from_algorithm()` does not exist. Build the test key from the RSA public key
instead - `RSAAlgorithm.to_jwk()` to a dict, then `PyJWK`:

```python
jwk_dict = json.loads(RSAAlgorithm.to_jwk(public_key))
jwk_dict["kid"] = "test-kid-1"
jwk = PyJWK(jwk_dict)
```

Before the fix the suite failed with `AttributeError: type object 'PyJWK' has no attribute
'from_algorithm'`; afterwards all six tests pass:

![Auth test failing on the JWK helper](public/7.auth-test-failure-jwt.png)
![All auth and round tests passing](public/8.auth-test-passed-jwt.png)

### 6. Admin AI Question Ingestion, Workshop & E2E Tests

`backend/app/api/admin.py` and `backend/app/services/question_ai_service.py` introduce AI-powered question drafting and ingestion using Google Gemini (configurable via `GOOGLE_API_KEY`, `GEMINI_CHAT_MODEL`, `GEMINI_EMBEDDING_MODEL`, and `GEMINI_EMBEDDING_DIMENSIONS`). 

Admin access is guarded by `require_admin_user` in `backend/app/core/auth.py`, which verifies that the authenticated user profile exists in the database and has the `admin` role (returning `401` if unauthenticated or `403` if unauthorized).

`backend/tests/test_admin_ingestion.py` validates the admin workflow end-to-end, covering unauthenticated access rejections, non-admin role blocks, AI draft previews, duplicate similarity checks with pgvector embeddings, and question ingestion.

![LangChain / AI Service Setup](public/13.langchain-install.png)
![Admin E2E Test Suite](public/14.end-to-end-test-admin.png)
![Admin Question Workshop Live Test](public/15.admin-page-ai-chatbot.png)

## AWS EC2 Backend Cloud Setup

Setting up AWS EC2 for hosting the backend application:

![EC2 Inbound Security Group](public/cloud/1.ec2-inbound-sg.png)
![EC2 Outbound Security Group](public/cloud/2.ec2-outboud-sg.png)
![EC2 Elastic IP Association](public/cloud/3.ec2-elacticIP-association.png)

## Tech Stack

React + TypeScript + Vite (frontend) — FastAPI, SQLAlchemy 2 async, Alembic,
Pydantic Settings (backend) — PostgreSQL on Neon with pgvector & Google Gemini AI service.

## Repository Layout

```
frontend/     # React frontend app (including Admin Question Workshop pages & API client)
backend/
  app/        # api routers (quiz, health, admin), core settings + auth, db engine + models, services (quiz & question_ai)
  alembic/    # migrations
  data/       # questions.json
  scripts/    # seed_questions.py
  tests/      # pytest suite (test_auth, test_quiz, test_admin_ingestion)
public/       # README screenshots
```

## Running Locally

**Frontend:** `cd frontend && npm install && npm run dev`

**Backend:** `backend/.env` needs `DATABASE_URL` (e.g.
`postgresql+asyncpg://user:password@host:5432/dbname`), `SECRET_KEY`, and optional `GOOGLE_API_KEY`.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi "uvicorn[standard]" "sqlalchemy[asyncio]" asyncpg alembic pgvector pydantic-settings google-genai
alembic upgrade head
python -m scripts.seed_questions
uvicorn app.main:app --reload
```

`GET /health` shows database status and pgvector version.

## Troubleshooting & Deployment Gotchas

1. **API base URL** - `PUBLIC_API_BASE_URL` in config was missing `/api/v1`
   (404s). Set the full root, e.g. `https://southagame.onrender.com/api/v1`.
2. **Cold starts** - free-tier backends spin down; the offline waiting room polls
   `/api/v1/health` and gates login/game access until `200 OK`.
3. **MCQ scoring** - the game-over screen showed weighted points over question count; it
   now shows `4 / 5 Correct`.
4. **Database SSL mode** - the engine passes `ssl=True` for hosted Postgres; a local
   database without TLS fails the health check. Use TLS or drop the arg locally.
