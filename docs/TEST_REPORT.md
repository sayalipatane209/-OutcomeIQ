# OutcomeIQ Automated & E2E Test Report

**Verified Date:** 2026-12-20  
**Environment:** Windows 11 (Local Mode), PostgreSQL 17.12 (`:5433`), R 4.6.2 Plumber (`:8001`), Python 3.13.1 FastAPI (`:8000`), React 18 Vite (`:5173`), Tesseract OCR v5.4.0.

---

## 1. R Analytics & ML Unit Tests (`testthat`)

**Command:**
```powershell
cd r-engine\tests
Rscript testthat.R
```

**Observed Output:**
- `attainment`: **14 passed** (including exact 60 eligible / 45 passing = `75%` Level 3 verification, exact `CO1=80%(3)` + `CO2=70%(2)` -> `76%` PO verification, zero-strength PO returning `N/A`, absent `exclude` vs `zero`, multi-CO allocation weights, missing survey policies)
- `mapping`: **5 passed** (Bloom's verb recommendation, `quanteda` + `text2vec` TF-IDF CO identification, CO-PO mapping strengths `0`–`3`)
- `ml`: **10 passed** (1,050+ synthetic dataset generation, untrained model guard returning `MODEL_NOT_TRAINED`, `rpart` + `randomForest` + baseline training, held-out prediction probability sum = `1.0`)
- **Total:** `[ FAIL 0 | WARN 0 | SKIP 0 | PASS 29 ]` in `6.5s`

---

## 2. FastAPI Backend Integration Tests (`pytest`)

**Command:**
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v tests/test_api.py
```

**Observed Output (`6 passed` in `14.51s`):**
1. `test_health_and_unauthenticated_protection` — **PASSED** (DB connected, R Engine healthy, unauthenticated `/api/students` blocked with HTTP 401)
2. `test_role_based_access_control` — **PASSED** (Faculty blocked HTTP 403 from user creation & audit logs; HOD & Admin authorized; Dashboard KPIs >= 3 depts, 12 courses, 240 students)
3. `test_r_attainment_and_ml_integration` — **PASSED** (R CO identification, R CO & PO attainment `R-OBE-1.0`, ML metrics trained, live R prediction level `0..3`)
4. `test_mapping_submit_and_hod_approval_workflow` — **PASSED** (R AI mapping draft generation, submit for approval, faculty blocked from self-approving HTTP 403, HOD approval persisted)
5. `test_ocr_extraction_on_sample_result_image` — **PASSED** (OpenCV + Tesseract OCR processed `sample-results/sample_result_sheet_cs501.png`, extracted 12 student rows with confidence `68.26%`)
6. `test_report_generation_and_download` — **PASSED** (ReportLab PDF `%PDF` signature and OpenPyXL `.xlsx` `PK` archive downloaded cleanly)

---

## 3. Frontend Component Tests & Production Build (`Vitest` + `tsc` + `Vite`)

**Commands:**
```powershell
cd frontend
npm run test
npm run build
```

**Observed Output:**
- **Vitest (`src/test/App.test.tsx`):** `3 passed` (`Test Files 1 passed (1)`) in `3.92s`
- **TypeScript + Vite Production Build (`tsc -b && vite build`):** Succeeded in `12.73s` (`dist/index.html`, `dist/assets/index-*.css`, `dist/assets/index-*.js`)

---

## 4. Live Browser End-to-End Verification (`http://localhost:5173`)

Verified interactively in a live browser against running PostgreSQL, R Plumber, FastAPI, and Vite servers:
- **Authentication:** Demo Faculty sign-in (`POST /api/auth/login` -> HTTP 200) redirected to `/dashboard`.
- **Dashboard:** Rendered 10 live KPI cards (`240` students, `12` courses, `82.23%` avg CO, `82.64%` avg PO), centered `PO1–PO12` Radar chart, CO Attainment Bar chart, Semester Trends, Performance Distribution, Department Comparison, CO-PO Heatmap, Insights, and Activity Timeline with **0 console errors** and **0 4xx/5xx API errors**.
- **Modules Navigated:** `/students`, `/outcomes`, `/mapping` (defaults to `CS501`), `/attainment` (defaults to `CS501` with `CO1`–`CO6` rows), `/ocr` (drag-and-drop uploader & job history), `/ml` (real evaluation metrics + live R prediction returning `Level 2`, `MEDIUM RISK`), `/reports`, `/storage` (`Local Mode`), `/workflow` (12 steps), and Dark/Light theme toggle.

---

## 5. Remaining External Configuration (Optional Cloud Mode)

Supabase Cloud authentication and Supabase Storage bucket verification require valid project credentials in `.env`:
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_STORAGE_BUCKET`

When omitted, OutcomeIQ operates completely in verified **Local Mode** (local PostgreSQL 17, local JWT authentication, and persistent local file storage under `./storage`).
