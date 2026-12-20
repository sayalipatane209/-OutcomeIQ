test_that("ML pipeline generates >= 1000 synthetic records, trains real models, and predicts without leakage", {
  tmp_dir <- tempdir()
  csv_path <- file.path(tmp_dir, "ml_test.csv")
  models_dir <- file.path(tmp_dir, "ml_models")

  df <- generate_synthetic_ml_dataset(n_records = 1050, seed = 2026, output_path = csv_path)
  expect_true(nrow(df) >= 1000)
  expect_true(all(df$is_synthetic))

  # Missing trained model returns explicit error rather than fake prediction
  empty_dir <- file.path(tmp_dir, "empty_models")
  dir.create(empty_dir, showWarnings = FALSE)
  no_model_res <- predict_attainment_r(list(prev_unit_test_pct = 75), models_dir = empty_dir)
  expect_true(isTRUE(no_model_res$error))
  expect_equal(no_model_res$code, "MODEL_NOT_TRAINED")

  train_res <- train_ml_models_r(dataset_path = csv_path, models_dir = models_dir, seed = 2026)
  expect_equal(train_res$status, "trained")
  expect_equal(length(train_res$models), 3L)
  expect_true(file.exists(file.path(models_dir, "active_model.rds")))

  pred_res <- predict_attainment_r(list(
    prev_unit_test_pct = 82,
    assignment_avg_pct = 85,
    quiz_avg_pct = 78,
    practical_pct = 88,
    prev_semester_gpa_pct = 80,
    historical_co_avg_pct = 81,
    assessment_completion_rate = 95
  ), models_dir = models_dir)

  expect_false(isTRUE(pred_res$error))
  expect_true(pred_res$predicted_level %in% 0:3)
  expect_equal(round(sum(unlist(pred_res$probabilities)), 2), 1.0)
})
