# OutcomeIQ REST API Documentation

Interactive Swagger / OpenAPI specification is served live at **`http://localhost:8000/docs`** (FastAPI) and **`http://localhost:8001/__docs__/`** (R Plumber).

## 1. FastAPI Backend Endpoints (`http://localhost:8000/api`)

### Authentication & Profile
- `POST /api/auth/login` — Authenticate with email/password (rate-limited, returns JWT bearer token + user profile)
- `POST /api/auth/logout` — Record logout audit event
- `POST /api/auth/forgot-password` — Issue password reset token
- `POST /api/auth/reset-password` — Reset password using valid token
- `GET /api/auth/demo-status` — Check whether local development demo accounts are enabled
- `GET /api/auth/me` — Get current authenticated user
- `GET /api/profile` & `PATCH /api/profile` — Read and update user profile & preferences
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{id}/toggle-active` — Admin user account management

### Academics, Students & Outcomes
- `GET /api/departments`, `POST /api/departments` (Admin)
- `GET /api/academic-years`, `POST /api/academic-years` (Admin)
- `GET /api/courses`, `POST /api/courses` (Admin), `GET /api/courses/{id}/enrollments`
- `GET /api/students`, `POST /api/students`, `PATCH /api/students/{id}`, `DELETE /api/students/{id}`
- `GET /api/students/{id}/profile` — Student historical performance across assessments
- `POST /api/students/import` — CSV/Excel validation preview (`commit=false`) & batch commit (`commit=true`)
- `GET /api/students/export` — CSV export
- `GET /api/courses/{id}/outcomes`, `POST /api/outcomes/co`, `PATCH /api/outcomes/co/{id}`
- `POST /api/outcomes/recommend-blooms` — Bloom's level verb analysis via R
- `GET /api/outcomes/po`, `PATCH /api/outcomes/po/{id}` (Admin versioned update)
- `GET /api/outcomes/pso`, `PATCH /api/outcomes/pso/{id}` (Admin versioned update)

### Assessments, Marks & OCR
- `GET /api/assessments`, `POST /api/assessments`
- `GET /api/assessments/{id}/marks`, `POST /api/assessments/{id}/marks`
- `POST /api/marks/import` — CSV/Excel validation preview & commit
- `GET /api/assessments/{id}/template?format=csv|xlsx` — Downloadable question-wise marks template
- `GET /api/surveys`, `POST /api/surveys/{id}/responses`
- `POST /api/ocr/upload` — Upload PNG/JPG/JPEG/PDF, run OpenCV preprocessing + Tesseract OCR
- `GET /api/ocr/jobs`, `GET /api/ocr/jobs/{id}`
- `POST /api/ocr/jobs/{id}/confirm` — Validate & save faculty-reviewed OCR marks

### AI Mapping, Attainment & Machine Learning (Delegated to R Engine)
- `POST /api/mapping/identify-co` — R TF-IDF + Bloom's CO recommendation
- `POST /api/mapping/generate` — Generate draft CO-PO/PSO matrix via R similarity engine
- `GET /api/mapping/{courseId}`, `PUT /api/mapping/{courseId}`
- `POST /api/mapping/{id}/submit`, `POST /api/mapping/{id}/approve` (HOD/Admin)
- `GET /api/mapping/{courseId}/export` — Download Excel matrix
- `GET /api/policies`, `POST /api/policies`, `PATCH /api/policies/{id}` (Admin)
- `POST /api/attainment/calculate` — Execute CO, PO & PSO attainment in R
- `GET /api/attainment/co/{courseId}`, `GET /api/attainment/po/{departmentId}`, `GET /api/attainment/pso/{departmentId}`
- `POST /api/ml/train` — Train Decision Tree, Random Forest & Baseline in R
- `POST /api/ml/predict` — Real-time prediction from saved `.rds` R model
- `GET /api/ml/metrics`, `GET /api/ml/models`, `GET /api/ml/predictions`

### Reports, Storage, Insights & Operations
- `POST /api/reports/generate`, `GET /api/reports`, `GET /api/reports/{id}/download?format=pdf|excel`
- `GET /api/dashboard`, `GET /api/insights`, `GET /api/health`
- `GET /api/storage/status`, `GET /api/storage/files`, `POST /api/storage/upload`, `GET /api/storage/files/{id}/download`, `DELETE /api/storage/files/{id}`
- `GET /api/jobs`, `GET /api/jobs/{id}`
- `GET /api/notifications`, `PATCH /api/notifications/{id}/read`, `POST /api/notifications/read-all`
- `GET /api/improvements`, `POST /api/improvements`, `PATCH /api/improvements/{id}`
- `GET /api/audit-logs` (Admin/HOD)
- `GET /api/settings`, `PATCH /api/settings` (Admin)

## 2. Internal R Plumber Endpoints (`http://localhost:8001`)

- `GET /health` — R runtime & package verification
- `POST /recommend-blooms` — Bloom's verb matching
- `POST /identify-co` — `quanteda` + `text2vec` TF-IDF cosine similarity + Bloom's alignment
- `POST /recommend-mapping` — Automated CO-PO & CO-PSO strength scoring (0–3)
- `POST /calculate-co-attainment` — `dplyr`/`tidyr` Step 1–6 CO attainment calculator
- `POST /calculate-po-attainment` — Weighted PO & PSO attainment + department aggregation
- `POST /ml/train` — Trains & evaluates `rpart`, `randomForest`, and baseline
- `POST /ml/predict` — Loads `active_model.rds` and predicts risk & attainment level
- `GET /ml/metrics` — Returns persisted evaluation metrics
