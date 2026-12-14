# How Southa Are You? 🇿🇦

> **Live Production App:** [https://southagame.co.za](https://southagame.co.za)

**Southa** is a full-stack, production-grade South African trivia and party game celebrating local culture, history, slang, and general knowledge. Engineered to showcase **AWS Cloud Architecture (SAA-C03)**, **AI Automation**, **Full-Stack Engineering**, and **Linux Systems Administration**.

---

## 🚀 Live Architecture & Infrastructure

Southa is fully deployed and live on a robust, enterprise-grade cloud stack:

- **Frontend:** Built with **React, TypeScript, and Vite**, hosted globally on **Cloudflare Pages** for lightning-fast edge delivery.
- **Backend:** Powered by **FastAPI (Python)**, deployed on an **AWS Ubuntu EC2** instance with an **Elastic IP**, managed via **Caddy** as a reverse proxy with automated SSL/TLS, and secured with custom **AWS Security Groups** (SSH, HTTP, HTTPS).
- **Database & AI:** Hosted on **Neon Serverless PostgreSQL** utilizing **`pgvector`** for semantic similarity search, integrated with **Google Gemini AI** for intelligent question drafting and automated curation.
- **Authentication:** Secured using **Neon Auth** with strict JWT signature verification.

| EC2 Security Groups (Inbound) | Elastic IP Association | Server Backend Live |
| :---: | :---: | :---: |
| ![Inbound SG](public/1.ec2-inbound-sg.png) | ![Elastic IP](public/3.ec2-elacticIP-association.png) | ![Backend Live](public/5.ec2backend-live-from-within-ec2.png) |

---

## 🎮 Game Experience & Guest Mode

Players can jump straight into action with our frictionless **Guest Mode**—allowing users to experience a complete trial round without friction before unlocking full features, leaderboards, and unlimited gameplay upon signing in.

| Sign In & Auth | Guest Mode / Trial Limit | Live Gameplay |
| :---: | :---: | :---: |
| ![Sign In](public/11.frontend-signin-page.png) | ![Guest Mode](public/7.guestmode-live.png) | ![Gameplay](public/3.alembic-migration-initial.png) |

---

## 🤖 AI-Powered Admin Question Workshop

Admins get a dedicated intelligent dashboard (`/admin`) powered by **Google Gemini AI** and vector embeddings to effortlessly curate and expand the game's question bank:

1. **AI Chat Drafts:** Real-time conversational AI prompts for South African cultural, historical, and slang questions.
2. **pgvector Similarity Check:** Automatically detects and prevents duplicate questions by checking cosine distance embeddings against existing database records before approval.

| AI Chatbot Workshop | Live AI Generation | End-to-End Admin Test |
| :---: | :---: | :---: |
| ![Admin Chatbot](public/15.admin-page-ai-chatbot.png) | ![Live AI Working](public/16.admin-page-live-ai-working.png) | ![Admin E2E Test](public/14.end-to-end-test-admin.png) |

---

## 🛠️ Tech Stack & Engineering Highlights

- **Cloud & DevOps:** AWS EC2, Elastic IP, Security Groups, Caddy Web Server, Cloudflare Pages, Linux (Ubuntu), Git / GitHub CI/CD.
- **Backend:** Python 3, FastAPI, SQLAlchemy 2 (Async), Alembic, Pydantic, PyJWT / JWK validation.
- **Database & AI:** PostgreSQL (Neon), `pgvector` embeddings, Google Gemini API (`google-genai`).
- **Frontend:** React 18, TypeScript, Vite, Tailwind-inspired CSS architecture.

---

## ⚙️ Local Development & Setup

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_questions
uvicorn app.main:app --reload
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

---

## 📜 Development & Infrastructure Logs

| Step | Description | Screenshot Reference |
| :--- | :--- | :--- |
| **Server Provisioning** | EC2 repository clone & Ubuntu environment setup | ![Repo Clone](public/4.ec2-server-repo-clone.png) |
| **Troubleshooting & Fixes** | Resolving server environment & dependency constraints | ![Server Fixes](public/6.server-issues-fixed.png) |
| **Database & Migrations** | Alembic schema migrations with `pgvector` support | ![Migration](public/3.alembic-migration-initial.png) |
| **Security & Auth Tests** | JWT signature verification & robust test suite (`pytest`) | ![Tests Passing](public/9.backend-tests-all-pass-auth-and-app.png) |
