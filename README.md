# OutcomeIQ — Transforming Academic Data into Intelligent Outcomes

> **Official Project Title:** AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level  
> **Institution:** Ashokrao Mane Group of Institutions (AMGOI), Vathar Tarf Vadgaon, Kolhapur, Maharashtra  
> **Department:** Computer Science and Engineering (Academic Year 2026–2027)

OutcomeIQ is a production-style full-stack Outcome-Based Education (OBE) intelligence platform combining **React + TypeScript**, **FastAPI**, **PostgreSQL 17**, **OpenCV + Tesseract OCR**, **R Plumber Analytics & Machine Learning**, automated **PDF/Excel reporting**, and **Supabase / Local private storage**.

---

## 1. Problem Statement & Objectives

Manual Excel-based CO-PO mapping and attainment calculation becomes error-prone and time-consuming as cohorts, assessments, and course outcomes grow. OutcomeIQ automates the full academic lifecycle:

1. Manage departments, academic years, semesters, courses, faculty, and students (240+ seeded cohort records).
2. Extract marks directly from result sheet images (`PNG`, `JPG`, `JPEG`) and `PDF`s using OpenCV image preprocessing and Tesseract OCR.
3. Recommend Course Outcomes (`CO1`–`CO6`) and Bloom's Taxonomy levels from question/outcome text using **R NLP (`quanteda` + `text2vec` TF-IDF & cosine similarity)**.
4. Generate AI-assisted CO-PO (`PO1`–`PO12`) and CO-PSO (`PSO1`–`PSO3`) mapping drafts with similarity explanations, faculty review, and HOD approval workflows.
5. Compute CO, PO, and PSO attainment levels (`Level 0`–`3`) strictly inside the **R Plumber engine** (`dplyr` + `tidyr`) using configurable institutional policies.
6. Train and evaluate **Decision Tree (`rpart`)**, **Random Forest (`randomForest`)**, and **Majority Baseline** models in R on 1,200 labeled synthetic records without data leakage.
7. Generate formatted PDF (`ReportLab`) and Excel (`OpenPyXL`) reports and store artifacts in private cloud buckets (Supabase Storage) or persistent Local Mode storage.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Radix/shadcn-style primitives, Framer Motion, Lucide React, React Router, TanStack Query, Axios, React Hook Form, Zod, Recharts |
| **Backend API** | Python 3.13, FastAPI, Pydantic, SQLAlchemy 2, Psycopg 3, Pandas, NumPy, OpenPyXL, ReportLab, PyJWT, BCrypt, SlowAPI |
| **OCR Engine** | Tesseract OCR v5, PyTesseract, OpenCV (`opencv-python-headless`), Pillow, PyPDF, PyMuPDF |
| **R Analytics & ML** | R 4.6.2, `plumber`, `dplyr`, `tidyr`, `jsonlite`, `ggplot2`, `caret`, `randomForest`, `rpart`, `quanteda`, `text2vec`, `renv`, `testthat` |
| **Database & Storage** | PostgreSQL 17 (38 tables + Row-Level Security), Supabase Storage / Auth (optional), Persistent Local Storage Mode |
| **DevOps & Testing** | Docker, Docker Compose, Pytest, Vitest, R `testthat`, Playwright |

---

## 3. System Architecture

See [docs/ARCHITECTURE.md](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/ARCHITECTURE.md) for Mermaid architecture and sequence diagrams.

```text
React Frontend (:5173)
   ↓ REST + JWT
FastAPI Backend (:8000) ──► OpenCV + Tesseract OCR / CSV & Excel Validation
   ↓ Internal HTTP                                  ↓
R Plumber Engine (:8001)                     PostgreSQL 17 (:5433 / :5432)
   ├── NLP CO Identification (quanteda/text2vec)    ├── 38 Normalized Tables
   ├── CO-PO Similarity Matrix                      └── Row-Level Security Policies
   ├── CO, PO, PSO Attainment (dplyr/tidyr)
   └── ML Models (rpart, randomForest)       Storage (Supabase Private Bucket / Local ./storage)
```

---

## 4. Prerequisites

- **Node.js** `>= 20.x` & `npm`
- **Python** `>= 3.11` (verified on Python `3.13.1`)
- **R** `>= 4.4` (verified on R `4.6.2`) + optional **RStudio**
- **Tesseract OCR** `>= 5.x` (`C:\Program Files\Tesseract-OCR\tesseract.exe` on Windows; `apt install tesseract-ocr` on Linux)
- **PostgreSQL** `>= 15` (verified on PostgreSQL `17.12`)
- Optional: **Docker & Docker Compose**

---

## 5. Installation Instructions

