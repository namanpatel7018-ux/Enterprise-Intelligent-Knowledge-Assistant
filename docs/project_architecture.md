# Project Architecture — Enterprise Intelligent Knowledge Assistant

## 1. Guiding Principles

This project follows **PRESERVE → PLAN → BUILD → TEST → VERIFY** with strict modular separation:

- **Presentation (`frontend/` & `app.py`)** handles Streamlit layout, forms, tables, and navigation only.
- **Business Logic (`backend/services/` & `backend/validators/`)** enforces format rules, access boundaries, exclusion logic, and verification.
- **Data Access (`backend/repositories/`)** encapsulates all SQLite queries using parameterized SQL.
- **Domain Models (`backend/models/`)** define validated Pydantic schemas.
- **Configuration (`config/settings.py`)** centralizes paths, supported formats, blocked formats, and access scopes.

## 2. Layer Diagram

```text
app.py
  └── frontend/ (components + views)
        └── backend/services/
              ├── backend/validators/
              ├── backend/models/
              └── backend/repositories/
                    └── backend/database/ (SQLite)
```

## 3. Storage Zones

| Folder | Purpose | Version Controlled |
| :--- | :--- | :--- |
| `data/database/` | Local SQLite metadata database | No (`.gitkeep` only) |
| `data/uploads/` | Raw unreviewed intake area | No (`.gitkeep` only) |
| `data/approved/` | Verified, permitted documents | No (`.gitkeep` only) |
| `data/rejected/` | Excluded or unauthorized files | No (`.gitkeep` only) |
| `data/sample/` | Clearly labeled sample files (optional) | Yes |

## 4. Extension Strategy for Future Weeks

Future weekly assignments (document parsing, chunking, embeddings, hybrid retrieval, RAG, citations, bounded agentic workflows, and evaluation) should be added as new cohesive modules under `backend/services/` and new views under `frontend/views/` without rewriting the Week 01 foundation.
