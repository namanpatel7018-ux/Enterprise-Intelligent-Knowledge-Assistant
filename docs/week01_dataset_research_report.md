# Week 01 — Open-Source Enterprise Dataset Research & Licensing Report

**Project:** Enterprise Intelligent Knowledge Assistant  
**Prepared:** 2026-12-24  
**Local Storage Target:** `D:\Enterprise_Intelligent_Knowledge_Assistant\data\datasets\` *(excluded from Git via `.gitignore`)*  
**Download Status:** **No bulk downloads executed.** This report documents licensing, formats, storage requirements, and a recommended small local subset for review prior to collection.

> **Important Governance Notice:**  
> Public and synthetic datasets listed here are **external open-source research assets**. They must **never** be represented as company-owned, confidential, or company-approved enterprise documents.

---

## 1. Candidate Comparison Matrix

| Dataset | Official Source | Publisher / Owner | Classification | Primary Formats | Approximate Full Size | License | Week 01 Recommendation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Microsoft SynthDocQA** | [microsoft/SynthDocQA (Hugging Face)](https://huggingface.co/datasets/microsoft/SynthDocQA) | Microsoft | **Synthetic** | `.pdf` (`grounding_pdfs_v2/`, 100 PDFs), `.json` (`ALL_queries.json`, ~6.89 MB, 9,798 questions) | **~1.37 GB** total | `CDLA-Permissive-2.0` | **PRIMARY RECOMMENDED** (small PDF + mapped QA subset only) |
| **EnterpriseRAG-Bench** | [onyx-dot-app/EnterpriseRAG-Bench (GitHub)](https://github.com/onyx-dot-app/EnterpriseRAG-Bench) / [Hugging Face](https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench) | Onyx (`onyx-dot-app`) | **Synthetic** | JSON / Parquet (500,000+ docs, 500 questions across 9 simulated SaaS tools) | **~1.41 GB** total (512,462 rows) | `MIT License` | **DEFER / DO NOT BULK DOWNLOAD** (optional tiny future sample for multi-source testing) |
| **BizDocBench** | [DocSlicer/BizDocBench (GitHub)](https://github.com/DocSlicer/BizDocBench) / [Hugging Face](https://huggingface.co/datasets/DocSlicer/BizDocBench) | DocSlicer | **Real-Public** | Multi-format business docs (`.pdf`, `.docx`, `.pptx`, `.html`; 77 docs across 6 categories) | Lightweight code repo; corpus assets on Hugging Face | Code: `MIT`; Data metadata: `Apache-2.0` (source copyrights remain with original publishers) | **SECONDARY / SELECTIVE** (pick only Week 01-supported `.pdf`/`.docx`; exclude `.pptx`/`.html`) |

---

## 2. Detailed Evaluation & License Evidence

### 2.1 Microsoft SynthDocQA
- **Official Source:** `https://huggingface.co/datasets/microsoft/SynthDocQA`
- **Paper Context:** *"The Missing Corpus: Infinite Ground Truth for File-Grounded Enterprise LLM Evaluation"*
- **License:** **Community Data License Agreement – Permissive, Version 2.0 (`CDLA-Permissive-2.0`)**
  - **Commercial & Research Use:** Explicitly permitted, including modification and building downstream AI/ML systems.
  - **Redistribution Condition:** Section 2.1 requires making the text of `CDLA-Permissive-2.0` (or link `https://cdla.dev/permissive-2-0/`) available with any redistributed data.
  - **Attribution Requirement:** `CDLA-Permissive-2.0` removes mandatory formal credit notices, though **best-practice attribution to Microsoft SynthDocQA** will be preserved in our local manifest and metadata notes.
  - **Derived Results:** Section 3 places no license restrictions on computational results or trained models.
- **Structure & Size:**
  - Total repository size on Hugging Face: **~1.37 GB**
  - `grounding_pdfs_v2/`: **100 synthetic PDF documents** covering business prose, complex tables, charts, forms, scanned pages, handwriting, and infographics.
  - `ALL_queries.json`: **~6.89 MB** containing **9,798 ground-truth questions**, grounding references, and structured evaluation assertions.
