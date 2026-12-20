# OutcomeIQ Machine Learning Pipeline (R Engine)

Implemented in [ml_pipeline.R](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/r-engine/machine-learning/ml_pipeline.R).

## 1. Synthetic Historical Dataset

Because real student assessment records are confidential, OutcomeIQ includes a reproducible synthetic dataset generator (`seed = 2026`) producing **1,200 student-semester records** stored in `datasets/synthetic_student_performance_ml.csv` with `is_synthetic = TRUE` clearly labeled.

### Pre-Outcome Input Features (Zero Data Leakage)
Only features available *prior* to the predicted future CO outcome are permitted:
1. `prev_unit_test_pct` — Prior unit test percentage
2. `assignment_avg_pct` — Assignment submission average
3. `quiz_avg_pct` — Formative quiz average (~2% realistic missingness imputed via training median)
4. `practical_pct` — Lab/practical assessment percentage
5. `prev_semester_gpa_pct` — Prior semester overall percentage
6. `historical_co_avg_pct` — Historical CO attainment average
7. `assessment_completion_rate` — Assessment participation rate (%)

**Target Variable:** `future_co_attainment_level` (`Level_0`, `Level_1`, `Level_2`, `Level_3`).

## 2. Leakage-Safe Splitting & Models Trained

- **Student-Grouped Split (80% Train / 20% Test):** Unique `student_id` groups are split so no student appears in both training and test sets.
- **Models Evaluated:**
  1. **Majority Class Baseline** — Reference lower bound predicting the modal training class.
  2. **Decision Tree (`rpart`)** — Interpretable classification tree (`cp = 0.01`, `maxdepth = 6`, `minsplit = 15`).
  3. **Random Forest (`randomForest`)** — Ensemble of 200 trees (`mtry = 3`) with Gini feature importance.

## 3. Evaluation & Prediction Distinction

- All reported metrics (Accuracy, Macro Precision, Macro Recall, Macro F1, Confusion Matrix, Feature Importance) are calculated directly on the held-out test split and persisted to `ml_models`.
- Predictions load the active `.rds` model artifact from `r-engine/models/active_model.rds`. If no model is trained, the API returns an explicit `MODEL_NOT_TRAINED` error rather than fabricating predictions.
- Every prediction explicitly carries a disclaimer distinguishing **ML Predicted Attainment** from **Officially Calculated R Attainment**.
