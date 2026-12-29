# Week 02 — Stage 3: Manual Extraction Validation Report

**Project:** Enterprise Intelligent Knowledge Assistant  
**Repository:** `D:\Enterprise_Intelligent_Knowledge_Assistant`  
**Validated Date:** `2026-12-29`  
**Method:** Extracted all 5 registered synthetic Microsoft SynthDocQA PDFs (`DOC-0001`–`DOC-0005`) via `ExtractionService.extract_registered_sample()`, saved outputs strictly to Git-ignored `data/extracted/`, and manually compared **15 representative passages** (3 per document, covering `form`, `table`, `figure`, `annotation`, and `text_block` content types) against the original PDF page text (`pymupdf`) and `data/datasets/synthdocqa/queries_subset.json`.

> **Governance Note:** All 5 documents are **synthetic external research samples** (`is_sample=True`, `approval_status=pending_review`). They are never classified as employer-owned or employer-approved. No PDFs or extracted JSON artifacts are committed to GitHub.

---

## 1. Extraction Run Summary (All 5 SynthDocQA PDFs)

| Document UID | Filename | Status | Pages | Pages w/ Text | Sections | Tables | Outline Headings | Heuristic Headings | Artifact Size (`data/extracted/`) |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `DOC-0001` | `doc_0000_s1045958549.pdf` | `success` | 50 | 50 | 1,138 | 64 | 0 | 118 | `814,692` bytes |
| `DOC-0002` | `doc_0000_s341236940.pdf` | `success` | 48 | 48 | 1,491 | 61 | 0 | 141 | `1,013,104` bytes |
| `DOC-0003` | `doc_0000_s164140691.pdf` | `success` | 46 | 46 | 924 | 58 | 0 | 122 | `665,855` bytes |
| `DOC-0004` | `doc_0000_s2135251044.pdf` | `success` | 39 | 39 | 1,022 | 48 | 0 | 93 | `744,011` bytes |
| `DOC-0005` | `doc_0000_s567418186.pdf` | `success` | 38 | 38 | 787 | 52 | 0 | 90 | `542,309` bytes |

- **Totals:** **221 / 221 pages extracted** (`0` empty-text pages), **5,362 sections**, **283 structured tables**, **0 embedded TOC outline entries**, **564 flagged heuristic headings** (`heading_source="heuristic"`).
- **Metadata preservation:** Every artifact keeps `embedded_metadata` (`format`, `producer`, `size_bytes`, `page_count`, `empty_text_pages`, `toc_entry_count`, `table_count`, `estimated_body_font_size`) and `governance_metadata` (13 Week 01 keys including `document_uid`, `owner`, `version`, `access_scope`, `approval_status`, `is_sample`, `authorization_note`, `notes`) cleanly separated with zero overwrites.

---

## 2. Fifteen Representative Passage Comparisons

