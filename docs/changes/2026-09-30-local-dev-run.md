# Change Log: 2026-09-30 — Local Development Servers Launched & Live Verification

**Date**: 2026-09-30  
**Team Leadership**: Partha Shankar (Team Lead & AI Systems Engineer)  
**System**: VerdictIQ  
**Status**: All Services Active and Responding  

---

## 1. Summary of Active Local Services

All three architectural layers of **VerdictIQ** are actively running locally:

| Service Layer | Local URL | Port | Process / Framework | Health Status |
| :--- | :--- | :--- | :--- | :--- |
| **Backend REST & SSE API** | `http://127.0.0.1:8002` | `8002` | FastAPI + Uvicorn with auto-reload | **HTTP 200 OK** (`/health`) |
| **Interactive Web Application** | `http://127.0.0.1:5173` | `5173` | React 19 + TypeScript + Vite Dev Server | **HTTP 200 OK** |
| **Portal & Research Site** | `http://127.0.0.1:4321` | `4321` | Astro 5 Static & Documentation Server | **HTTP 200 OK** |

---

## 2. Access Credentials & Test Accounts

- **Litigation Counsel Account**:
  - Email: `advocate@verdictiq.com`
  - Password: `Password123!`
  - Role: Primary Advocate (Full features enabled)
- **Corporate Counsel Account**:
  - Email: `demo@verdictiq.com`
  - Password: `Password123!`

---

## 3. Key Feature Pages to Test Locally

1. **Dashboard**: `http://127.0.0.1:5173/dashboard`
2. **AI Legal Draft Generator**: `http://127.0.0.1:5173/drafts`
   - Select pleading template (Anticipatory Bail, Quashing 482, Writ 226, 138 NI Act).
   - Live section-by-section pleading editor and instant court A4 PDF download.
3. **JurisConsult AI Chatbot**: `http://127.0.0.1:5173/chat`
   - Test IndiaCode verified statutory lookup (Article 21, BNS/BNSS provisions).
   - Precedent focus mode for analyzing similar cases.
4. **New Legal Research Session**: `http://127.0.0.1:5173/research/new`
   - Input legal facts to run the 6-stage precedent retrieval pipeline.
5. **Interactive API Documentation (Swagger)**: `http://127.0.0.1:8002/api/docs`
