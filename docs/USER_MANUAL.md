# OutcomeIQ User Manual

## Role-Based Quick Start

### 1. Administrator (`admin@outcomeiq.edu`)
- **Students & Courses:** Add or bulk-import students (`PRN, Roll_No, Full_Name, Department_Code`) under **Students**; manage departments, courses, and faculty assignments under **Courses & Faculty**.
- **Outcomes & Policies:** Edit PO1–PO12 or PSO1–PSO3 under **CO / PO / PSO** (automatically preserves historical framework versions). Adjust student score thresholds, Level 1–3 cutoffs, and Direct/Indirect weights under **Settings**.
- **User Accounts & Oversight:** Create new Faculty, HOD, or Admin accounts in **Settings**, inspect immutable activity trails in **Audit Logs**, and monitor private/cloud files in **Cloud Storage**.

### 2. Faculty (`faculty.ml@outcomeiq.edu`)
- **Course Outcomes:** Open **CO / PO / PSO**, choose a course, and add/update CO1–CO6 using **Detect Bloom's Level (R)** for action-verb guidance.
- **Assessments & Marks:** Create Unit Tests, Mid-Semester, End-Semester, Practical, or Assignment records under **Assessments & Marks**. Use **Identify CO (R)** per question, download CSV/Excel templates, or enter marks directly in the ledger.
- **OCR Result Extraction:** Open **OCR Extraction**, drag and drop a scanned PNG/JPG/PDF marksheet (e.g., `sample-results/sample_result_sheet_cs501.png`), inspect extracted rows and confidence badges, correct any flagged cells, and click **Confirm & Save Marks**.
- **CO-PO Mapping:** Open **CO-PO Mapping**, click **Generate AI Mapping (R)**, click any matrix cell (`0`–`3`) to review similarity explanations or override strengths, click **Save Draft**, and **Submit for Approval**.
- **Attainment, ML & Reports:** Recalculate attainment in **Attainment Engine**, predict student support risk in **ML Predictions**, and download PDF/Excel files from **Reports**.

### 3. Head of Department / HOD (`hod.cse@outcomeiq.edu`)
- **Department Analytics:** Filter the **Dashboard** by department, academic year, semester, or course.
- **Approve Mappings:** Visit **CO-PO Mapping**, switch to a `submitted` version (e.g., `AD502` or `AD401`), review AI similarity scores and overrides, and click **Approve** or **Reject** with comments.
- **Consolidated Reports & Audits:** Export department attainment reports from **Reports**, monitor **Continuous Improvement** actions, and review **Audit Logs**.
