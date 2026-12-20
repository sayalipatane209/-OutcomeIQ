# OutcomeIQ — Final-Year Project & Viva Guide

**Institution:** Ashokrao Mane Group of Institutions (AMGOI), Kolhapur  
**Department:** Computer Science and Engineering (BTech CSE, Div A, Group 13, 2026–27)  
**Title:** *AI-Based CO-PO Mapping System Using R Language with Cloud Storage and Automation to Find Attainment Level*

## 1. Why This Project Solves a Real Problem
In Outcome-Based Education (OBE), faculty traditionally compute CO-PO mappings and attainment levels manually in Excel spreadsheets. That process is slow, error-prone (especially with multi-CO question splits, absent student handling, and weighted PO formulas), lacks approval audit trails, and provides no early warning for academically at-risk students. OutcomeIQ automates the entire pipeline end-to-end.

## 2. How the Four Core Technologies Work Together (Viva Summary)
1. **React + TypeScript Frontend (Port 5173):** Provides a responsive SaaS interface with interactive Recharts visualizations, a color-coded CO-PO matrix editor, drag-and-drop OCR review table, and a 12-step Automation Wizard.
2. **FastAPI Python Backend (Port 8000):** Acts as the secure API gateway — handling JWT authentication, Role-Based Access Control (Admin, Faculty, HOD), OpenCV image preprocessing + Tesseract OCR parsing, ReportLab PDF + OpenPyXL Excel generation, and PostgreSQL persistence.
3. **R Plumber Analytics & ML Engine (Port 8001):** Executes all statistical and AI algorithms natively in R:
   - **NLP (`quanteda` + `text2vec`):** Tokenizes question and outcome statements, removes stop-words, computes TF-IDF matrices and cosine similarity to identify COs and suggest CO-PO strengths (`0`–`3`).
   - **Attainment Engine (`dplyr` + `tidyr`):** Calculates student CO scores, threshold achievement percentages, Direct (Internal/External) + Indirect (Survey) attainment, Level `0`–`3`, and weighted PO/PSO attainment.
   - **Machine Learning (`rpart` + `randomForest`):** Trains Decision Tree, Random Forest, and Majority Baseline models on 1,200 labeled synthetic student records split strictly by `student_id` to prevent data leakage.
4. **PostgreSQL + Storage (`Local Mode` / `Supabase`):** Persists 38 normalized tables with Row-Level Security policies and stores uploaded images, datasets, and generated reports privately (automatically using persistent local storage when Supabase credentials are not configured).

## 3. Common Viva Questions & Answers
- **Q: Why use R alongside Python instead of Python alone?**  
  R is specifically designed for statistical computing, tidy tabular pipelines (`dplyr`/`tidyr`), text analytics (`quanteda`/`text2vec`), and reproducible classification modeling (`rpart`/`randomForest`), matching the official AMGOI project synopsis while Plumber exposes R cleanly over HTTP.
- **Q: How do you prevent fake or leaking ML results?**  
  Only pre-outcome assessment features are used (never final attainment values), training/test sets are split by `student_id` so the same student never appears in both splits, and metrics (Accuracy, Precision, Recall, F1, Confusion Matrix) are computed directly on the held-out test set.
- **Q: What happens if a question maps to multiple COs or a student is absent?**  
  Multi-CO questions split marks using allocation weights summing to `1.0`. Absent students follow the assessment's `absent_policy` (`exclude` removes them from the eligible denominator; `zero` counts 0), while blank values (`NA`) are never confused with zero.
- **Q: Are demo thresholds mandatory NBA rules?**  
  No. Thresholds (such as 60% score threshold, 70%/60%/50% Level cutoffs, and 80/20 direct/indirect weights) are editable institutional policy settings stored in `attainment_policies`.