### Windows Setup
1. Install tools (via `winget` if missing):
   ```powershell
   winget install --id RProject.R --exact
   winget install --id UB-Mannheim.TesseractOCR --exact
   ```
2. Install R packages:
   ```powershell
   cd OutcomeIQ\r-engine
   Rscript install_packages.R
   ```
3. Configure Backend Python environment:
   ```powershell
   cd OutcomeIQ\backend
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   ```
4. Configure Frontend packages:
   ```powershell
   cd OutcomeIQ\frontend
   npm install
   ```
5. Copy `.env.example` to `.env`, initialize PostgreSQL, apply migrations (`database/migrations/001_initial_schema.sql` & `002_rls_policies.sql`), and run `database/seeds/seed_data.py`.

### Linux Setup
```bash
sudo apt-get update && sudo apt-get install -y r-base tesseract-ocr libtesseract-dev postgresql python3-venv nodejs npm
cd OutcomeIQ/r-engine && Rscript install_packages.R
cd ../backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd ../frontend && npm install
```

### Docker Compose Setup
```bash
cp .env.example .env
docker compose up --build
```

---

## 6. Running Local Development Services

Start PostgreSQL, R Plumber (`:8001`), FastAPI (`:8000`), and Vite (`:5173`):
- **Windows:** `powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1`
- **Linux/macOS:** `bash scripts/start_all.sh`

**Application URLs:**
- **Frontend:** `http://localhost:5173`
- **FastAPI Backend:** `http://localhost:8000`
- **Swagger / OpenAPI Docs:** `http://localhost:8000/docs`
- **R Plumber Engine:** `http://localhost:8001/health`

---

## 7. Local Demonstration Accounts (Development Only)

When `ENABLE_DEMO_ACCOUNTS=true` and `APP_ENV=development` (disabled automatically in `production`):

| Role | Email | Password | Capabilities |
|---|---|---|---|
| **Administrator** | `admin@outcomeiq.edu` | `OutcomeIQ@2026` | Full platform control, accounts, policies, courses, students, audit logs |
| **HOD (CSE)** | `hod.cse@outcomeiq.edu` | `OutcomeIQ@2026` | Department analytics, approve/reject CO-PO mappings, consolidated reports, audits |
| **Faculty (ML)** | `faculty.ml@outcomeiq.edu` | `OutcomeIQ@2026` | Manage COs, assessments, marks, OCR extraction, mapping drafts, R attainment, ML |

---

## 8. Sample Datasets & OCR Test Images

- `datasets/synthetic_student_performance_ml.csv` — 1,200 labeled synthetic ML records
- `datasets/sample_students_import.csv` — Validated student bulk-import CSV sample
- `datasets/sample_marks_cs501.csv` & `.xlsx` — Question-wise CS501 marks upload samples
- `sample-results/sample_result_sheet_cs501.png` (plus `_tilted.png` & `.pdf`) — Generated result marksheets for live OCR testing

---

## 9. Supabase & Cloud Configuration

OutcomeIQ runs in **Local Mode** out of the box when Supabase variables are unset. To enable Supabase PostgreSQL, Auth, and private Storage buckets:
1. Create a Supabase project and private storage bucket (`outcomeiq-private`).
2. Update `.env`:
   ```ini
   STORAGE_MODE=supabase
   DATABASE_URL=postgresql+psycopg://postgres:<password>@db.<project>.supabase.co:5432/postgres
   SUPABASE_URL=https://<project>.supabase.co
   SUPABASE_ANON_KEY=<anon-key>
   SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
   SUPABASE_STORAGE_BUCKET=outcomeiq-private
   ```
3. Never expose `SUPABASE_SERVICE_ROLE_KEY` in `frontend/` (`VITE_*` variables).

---

## 10. Automated Testing

```powershell
# 1. R Engine unit & calculation tests (testthat)
cd OutcomeIQ\r-engine\tests && Rscript testthat.R

# 2. Backend API, OCR, RBAC & Report integration tests (Pytest)
cd OutcomeIQ\backend && .\.venv\Scripts\pytest -v tests/test_api.py

# 3. Frontend component tests & production build (Vitest + Vite)
cd OutcomeIQ\frontend && npm run test && npm run build
```

---

## 11. Additional Documentation

- [System Architecture](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/ARCHITECTURE.md)
- [API Documentation](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/API_DOCUMENTATION.md)
- [Database Schema & RLS](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/DATABASE_SCHEMA.md)
- [Attainment Formulas](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/ATTAINMENT_FORMULAS.md)
- [ML Model Pipeline](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/ML_MODEL.md)
- [User Manual](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/USER_MANUAL.md)
- [Viva & Project Explanation](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/PROJECT_EXPLANATION.md)
- [Test Report](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/docs/TEST_REPORT.md)
