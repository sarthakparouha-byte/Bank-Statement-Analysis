# AAVAS BSA Analyser — AI-Powered Bank Statement Analysis System

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Backend-Flask%20REST%20API-0f294a?logo=flask)](https://flask.palletsprojects.com/)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite%20%2B%20Tailwind-1d4ed8?logo=react)](https://vitejs.dev/)
[![Ollama](https://img.shields.io/badge/Local%20AI-Ollama-black)](https://ollama.com/)
[![SQLAlchemy](https://img.shields.io/badge/Database-SQLite%20%2F%20PostgreSQL--ready-0284c7)](https://www.sqlalchemy.org/)

An enterprise-oriented, **privacy-first Bank Statement Analysis (BSA)** web application designed for **Aavas Financiers Limited** credit and loan analysts.

It ingests customer bank statements (**Digital PDF, Scanned PDF via OCR, CSV, and Excel**), extracts and normalises transactions, validates running balances, categorises cash flows, detects recurring income, existing EMIs, and cheque/ECS/NACH returns, enriches deterministic metrics with **locally hosted LLM observations via Ollama**, supports manual review/correction with full audit trails, and exports executive **PDF** and 8-sheet **Excel** reports.

> **Core Principle:** The LLM never calculates totals or makes automatic loan approve/reject decisions. All financial figures are computed deterministically with Pandas/NumPy and linked back to supporting bank transactions.

---

## Processing Pipeline

```mermaid
flowchart LR
    A["Bank Statement<br/>(PDF / Scanned PDF / CSV / XLSX)"] --> B["Upload & Type Detection"]
    B --> C["Modular Parsers<br/>(PyMuPDF / pdfplumber / OpenCV + Tesseract / OpenPyXL)"]
    C --> D["Cleaning & Normalisation"]
    D --> E["Validation & Balance Reconciliation"]
    E --> F["Transaction Categorisation"]
    F --> G["Deterministic Financial Engine<br/>(Pandas / NumPy)"]
    G --> H["Local Ollama LLM<br/>(Pydantic JSON Schema)"]
    H --> I["React Analytics Dashboard"]
    H --> J["PDF & 8-Sheet Excel Reports"]
```

---

## Key Capabilities

- **Multi-format Document Processing**: Digital PDF (`PyMuPDF` + `pdfplumber` with text-layout fallback), Scanned PDF (`OpenCV` preprocessing + `Tesseract OCR`), CSV (auto delimiter & encoding detection), and Excel (`OpenPyXL`).
- **Modular Bank Parser Architecture**: Extensible `BaseStatementParser` interface so bank-specific layouts can be added cleanly.
- **Validation & Balance Reconciliation**: Checks date validity, debit/credit consistency, duplicate entries, chronological / reverse-chronological ordering, and running balance reconciliation (`Previous + Credit - Debit = Current` within ₹1.00 tolerance).
- **Deterministic Financial Engine** (`backend/app/analytics/financial_analyzer.py`):
  - Monthly cash flow breakdown with partial-month coverage notes
  - Genuine income vs internal/self-transfer separation
  - Recurring income source detection (frequency, regularity score, concentration)
  - Confirmed loan obligations vs potential EMI-like payments (excludes SIPs, bank charges, rent, utilities)
  - Cheque bounce, ECS/NACH return & failure tracking with automatic charge deduplication
  - Average daily balance (ADB), volatility (CV), low-balance occurrences & liquidity stress windows
  - Explainable, evidence-linked risk indicators
- **Local AI Observations via Ollama** (`backend/app/ai/llm_analyzer.py`):
  - Configurable via `OLLAMA_BASE_URL` and `OLLAMA_MODEL` (never hardcoded)
  - Treats bank narrations as untrusted data (prompt-injection hardened)
  - Redacts long account numbers and PANs before constructing LLM payloads
  - Strictly validates responses with Pydantic (`LLMResponseSchema`) and forbids auto approve/reject decisions
  - Gracefully falls back when Ollama is offline — deterministic analytics always work
- **Interactive Transaction Review & Audit Trail**: Editable transaction table with search, sorting, filtering, pagination, flagging, original-value preservation (`original_values_json`), and one-click analysis re-runs.
- **Executive Reporting**:
  - Branded internal **PDF report** (`ReportLab`)
  - Formatted **8-sheet Excel workbook** (`OpenPyXL`): `Summary`, `Monthly Analysis`, `Transactions`, `Income`, `Expenses`, `EMI Analysis`, `Payment Returns`, `Validation`
- **Security & Privacy Controls**: bcrypt password hashing, JWT authentication, RBAC (`admin`, `analyst`, `viewer`), safe upload path resolution, restricted document serving, audit logs, and zero external AI API calls by default.

---

## Project Structure

```text
Bank-Statement-Analysis/
├── backend/
│   ├── app/
│   │   ├── ai/          # Ollama HTTP client & Pydantic-validated interpreter
│   │   ├── analytics/   # Deterministic Pandas/NumPy financial engine
│   │   ├── models/      # SQLAlchemy ORM models (SQLite / PostgreSQL-ready)
│   │   ├── parsers/     # PDF, OCR, CSV, Excel parsers & type detector
│   │   ├── reports/     # ReportLab PDF & OpenPyXL Excel generators
│   │   ├── routes/      # Flask REST API blueprints
│   │   ├── services/    # Normaliser, validator, categoriser & async pipeline
│   │   ├── utils/       # Auth (bcrypt/JWT), schemas, INR & date utilities
│   │   ├── config.py
│   │   ├── extensions.py
│   │   └── __init__.py
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── components/  # StatusBadge, editable TransactionTable
│   │   ├── context/     # AuthContext
│   │   ├── layouts/     # Enterprise sidebar DashboardLayout
│   │   ├── pages/       # Login, Dashboard, New Analysis, Results, History, Reports, Settings
│   │   ├── services/    # Axios API client with JWT interceptor
│   │   ├── utils/       # INR/date/category formatters
│   │   ├── App.jsx
│   │   └── main.jsx
│   └── package.json
├── sample_data/         # Synthetic Indian bank statement generator & samples
├── tests/               # Pytest unit & full API integration tests
├── .env.example
├── .gitignore
└── README.md
```

---

## Prerequisites

1. **Python 3.11+** (verified on Python 3.13)
2. **Node.js 18+** & npm (verified on Node 22)
3. **Tesseract OCR** *(optional — required only for scanned PDFs)*
   - Windows default path: `C:\Program Files\Tesseract-OCR\tesseract.exe`
4. **Ollama** *(optional — required for local AI narrative observations)*
   - Download from https://ollama.com/download

---

## Quick Start

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/sarthakparouha-byte/Bank-Statement-Analysis.git
cd Bank-Statement-Analysis
Copy-Item .env.example .env
```

Review `.env` and set strong secrets for `SECRET_KEY` and `JWT_SECRET_KEY` before any non-local deployment.

To switch from SQLite to PostgreSQL in production, update `DATABASE_URL`:
```env
DATABASE_URL=postgresql://bsa_user:password@localhost:5432/aavas_bsa
```

### 2. Start Backend (Flask API)

```powershell
cd backend
python -m pip install -r requirements.txt
python run.py
```

The API runs at `http://127.0.0.1:5000`. The SQLite database (`backend/instance/bsa.db`) and default seeded accounts are created automatically on startup.

### 3. Start Frontend (React + Vite)

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** (Vite proxies `/api` requests automatically to `http://127.0.0.1:5000`).

### 4. Configure Local Ollama (Optional)

```powershell
ollama pull llama3.2:3b     # Recommended for 16 GB RAM / CPU laptops (~2.0 GB)
# or: ollama pull llama3.1:8b  (for GPU / higher-RAM machines)
```

Match `OLLAMA_MODEL` in `.env` to the model you pulled:
```env
OLLAMA_ENABLED=true
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=120
```

Visit **Settings** inside the application to confirm **Local LLM (Ollama): Connected**. If Ollama is offline, all deterministic analytics, charts, transaction review, and PDF/Excel reports continue to work seamlessly.

---

## Default Local Demo Accounts

| Role | Username | Default Password (when `.env` is unset) |
|------|----------|-----------------------------------------|
| Analyst | `analyst` | `Aavas@Analyst2026` |
| Admin | `admin` | `Aavas@Admin2026` |

*(If you copied `.env.example`, use the passwords defined in your `.env` file. Change default passwords before any shared deployment.)*

---

## Sample Statements & Testing

Pre-generated synthetic Indian bank statements are included under `sample_data/`:
- `sample_data/hdfc_salaried_6months.csv` — 6-month salaried statement (3 EMIs, self-transfer, NACH return + charge)
- `sample_data/icici_business_statement.xlsx` — 4-month business current account (invoice credits, cash deposits, cheque & NACH returns)
- `sample_data/sbi_digital_statement.pdf` — 3-month digital bordered-table PDF statement
- `sample_data/edge_case_discrepancy.csv` — duplicate entry, balance mismatch & invalid date test case

Regenerate samples anytime:
```powershell
python sample_data/generate_samples.py
```

Run the automated test suite (`12 tests` covering parsing, reconciliation, EMI detection, return deduplication, LLM schema validation/fallback, PDF/Excel reports, and end-to-end API flow):
```powershell
python -m pytest tests/test_bsa.py -v
```

---

## API Reference

| Category | Endpoints |
|----------|-----------|
| Authentication | `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` |
| Dashboard | `GET /api/dashboard/stats`, `GET /api/dashboard/recent-analyses` |
| Statements | `POST /api/statements/upload`, `GET /api/statements`, `GET /api/statements/<id>`, `GET /api/statements/<id>/file`, `DELETE /api/statements/<id>` |
| Processing | `POST /api/statements/<id>/process`, `GET /api/statements/<id>/status` |
| Transactions | `GET /api/statements/<id>/transactions`, `PUT /api/transactions/<id>`, `POST /api/statements/<id>/validate`, `GET /api/categories` |
| Analysis | `POST /api/statements/<id>/analyse`, `GET /api/statements/<id>/analysis` |
| Reports | `GET /api/statements/<id>/report/pdf`, `GET /api/statements/<id>/report/excel` |
| Settings & Admin | `GET /api/settings/status`, `GET /api/settings/audit-logs`, `GET /api/settings/users`, `POST /api/settings/users` |

---

## Application Screens

1. **Login** — Employee sign-in backed by bcrypt + JWT authentication.
2. **Dashboard** — Live KPI counters and recent statement analysis history.
3. **New Analysis** — Metadata form, drag-and-drop upload, PDF preview, and live 8-stage pipeline progress tracker.
4. **Analysis Results** — Tabbed analytics dashboard: Overview & Cash Flow (Recharts), Income Analysis, Expenditure Breakdown, EMIs & Obligations, Bounces & Returns, Risk Indicators & Local AI Observations, Editable Transactions Review, and Validation Summary, plus PDF/Excel downloads.
5. **Analysis History** — Search, filter, reopen, export, or delete previous analyses.
6. **Reports** — One-click PDF and Excel downloads for completed analyses.
7. **Settings** — Live Ollama, Tesseract OCR, and storage/retention status plus Admin audit logs.

---

## Troubleshooting

- **Ollama shows Offline**: Ensure Ollama is running (`http://127.0.0.1:11434/api/tags` responds) and `OLLAMA_MODEL` in `.env` matches a pulled model (`ollama list`).
- **AI step takes ~1–1.5 min**: Normal on CPU-only laptops for `llama3.2:3b`. Deterministic metrics finish in under a second; Ollama keeps the model warm for 10 minutes between runs.
- **Scanned PDF extracts few transactions**: Verify `TESSERACT_CMD` in `.env` and review low-confidence rows in the **Transactions Review** tab.
- **CORS errors**: Confirm the backend is running on port `5000` and `CORS_ORIGINS` includes your frontend URL (`http://localhost:5173`).

---

## Security & Compliance Notice

Never commit `.env`, `backend/uploads/`, `backend/instance/`, or real customer bank statements. Only synthetic/sample data is included in this repository. Before production deployment, complete review against Aavas Financiers' IT, information-security, data-retention, and regulatory compliance requirements.