- **Suitability for Repeated Future RAG & Agentic AI Testing:** **HIGH.**
  - Retaining a small subset of PDFs alongside their filtered entries from `ALL_queries.json` provides **deterministic, repeatable ground truth** for Week 02 parsing, future chunking/retrieval evaluation, citation verification, and bounded Agentic AI testing — with zero proprietary data risk.
  - Document-to-question mappings, license text (`CDLA-Permissive-2.0`), and original Hugging Face source URLs can be preserved side by side under `data/datasets/synthdocqa/`.

### 2.2 EnterpriseRAG-Bench
- **Official Sources:**
  - GitHub: `https://github.com/onyx-dot-app/EnterpriseRAG-Bench`
  - Hugging Face: `https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench`
- **License:** **MIT License**
  - Permits use, copying, modification, and redistribution with copyright notice and license text preserved.
- **Structure & Size:**
  - **~1.41 GB** total on Hugging Face (~512,462 rows: 500,000+ synthetic documents and 500 evaluation questions across 9 simulated enterprise tools: Slack, Gmail, Linear, Google Drive, HubSpot, Fireflies, GitHub, Jira, Confluence).
  - Primarily structured tabular/text records (JSON/Parquet) rather than standalone office files (`.pdf`/`.docx`).
- **Assessment:** **Do not download the full corpus.** Its 500K+ scale exceeds Week 01 local governance needs and does not directly exercise the Week 01 binary file-format validators (`.pdf`, `.docx`, `.xlsx`). It is a strong candidate only for **later retrieval/scale benchmarking** if a tiny filtered slice is needed.

### 2.3 BizDocBench
- **Official Sources:**
  - GitHub: `https://github.com/DocSlicer/BizDocBench`
  - Hugging Face: `https://huggingface.co/datasets/DocSlicer/BizDocBench`
- **License & Redistribution Caveat:**
  - Benchmark code: **MIT License**
  - Benchmark data/annotations: **Apache-2.0**
  - **Important Restriction:** The corpus consists of **77 real-world publicly available business/technical documents** (legal, financial, technical, academic, policy, business). Individual source-document copyrights remain bound to their **original publishers/creators**. Redistribution rights vary per underlying document.
