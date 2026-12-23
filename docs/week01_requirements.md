# Week 01 Requirements

## Assignment Statement

**Week 01:** Collect permitted enterprise documents. Define supported formats and document access boundaries.

### Required Deliverables

1. Inventory permitted documents with:
   - Owner
   - Format
   - Version
   - Access scope
2. Define a representative question set (including expected refusal / out-of-scope cases).
3. Exclude unauthorized content.

## Out of Scope for Week 01

The following are intentionally deferred to future weekly assignments:

- Document text extraction / parsing pipelines
- Chunking, embeddings, and vector databases
- Transformer / LLM integrations
- RAG answer generation and citations
- Agentic AI workflows
- External cloud services or paid APIs
- External / remote databases

## Supported Formats Policy

- **Allowed:** `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, `.xlsx`
- **Explicitly Blocked:** `.exe`, `.bat`, `.cmd`, `.ps1`, `.sh`, `.dll`, `.zip`, `.rar`, `.7z`, `.js`, `.vbs`

## Access Scope Boundaries

- `public_internal` — General internal documents permitted after owner approval.
- `department_only` — Restricted to owning department members.
- `team_restricted` — Restricted to a named team/project.
- `confidential` — Sensitive content excluded from future RAG unless explicitly authorized later.
- `unauthorized` — Automatically excluded from knowledge use.
