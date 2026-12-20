# OutcomeIQ System Architecture

**Official Project Title:** AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level  
**Institution:** Ashokrao Mane Group of Institutions (AMGOI), Kolhapur — Department of Computer Science and Engineering (2026–2027)

## 1. Layered Architecture Overview

OutcomeIQ separates presentation, API orchestration, OCR extraction, statistical/ML computation in R, and persistence/storage into distinct decoupled layers:

1. **Frontend (`frontend/`)**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts + TanStack Query + React Hook Form + Zod. Communicates exclusively with FastAPI via `/api/*`.
2. **Backend Orchestrator (`backend/`)**: FastAPI + SQLAlchemy + Pydantic + OpenCV + PyTesseract + ReportLab + OpenPyXL + StorageService. Handles JWT authentication, RBAC authorization, input validation, OCR image preprocessing/parsing, PDF/Excel generation, and internal HTTP delegation to the R Plumber engine.
3. **R Analytics & Machine Learning Engine (`r-engine/`)**: R 4.x + Plumber + `quanteda` + `text2vec` + `dplyr` + `tidyr` + `rpart` + `randomForest` + `caret`. Acts as the authoritative statistical and ML calculation engine on port `8001`.
4. **Persistence & Storage (`database/` & `storage/`)**: PostgreSQL 17 normalized 38-table relational database with Row-Level Security policies, plus Supabase Storage integration with automatic persistent Local Mode fallback.

## 2. Mermaid System Architecture Diagram

```mermaid
flowchart TB
    U["Users: Admin / Faculty / HOD"] --> FE["React + TypeScript Frontend (Vite :5173)"]
    FE -->|"HTTPS / REST + JWT"| API["FastAPI Backend (:8000)"]

    subgraph DataValidation ["Ingestion & Preprocessing"]
        API --> CSV["Pandas CSV / Excel Validator"]
        API --> OCR["OpenCV Deskew & Contrast + Tesseract OCR"]
    end

    subgraph REngine ["R Plumber Analytics & ML Engine (:8001)"]
        API -->|"Internal HTTP JSON"| PL["Plumber REST Router"]
        PL --> NLP["quanteda + text2vec (CO ID & CO-PO Similarity)"]
        PL --> ATT["dplyr + tidyr (CO, PO, PSO Attainment)"]
        PL --> ML["rpart + randomForest (Training & Prediction)"]
    end

    subgraph Persistence ["Database & Private Storage"]
        API --> PG[("PostgreSQL 17 + RLS Policies")]
        API --> ST{"Storage Mode"}
        ST -->|"Credentials Present"| SB["Supabase Private Buckets"]
        ST -->|"Local Development"| LS["Local Persistent Storage (./storage)"]
    end

    API --> RPT["ReportLab PDF + OpenPyXL Excel Generator"]
    RPT --> ST
```

## 3. End-to-End Automated Processing Pipeline

```mermaid
sequenceDiagram
    actor Faculty
    actor HOD
    participant UI as React Frontend
    participant API as FastAPI Backend
    participant OCR as OpenCV + Tesseract
    participant R as R Plumber Engine
    participant DB as PostgreSQL

    Faculty->>UI: Upload Result Image / CSV Marks
    UI->>API: POST /api/ocr/upload
    API->>OCR: Preprocess & Extract Marks + Confidence
    OCR-->>API: Extracted Rows + Warnings
    API->>DB: Save OcrUpload + OcrResult (review_required)
    Faculty->>UI: Review & Confirm Marks
    UI->>API: POST /api/ocr/jobs/{id}/confirm
    API->>DB: Commit Verified StudentMarks
    Faculty->>UI: Generate AI Mapping
    UI->>API: POST /api/mapping/generate
    API->>R: POST /recommend-mapping (TF-IDF + Cosine)
    R-->>API: CO-PO/PSO Matrix + Similarity Explanations
    API->>DB: Save Draft MappingVersion
    Faculty->>UI: Submit for Approval
    HOD->>UI: Approve Mapping
    UI->>API: POST /api/mapping/{id}/approve
    Faculty->>UI: Calculate Attainment
    UI->>API: POST /api/attainment/calculate
    API->>R: POST /calculate-co-attainment & /calculate-po-attainment
    R-->>API: CO, PO, PSO Attainment + Breakdown
    API->>DB: Persist AttainmentRun & Results
```