| # | Doc ID / Filename | Page (1-idx) | Content Type | Query ID | Original PDF Passage (Excerpt) | Extracted Passage / Table Snippet | Verdict | Explanation / Notes |
| :-: | :--- | :-: | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | `DOC-0001` (`doc_0000_s1045958549.pdf`) | 2 | `form` | `Q1` | `Capital Expenditure Approval Form Form No: FIN-CAPEX-2026-01 Instructions: Complete all required fields w...` | `Capital Expenditure Approval Form Form No: FIN-CAPEX-2026-01 Instructions: Complete all required fields w...` | **EXACT** | Form number verbatim match; 5 tables extracted on page 2. |
| 2 | `DOC-0001` (`doc_0000_s1045958549.pdf`) | 25 | `table` | `Q98` | `Entity Business Case & Returns Financial Impact & Funding Expected ROI (5-y...` | `Entity Business Case & Returns Financial Impact & Funding Expected ROI (5-y...` | **EXACT** | Table header and row content matched verbatim; 1 table extracted on page 25. |
| 3 | `DOC-0001` (`doc_0000_s1045958549.pdf`) | 5 | `text_block` | `Q17` | `Financial Case: ROI, Payback, Risk-Adjusted NPV, and Funding Requirements (2026–2031) The financial analysis for the proposed asse...` | `Financial Case: ROI, Payback, Risk-Adjusted NPV, and Funding Requirements (2026–2031) The financial analysis for the proposed asse...` | **EXACT** | Section title and prose matched verbatim with en-dash preserved. |
| 4 | `DOC-0002` (`doc_0000_s341236940.pdf`) | 2 | `table` | `Q6673` | `Table 1: Project Milestone Tracker Milestone ID Milestone Description Target Date Budget (USD '000) Completion (%) MS-01 Macro env...` | `Table 1: Project Milestone Tracker Milestone ID Milestone Description Target Date Budget (USD '000) Completion (%) MS-01 Macro env...` | **EXACT** | Table heading and column headers matched verbatim; 1 table extracted on page 2. |
| 5 | `DOC-0002` (`doc_0000_s341236940.pdf`) | 18 | `figure` | `Q6611` | `Option A (Summa ry) Option B (Summa ry) Decision / Endors ement Core Prod...` | `Option A (Summa ry) Option B (Summa ry) Decision / Endors ement Core Prod...` | **PARTIAL** | Matches original PDF text layer, but embedded PDF kerning splits words (`Summa ry`, `Endors ement`). |
| 6 | `DOC-0002` (`doc_0000_s341236940.pdf`) | 7 | `annotation` | `Q6524` | `nts receivable days outstanding increased to 47 days from 38 days in Q2. Bad debt provisions were...` | `nts receivable days outstanding increased to 47 days from 38 days in Q2. Bad debt provisions were...` | **EXACT** | Highlighted phrase `47 days` and surrounding text extracted verbatim. |
| 7 | `DOC-0003` (`doc_0000_s164140691.pdf`) | 27 | `figure` | `Q3076` | `Cash Position and Short-Term Funding Opening Cash Balance (Start of Quarter) * 125000000 Projected Clo...` | `Cash Position and Short-Term Funding Opening Cash Balance (Start of Quarter) * 125000000 Projected Clo...` | **EXACT** | Figure label and numeric value matched verbatim; 4 tables extracted on page 27. |
| 8 | `DOC-0003` (`doc_0000_s164140691.pdf`) | 2 | `form` | `Q2962` | `Q3 2026 Treasury Liquidity Report Checklist I Reconcile opening and projected closing cash balances across all group bank accounts for Q3...` | `Q3 2026 Treasury Liquidity Report Checklist I Reconcile opening and projected closing cash balances across all group bank accounts for Q3...` | **PARTIAL** | Text matched verbatim, but rendered checkbox glyph extracts as ASCII `I` instead of `[ ]`/`☐`. |
| 9 | `DOC-0003` (`doc_0000_s164140691.pdf`) | 27 | `text_block` | `Q3064` | `Cash Position and Short-Term Funding Opening Cash Balance (Start of Quarter) * 125000000...` | `Cash Position and Short-Term Funding Opening Cash Balance (Start of Quarter) * 125000000...` | **EXACT** | Section title and prose matched verbatim on page 27. |
| 10 | `DOC-0004` (`doc_0000_s2135251044.pdf`) | 13 | `annotation` | `Q5660` | `Monitor / Buffer Support 120 130 82 98 I CRITICAL I Editorial Note: Author's note: The methodo...` | `Monitor / Buffer Support 120 130 82 98 I CRITICAL I Editorial Note: Author's note: The methodo...` | **PARTIAL** | Banner label `CRITICAL` preserved verbatim; decorative bracket/icon renders as `I CRITICAL I`. |
| 11 | `DOC-0004` (`doc_0000_s2135251044.pdf`) | 2 | `table` | `Q5668` | `Operational Excellence Benchmarking Review Checklist I Collect and aggregate process cycle time data for the six primary assembly...` | `Operational Excellence Benchmarking Review Checklist I Collect and aggregate process cycle time data for the six primary assembly...` | **EXACT** | Table/checklist content matched verbatim; 2 tables extracted on page 2. |
| 12 | `DOC-0004` (`doc_0000_s2135251044.pdf`) | 2 | `form` | `Q5614` | `Operational Excellence Benchmarking Review Checklist I Collect and aggregate process cycle time data...` | `Operational Excellence Benchmarking Review Checklist I Collect and aggregate process cycle time data...` | **PARTIAL** | Content preserved verbatim, checkbox glyph extracts as `I` (same PDF glyph quirk as #8). |
| 13 | `DOC-0005` (`doc_0000_s567418186.pdf`) | 31 | `text_block` | `Q7756` | `FY2025 Consolidated Financial Performance and Shareholder Returns Full-year revenue was $12.4B total for FY2025 ended December 31,...` | `FY2025 Consolidated Financial Performance and Shareholder Returns Full-year revenue was $12.4B total for FY2025 ended December 31,...` | **EXACT** | Section heading, `$12.4B` figure, and date matched verbatim. |
| 14 | `DOC-0005` (`doc_0000_s567418186.pdf`) | 2 | `figure` | `Q7656` | `Investors and Analysts — Full-Year Revenue, Operating Margins, Earnings Per Share and Segment Performance...` | `Investors and Analysts — Full-Year Revenue, Operating Margins, Earnings Per Share and Segment Performance...` | **EXACT** | Spoke label `Operating Margins` and surrounding text extracted verbatim. |
| 15 | `DOC-0005` (`doc_0000_s567418186.pdf`) | 38 | `annotation` | `Q7793` | `engine before the next board presentation on 2024-12-10.` | `engine before the next board presentation on 2024-12-10.` | **EXACT** | Annotated date `2024-12-10` and surrounding phrase extracted verbatim. |

### Verdict Tally (15 Comparisons)
- **EXACT:** `11 / 15` (`73.3%`)
- **PARTIAL:** `4 / 15` (`26.7%` — all due to PDF glyph/kerning encoding in the source PDFs, zero dropped text!)
- **MISMATCH:** `0 / 15` (`0.0%`)

---

## 3. Heuristic Heading Audit (False Positives Observed)

Because all 5 SynthDocQA PDFs lack embedded PDF TOC bookmarks (`toc_entry_count = 0`), every detected heading is **honestly flagged `heading_source="heuristic"`** with an explicit warning.

Observed heuristic false positives on cover/masthead pages (all caused by `estimated_body_font_size = 8.0` and oversized decorative typography):
- `DOC-0001 p.1`: `'CF'` (logo monogram, lvl 1), `'C O R E V A U L T F I N A N C I A L'` (spaced brand masthead, lvl 3)
- `DOC-0002 p.1`: `'IP\nIRONBRIDGE PARTNERS'` (logo/masthead, lvl 2)
- `DOC-0004 p.1`: `'C O R E V A U LT F I N A N C I A L'` (spaced masthead with kerning split, lvl 2)
- `DOC-0005 p.1`: `'“Strategic Intelligence”'` (tagline, lvl 2)

True positive headings correctly detected:
- `DOC-0002 p.2`: `'Table 1: Project Milestone Tracker'` (lvl 2)
- `DOC-0004 p.2`: `'Financial Performance Summary'` (lvl 3)
- `DOC-0001 p.1`: `'Capital Investment Request for'` / `'Risk-Adjusted NPV and Funding'` (split across two lines)

---

## 4. Known Limitations & Recommendations

1. **No extraction code defects found requiring risky refactoring:** Zero pages lost text, zero `MISMATCH` passages occurred, and `embedded_metadata` + `governance_metadata` remain strictly separated.
2. **PDF glyph/kerning artifacts:** Checkboxes extract as `I` and some diagram labels contain intra-word spaces (`Summa ry`). A lightweight text-normalization pass can be considered in Week 03 (chunking/cleaning) rather than mutating raw Week 02 extracted text.
3. **Heuristic heading noise:** Cover-page monograms/taglines are flagged `heading_source="heuristic"` so downstream stages can filter or down-weight them.
4. **Local-only artifacts:** All 5 JSON files in `data/extracted/` remain Git-ignored.
5. **Visual inspection note:** Comparisons were performed directly against the embedded PDF text layer via PyMuPDF rather than manual screenshot rendering.