- **Format Compatibility with Week 01:**
  - Contains `.pdf`, `.docx`, `.pptx`, and `.html`.
  - Our Week 01 application explicitly supports `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, and `.xlsx` only. Any `.pptx` or `.html` files from BizDocBench **must be excluded** unless Week 01 format policy is changed.
- **Assessment:** Useful as a **secondary check** for realistic `.pdf` and `.docx` layouts once individual document licenses are inspected, **not** recommended as the primary redistributable test corpus.

---

## 3. Recommended Small Representative Local Sample

To keep local storage lightweight and repeatable without downloading full datasets (~2.8 GB combined):

1. **Microsoft SynthDocQA — Recommended Primary Subset**
   - **Files:** `5–10` synthetic PDFs from `grounding_pdfs_v2/` covering prose, tables, charts, forms, and compliance-style layouts, **plus** `ALL_queries.json` (~6.89 MB) filtered locally to only the questions mapped to those `5–10` PDFs (plus `CDLA-Permissive-2.0` license notice).
   - **Estimated Local Storage:** **~50–150 MB** (exact per-PDF sizes vary; confirm before downloading).
   - **Why:** Synthetic ground truth, cleanest permissive license (`CDLA-Permissive-2.0`), exact PDF format supported by Week 01, and reusable across future RAG and Agentic AI phases.
2. **EnterpriseRAG-Bench**
   - **Recommendation:** **Skip downloading in Week 01** (0 MB downloaded). Revisit only if a future phase needs simulated multi-app SaaS records.
3. **BizDocBench**
   - **Recommendation:** **Optional manual selection later** of `2–3` clearly licensed `.pdf` or `.docx` documents only; exclude `.pptx` and `.html`.

---

## 4. Storage, Attribution & Git Hygiene Plan

- **Local directory:** `D:\Enterprise_Intelligent_Knowledge_Assistant\data\datasets\`
  - Suggested layout once approved for collection:
    ```text
    data/datasets/
    ├── .gitkeep              # Tracked placeholder
    ├── synthdocqa/           # Ignored by Git
    │   ├── LICENSE.txt       # CDLA-Permissive-2.0 text
    │   ├── pdfs/             # 5-10 selected PDFs from grounding_pdfs_v2/
    │   └── queries_subset.json
    ```
- **Git exclusion:** `data/datasets/*` (with `!data/datasets/.gitkeep`) is excluded in `.gitignore` so no downloaded dataset files or archives are committed to GitHub.
- **Manifest:** See [week01_dataset_manifest.csv](week01_dataset_manifest.csv) for the structured 10-column manifest.
- **Classification rule:** All open-source/synthetic datasets are tagged `sample` / `public_internal` (for local testing only) and explicitly marked **synthetic** or **real-public** — never company-owned or company-approved.

---

## 5. Collection Restrictions & Next Step

- **No files have been downloaded yet.**
- Do **not** modify `app.py`, `backend/`, `frontend/`, or the SQLite schema for this research step.
- Do **not** commit downloaded PDFs, JSON query dumps, or dataset archives to GitHub.
---

## 6. Actual Controlled Collection Results (2026-12-24)

**Status:** **Completed (5 synthetic PDFs + mapped QA subset collected locally; Git-ignored).**  
**Pinned Hugging Face Revision:** `d7dc206a40e9f0371f32319a0fb5d1e18f433fc1`  
**Local Location:** `D:\Enterprise_Intelligent_Knowledge_Assistant\data\datasets\synthdocqa\`  
**License File Saved:** `data/datasets/synthdocqa/LICENSE.txt` (`CDLA-Permissive-2.0`, 2,389 bytes, from official SPDX license text)  
**Attribution File Saved:** `data/datasets/synthdocqa/ATTRIBUTION.md`

| Filename | Size (Bytes) | Size (MB) | Valid `%PDF-` | Questions | Element Types Covered | SHA-256 |
| :--- | ---: | ---: | :---: | ---: | :--- | :--- |
| `doc_0000_s1045958549.pdf` | 42,209,012 | 40.25 MB | Yes | 235 | `form`(42), `figure`(85), `table`(64), `annotation`(38), `text_block`(6) | `80ff0ed8e097d6ed7b16bda1b711022fd389ee24422ec4e5da807f1bac8ab7e2` |
| `doc_0000_s341236940.pdf` | 29,883,444 | 28.50 MB | Yes | 221 | `form`(32), `figure`(74), `table`(64), `annotation`(48), `text_block`(3) | `3ee483577671bdcf377778aaf623d81f396ddb2339d62b01e88588e7b2aa3251` |
| `doc_0000_s164140691.pdf` | 33,514,970 | 31.96 MB | Yes | 217 | `form`(25), `figure`(87), `table`(61), `annotation`(38), `text_block`(6) | `cfd0752657d088c54deec042dfa9eaa06f8157a3c273d61402a86331439c03e5` |
| `doc_0000_s2135251044.pdf` | 26,951,150 | 25.70 MB | Yes | 190 | `form`(25), `figure`(58), `table`(64), `annotation`(37), `text_block`(6) | `91d2d29e3c401013ecbc5f8fb8889cd689b69aa9e6f162e6dbe1650535600795` |
| `doc_0000_s567418186.pdf` | 28,990,254 | 27.65 MB | Yes | 167 | `form`(33), `figure`(63), `table`(63), `annotation`(2), `text_block`(6) | `6eee7c6c8f322cd1aa3c05951c7ad50c35462e5f2c4978af5332c6616a257c26` |
| `queries_subset.json` | 653,011 | 0.62 MB | N/A (JSON) | **1,030** | Exact `refs[].filePath` filter; `0` unresolved refs | `aa5719fbb3127b9bce49b552440447ae59afe82e273a8eeeb297f739ca9ef07e` |

- **Total PDF size:** `161,548,830` bytes (**154.07 MB**)
- **Mapping integrity:** `0` missing/unresolved PDF references; every selected PDF has between 167 and 235 mapped questions with preserved `Id`, `query`, `refs[]` (including `Artifact_ID`, `element_type`, `filePath`), and `assertions[]`.
- **Important Compatibility Finding:** Each collected SynthDocQA PDF is **25.70–40.25 MB**, which exceeds the current Week 01 app's default `max_file_size_bytes = 25 MB` upload limit in `config/settings.py`. Application code was **not** modified; handle this limit explicitly in Week 02 if these PDFs are ingested through the UI.

