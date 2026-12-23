# Enterprise Intelligent Knowledge Assistant

A modular, local-first enterprise document governance foundation built with **Python**, **Streamlit**, **SQLite**, **Pydantic**, **Pandas**, and **Pytest**.

> **Current Stage:** Week 01 — Collect permitted enterprise documents, define supported formats and document access boundaries, curate a representative question set, and exclude unauthorized content.

---

## Features Implemented in Week 01

- **Document Inventory & Controlled Lifecycle**
  - Register document metadata (unique ID `DOC-XXXX`, name, owner, department, format, version, access scope, description, original location) with optional raw file upload.
  - Safe local storage separated across `data/uploads/`, `data/approved/`, and `data/rejected/` with filename sanitization, unique naming, overwrite prevention, path-containment checks, and 25 MB size limits.
  - Controlled workflow (`pending_review` → `approved` / `rejected`; `unauthorized` → `excluded`). No document is auto-approved.
  - Duplicate detection, search by name/ID, multi-facet filtering, metadata editing, reviewer decision metadata, and audit logging (`governance_audit_log` without file contents).
- **Supported Format & Structural Validation**
  - Allowed formats: `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, `.xlsx` (storage & metadata only — text extraction is **not** implemented in Week 01).
  - Validates extension, MIME type, file size, and lightweight content signatures (`%PDF-`, OOXML ZIP structure for `.docx`/`.xlsx`, and full-payload UTF-8 / NUL-byte checks for `.txt`/`.md`/`.csv`).
  - Explicitly blocks executable, script, and archive formats (`.exe`, `.bat`, `.cmd`, `.ps1`, `.sh`, `.dll`, `.zip`, `.rar`, `.7z`, `.js`, `.vbs`).
- **Access Boundary Enforcement**
  - Backend-enforced classifications: `PUBLIC` (`public_internal`), `DEPARTMENT` (`department_only`), `RESTRICTED` (`team_restricted`, `confidential`), and `UNAUTHORIZED` (`unauthorized`).
  - Unauthorized and unknown-owner documents cannot be approved; rejected documents never enter the approved collection.
- **Representative Question Set**
  - Full CRUD (Create, Edit, Delete with confirmation), search/filter, document linking (`FOREIGN KEY ... ON DELETE SET NULL`), six evaluation categories, status tracking (`answerable` / `unverified` / `unanswerable`), and automated source authorization audits.
- **Dashboard & Verification Report**
  - Live SQLite metrics (no hardcoded counts) and a 10-check Verification Report using honest `PASS`, `WARNING`, `PENDING`, and `FAIL` statuses.

---

## Technology Stack

| Component | Technology | Version |
| :--- | :--- | :--- |
| Language | Python | `3.12.10` |
| Frontend UI | Streamlit | `1.69.0` |
| Data Handling | Pandas | `2.3.3` |
| Validation & Models | Pydantic | `2.13.4` |
| Local Database | SQLite3 | `3.49.1` |
| Testing | Pytest | `8.4.2` |

No paid APIs, cloud services, vector databases, embedding models, transformers, LLMs, or agentic frameworks are included in Week 01.

---

## Installation & Quick Start (Windows / Local)

```powershell
# 1. Clone the repository
git clone <your-repo-url>
cd Enterprise_Intelligent_Knowledge_Assistant

# 2. (Optional) Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install minimal dependencies
pip install -r requirements.txt
```

### Run the Streamlit Application

```powershell
streamlit run app.py
```

The application automatically initializes the required local folders (`data/database/`, `data/uploads/`, `data/approved/`, `data/rejected/`, `data/sample/`) and the SQLite schema (`0.3.0-week01-hardened`) on first launch.

### Run the Test Suite

```powershell
pytest
```

All automated tests use isolated temporary SQLite databases and temporary storage folders — no company data is used or modified. *(If your environment restricts pytest's default cache/temp directory, run `pytest --basetemp=<temp_dir> -o cache_dir=<cache_dir>`.)*

---

## Architecture Overview

```text
app.py                          # Thin Streamlit entry point & navigation dispatch
config/settings.py              # Centralized paths, formats, MIME types, access scopes
frontend/
  components/                   # Reusable sidebar, header, KPI metric cards
  views/                        # Dashboard, Document Inventory, Access Boundaries,
                                # Representative Question Set, Verification Report
backend/
  database/                     # SQLite connection (WAL + FK enforcement) & migrations
  models/                       # Pydantic schemas (Document, Question)
  repositories/                 # Parameterized SQL queries only
  services/                     # Format, Storage, Access Control, Document, Question, Verification
  validators/                   # Metadata & governance validation rules
data/                           # Local storage zones (.gitkeep tracked; DB & uploads ignored)
tests/                          # Unit & integration test suites
docs/                           # Architecture, Week 01 requirements & archived plans
assets/styles/main.css          # Theme-compatible enterprise CSS
```

---

## Current Week 01 Limitations

- **Data Population Pending:** The repository ships with **no preloaded enterprise documents or fake company records**. After cloning and starting the app, Inventory Completeness, Representative Question Coverage, and Overall Week 01 Readiness honestly report `PENDING` until permitted organization data is registered.
- **Identity & Authentication:** Access-boundary enforcement validates metadata and explicit authorization flags locally. Real user accounts, RBAC, and SSO are deferred to future stages.
- **Content Scanning:** Format validation checks headers, OOXML container structure, and UTF-8/NUL integrity, not comprehensive antivirus/malware scanning.
- **Scope Boundary:** Text extraction, chunking, embeddings, vector databases, semantic search, RAG, LLM integration, and agentic workflows are intentionally deferred to future weekly assignments.

---

## Source Archive & Git Hygiene

`.gitignore` excludes all local databases (`*.db`, `*.sqlite`, `*.sqlite3`), WAL/SHM/journal files, `.env` and secret files, Python caches, virtual environments, temporary uploads/approved/rejected documents, and generated test artifacts while preserving `.gitkeep` placeholders.

---

## Documentation

- [Project Architecture](docs/project_architecture.md)
- [Week 01 Requirements](docs/week01_requirements.md)
- [Week 01 Foundation Plan (Archived)](docs/project-history/week01-foundation-plan.md)
- [Week 01 Stage 2 Plan (Archived)](docs/project-history/week01-stage2-plan.md)
