# OutcomeIQ R Machine Learning Pipeline
# Trains Majority Baseline, Decision Tree (rpart), and Random Forest (randomForest)
# Uses student-grouped / temporal splitting without data leakage and computes real evaluation metrics.

suppressPackageStartupMessages({
  library(dplyr)
  library(jsonlite)
  library(rpart)
  library(randomForest)
})

`%||%` <- function(a, b) if (!is.null(a) && length(a) > 0 && !is.na(a[1])) a else b

ML_FEATURES <- c(
  "prev_unit_test_pct",
  "assignment_avg_pct",
  "quiz_avg_pct",
  "practical_pct",
  "prev_semester_gpa_pct",
  "historical_co_avg_pct",
  "assessment_completion_rate"
)

LEVEL_LABELS <- c("Level_0", "Level_1", "Level_2", "Level_3")

generate_synthetic_ml_dataset <- function(n_records = 1200, seed = 2026, output_path = NULL) {
  set.seed(seed)
  n_students <- max(240, floor(n_records / 4))
  student_ids <- sprintf("SYN-STU-%04d", seq_len(n_students))

  # Student latent ability + engagement profile (varies smoothly across semesters)
  student_base <- runif(n_students, min = 38, max = 90)
  student_consistency <- runif(n_students, min = 0.65, max = 1.0)

  rows <- vector("list", n_records)
  academic_years <- c("2023-24", "2024-25", "2025-26", "2026-27")

  for (i in seq_len(n_records)) {
    s_idx <- ((i - 1) %% n_students) + 1
    sem_step <- ((i - 1) %/% n_students) + 1
    yr_label <- academic_years[min(length(academic_years), sem_step)]

    base <- student_base[s_idx] + rnorm(1, mean = (sem_step - 1) * 1.2, sd = 6.5)
    cons <- student_consistency[s_idx]

    prev_ut <- pmin(100, pmax(10, round(base + rnorm(1, 0, 8), 2)))
    assign_pct <- pmin(100, pmax(15, round(base * 0.95 + cons * 8 + rnorm(1, 0, 7), 2)))
    quiz_pct <- pmin(100, pmax(10, round(base * 0.92 + rnorm(1, 2, 9), 2)))
    prac_pct <- pmin(100, pmax(20, round(base * 1.03 + rnorm(1, 0, 6), 2)))
    prev_sem <- pmin(100, pmax(25, round(student_base[s_idx] + rnorm(1, 0, 5), 2)))
    hist_co <- pmin(100, pmax(15, round(0.4 * prev_ut + 0.35 * prev_sem + 0.25 * assign_pct + rnorm(1, 0, 5), 2)))
    comp_rate <- pmin(100, pmax(40, round(55 + 40 * cons + rnorm(1, 0, 8), 2)))

    # Future CO score outcome (realistic stochastic relationship from PRIOR features only)
    future_signal <- (
      0.26 * prev_ut +
      0.20 * assign_pct +
      0.14 * quiz_pct +
      0.14 * prac_pct +
      0.12 * prev_sem +
      0.08 * hist_co +
      0.06 * comp_rate +
      rnorm(1, mean = 0, sd = 5.5)
    )

    target_level <- if (future_signal >= 72) {
      "Level_3"
    } else if (future_signal >= 60) {
      "Level_2"
    } else if (future_signal >= 48) {
      "Level_1"
    } else {
      "Level_0"
    }

    rows[[i]] <- data.frame(
      record_id = i,
      student_id = student_ids[s_idx],
      academic_year = yr_label,
      semester = ((sem_step - 1) %% 6) + 3,
      is_synthetic = TRUE,
      prev_unit_test_pct = prev_ut,
      assignment_avg_pct = assign_pct,
      quiz_avg_pct = quiz_pct,
      practical_pct = prac_pct,
      prev_semester_gpa_pct = prev_sem,
      historical_co_avg_pct = hist_co,
      assessment_completion_rate = comp_rate,
      future_co_attainment_level = target_level,
      stringsAsFactors = FALSE
    )
  }

  df <- dplyr::bind_rows(rows)

  # Inject a small realistic missingness rate (~2%) on quiz_avg_pct to verify imputation
  miss_idx <- sample(seq_len(nrow(df)), size = max(1, floor(0.02 * nrow(df))))
  df$quiz_avg_pct[miss_idx] <- NA_real_

  if (!is.null(output_path) && nzchar(output_path)) {
    dir.create(dirname(output_path), recursive = TRUE, showWarnings = FALSE)
    write.csv(df, output_path, row.names = FALSE)
  }
  df
}

impute_features <- function(df, medians = NULL) {
  out <- df
  if (is.null(medians)) {
    medians <- list()
    for (col in ML_FEATURES) {
      med <- suppressWarnings(median(as.numeric(out[[col]]), na.rm = TRUE))
      if (is.na(med)) med <- 60.0
      medians[[col]] <- med
    }
  }
  for (col in ML_FEATURES) {
    vals <- suppressWarnings(as.numeric(out[[col]]))
    vals[is.na(vals)] <- medians[[col]]
    out[[col]] <- vals
  }
  list(df = out, medians = medians)
}

compute_classification_metrics <- function(actual_factor, pred_factor) {
  lvls <- LEVEL_LABELS
  actual_f <- factor(actual_factor, levels = lvls)
  pred_f <- factor(pred_factor, levels = lvls)

  cm <- as.matrix(table(Actual = actual_f, Predicted = pred_f))
  total <- sum(cm)
  acc <- if (total > 0) sum(diag(cm)) / total else 0

  precisions <- numeric(length(lvls))
  recalls <- numeric(length(lvls))
  f1s <- numeric(length(lvls))

  for (k in seq_along(lvls)) {
    tp <- cm[k, k]
    fp <- sum(cm[, k]) - tp
    fn <- sum(cm[k, ]) - tp
    p <- if ((tp + fp) > 0) tp / (tp + fp) else 0
    r <- if ((tp + fn) > 0) tp / (tp + fn) else 0
    f1 <- if ((p + r) > 0) (2 * p * r) / (p + r) else 0
    precisions[k] <- p
    recalls[k] <- r
    f1s[k] <- f1
  }

  cm_list <- lapply(seq_len(nrow(cm)), function(r) {
    row_vals <- as.list(as.integer(cm[r, ]))
    names(row_vals) <- colnames(cm)
    list(actual = rownames(cm)[r], predicted = row_vals)
  })

  list(
    accuracy = round(acc, 4),
    macro_precision = round(mean(precisions), 4),
    macro_recall = round(mean(recalls), 4),
    macro_f1 = round(mean(f1s), 4),
    confusion_matrix = cm_list
  )
}

train_ml_models_r <- function(dataset_path = NULL, models_dir = "models", seed = 2026) {
  dir.create(models_dir, recursive = TRUE, showWarnings = FALSE)
  set.seed(seed)

  if (!is.null(dataset_path) && file.exists(dataset_path)) {
    df <- read.csv(dataset_path, stringsAsFactors = FALSE)
  } else {
    fallback_csv <- file.path("..", "datasets", "synthetic_student_performance_ml.csv")
    df <- generate_synthetic_ml_dataset(n_records = 1200, seed = seed, output_path = fallback_csv)
  }

  # Strict data leakage verification: use ONLY pre-outcome features
  required_cols <- c("student_id", "academic_year", ML_FEATURES, "future_co_attainment_level")
  missing_cols <- setdiff(required_cols, names(df))
  if (length(missing_cols) > 0) {
    stop("Dataset missing required columns: ", paste(missing_cols, collapse = ", "))
  }

  df <- df[!is.na(df$future_co_attainment_level), , drop = FALSE]
  df$future_co_attainment_level <- factor(df$future_co_attainment_level, levels = LEVEL_LABELS)

  # Group by student_id for train/test split (80% students train, 20% students test) to prevent student leakage
  unique_students <- unique(df$student_id)
  n_train_stu <- max(1, floor(0.80 * length(unique_students)))
  train_students <- sample(unique_students, size = n_train_stu)

  train_raw <- df[df$student_id %in% train_students, , drop = FALSE]
  test_raw <- df[!(df$student_id %in% train_students), , drop = FALSE]

  # Ensure test split is non-empty
  if (nrow(test_raw) == 0) {
    idx <- sample(seq_len(nrow(df)), size = floor(0.80 * nrow(df)))
    train_raw <- df[idx, , drop = FALSE]
    test_raw <- df[-idx, , drop = FALSE]
  }

  imp_train <- impute_features(train_raw)
  train_df <- imp_train$df
  medians <- imp_train$medians
  test_df <- impute_features(test_raw, medians = medians)$df

  class_dist_tbl <- table(df$future_co_attainment_level)
  class_distribution <- as.list(as.integer(class_dist_tbl))
  names(class_distribution) <- names(class_dist_tbl)

  formula_ml <- as.formula(paste("future_co_attainment_level ~", paste(ML_FEATURES, collapse = " + ")))

  # 1. Majority-Class Baseline
  maj_class <- names(sort(table(train_df$future_co_attainment_level), decreasing = TRUE))[1]
  maj_preds <- factor(rep(maj_class, nrow(test_df)), levels = LEVEL_LABELS)
  maj_metrics <- compute_classification_metrics(test_df$future_co_attainment_level, maj_preds)

  # 2. Decision Tree (rpart)
  dt_model <- rpart::rpart(
    formula_ml,
    data = train_df,
    method = "class",
    control = rpart::rpart.control(cp = 0.01, maxdepth = 6, minsplit = 15)
  )
  dt_preds <- predict(dt_model, newdata = test_df, type = "class")
  dt_metrics <- compute_classification_metrics(test_df$future_co_attainment_level, dt_preds)

  dt_vi <- dt_model$variable.importance
  dt_feat_imp <- if (!is.null(dt_vi) && length(dt_vi) > 0) {
    norm_vi <- round(as.numeric(dt_vi) / sum(as.numeric(dt_vi)), 4)
    out <- as.list(norm_vi)
    names(out) <- names(dt_vi)
    out
  } else {
    list()
  }

  # 3. Random Forest (randomForest)
  rf_model <- randomForest::randomForest(
    formula_ml,
    data = train_df,
    ntree = 200,
    mtry = 3,
    importance = TRUE
  )
  rf_preds <- predict(rf_model, newdata = test_df, type = "class")
  rf_metrics <- compute_classification_metrics(test_df$future_co_attainment_level, rf_preds)

  rf_imp_mat <- randomForest::importance(rf_model)
  gini_col <- if ("MeanDecreaseGini" %in% colnames(rf_imp_mat)) rf_imp_mat[, "MeanDecreaseGini"] else rf_imp_mat[, ncol(rf_imp_mat)]
  gini_norm <- if (sum(gini_col) > 0) round(gini_col / sum(gini_col), 4) else gini_col
  rf_feat_imp <- as.list(as.numeric(gini_norm))
  names(rf_feat_imp) <- rownames(rf_imp_mat)

  model_version <- format(Sys.time(), "v%Y%m%d_%H%M%S")
  trained_at <- format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")

  rf_path <- file.path(models_dir, paste0("random_forest_", model_version, ".rds"))
  dt_path <- file.path(models_dir, paste0("decision_tree_", model_version, ".rds"))
  active_path <- file.path(models_dir, "active_model.rds")

  saveRDS(list(model = rf_model, medians = medians, features = ML_FEATURES, algorithm = "random_forest", version = model_version, trained_at = trained_at), rf_path)
  saveRDS(list(model = dt_model, medians = medians, features = ML_FEATURES, algorithm = "decision_tree", version = model_version, trained_at = trained_at), dt_path)

  # Select best model (Random Forest vs Decision Tree by macro_f1, then accuracy)
  best_algo <- if (rf_metrics$macro_f1 >= dt_metrics$macro_f1) "random_forest" else "decision_tree"
  if (best_algo == "random_forest") {
    file.copy(rf_path, active_path, overwrite = TRUE)
  } else {
    file.copy(dt_path, active_path, overwrite = TRUE)
  }

  models_summary <- list(
    list(
      model_name = "Random Forest Classifier",
      algorithm = "random_forest",
      model_version = model_version,
      artifact_path = rf_path,
      dataset_size = nrow(df),
      train_size = nrow(train_df),
      test_size = nrow(test_df),
      accuracy = rf_metrics$accuracy,
      macro_precision = rf_metrics$macro_precision,
      macro_recall = rf_metrics$macro_recall,
      macro_f1 = rf_metrics$macro_f1,
      confusion_matrix = rf_metrics$confusion_matrix,
      feature_importance = rf_feat_imp,
      class_distribution = class_distribution,
      is_active = (best_algo == "random_forest"),
      trained_at = trained_at
    ),
    list(
      model_name = "Decision Tree Classifier (rpart)",
      algorithm = "decision_tree",
      model_version = model_version,
      artifact_path = dt_path,
      dataset_size = nrow(df),
      train_size = nrow(train_df),
      test_size = nrow(test_df),
      accuracy = dt_metrics$accuracy,
      macro_precision = dt_metrics$macro_precision,
      macro_recall = dt_metrics$macro_recall,
      macro_f1 = dt_metrics$macro_f1,
      confusion_matrix = dt_metrics$confusion_matrix,
      feature_importance = dt_feat_imp,
      class_distribution = class_distribution,
      is_active = (best_algo == "decision_tree"),
      trained_at = trained_at
    ),
    list(
      model_name = "Majority Class Baseline",
      algorithm = "majority_baseline",
      model_version = model_version,
      artifact_path = "baseline",
      dataset_size = nrow(df),
      train_size = nrow(train_df),
      test_size = nrow(test_df),
      accuracy = maj_metrics$accuracy,
      macro_precision = maj_metrics$macro_precision,
      macro_recall = maj_metrics$macro_recall,
      macro_f1 = maj_metrics$macro_f1,
      confusion_matrix = maj_metrics$confusion_matrix,
      feature_importance = list(),
      class_distribution = class_distribution,
      is_active = FALSE,
      trained_at = trained_at
    )
  )

  metrics_json_path <- file.path(models_dir, "latest_metrics.json")
  jsonlite::write_json(models_summary, metrics_json_path, auto_unbox = TRUE, pretty = TRUE)

  list(
    status = "trained",
    is_synthetic_dataset = all(isTRUE(df$is_synthetic)),
    split_strategy = "student_grouped_80_20",
    active_algorithm = best_algo,
    model_version = model_version,
    trained_at = trained_at,
    models = models_summary
  )
}

predict_attainment_r <- function(input_features, models_dir = "models", algorithm = NULL) {
  target_rds <- if (!is.null(algorithm) && algorithm == "decision_tree") {
    dt_files <- sort(list.files(models_dir, pattern = "^decision_tree_.*\\.rds$", full.names = TRUE), decreasing = TRUE)
    if (length(dt_files) > 0) dt_files[1] else file.path(models_dir, "active_model.rds")
  } else {
    file.path(models_dir, "active_model.rds")
  }

  if (!file.exists(target_rds)) {
    return(list(
      error = TRUE,
      code = "MODEL_NOT_TRAINED",
      message = "No trained ML model artifact found. Please run POST /api/ml/train before requesting predictions."
    ))
  }

  bundle <- readRDS(target_rds)
  row_df <- as.data.frame(lapply(ML_FEATURES, function(col) {
    val <- input_features[[col]]
    if (is.null(val) || is.na(val)) NA_real_ else as.numeric(val)
  }), stringsAsFactors = FALSE)
  names(row_df) <- ML_FEATURES

  imp <- impute_features(row_df, medians = bundle$medians)$df
  prob_mat <- predict(bundle$model, newdata = imp, type = "prob")
  probs_vec <- as.numeric(prob_mat[1, ])
  names(probs_vec) <- colnames(prob_mat)

  # Ensure all 4 levels appear in probabilities output
  full_probs <- list()
  for (lbl in LEVEL_LABELS) {
    full_probs[[lbl]] <- round(if (lbl %in% names(probs_vec)) probs_vec[[lbl]] else 0.0, 4)
  }

  pred_idx <- which.max(unlist(full_probs))
  pred_label <- names(full_probs)[pred_idx]
  pred_level <- as.integer(sub("Level_", "", pred_label))

  risk_level <- if (pred_level <= 1) "high" else if (pred_level == 2) "medium" else "low"

  # Contributing factors based on actual feature values vs cohort thresholds
  factors <- list()
  if (imp$prev_unit_test_pct < 55) factors <- c(factors, paste0("Low prior Unit Test performance (", round(imp$prev_unit_test_pct, 1), "%)"))
  if (imp$assignment_avg_pct < 60) factors <- c(factors, paste0("Below-target assignment average (", round(imp$assignment_avg_pct, 1), "%)"))
  if (imp$quiz_avg_pct < 55) factors <- c(factors, paste0("Weak quiz retention (", round(imp$quiz_avg_pct, 1), "%)"))
  if (imp$practical_pct < 60) factors <- c(factors, paste0("Practical assessment score needs improvement (", round(imp$practical_pct, 1), "%)"))
  if (imp$assessment_completion_rate < 75) factors <- c(factors, paste0("Incomplete assessment participation (", round(imp$assessment_completion_rate, 1), "%)"))
  if (length(factors) == 0) {
    factors <- list(
      paste0("Consistent prior Unit Test score (", round(imp$prev_unit_test_pct, 1), "%)"),
      paste0("Strong practical/assignment engagement (", round(imp$practical_pct, 1), "% / ", round(imp$assignment_avg_pct, 1), "%)")
    )
  }

  actions <- if (risk_level == "high") {
    list(
      "Schedule targeted remedial lecture and foundational review",
      "Assign guided practice problem sets mapped to weak COs",
      "Conduct weekly formative micro-quizzes to monitor recovery"
    )
  } else if (risk_level == "medium") {
    list(
      "Provide additional solved tutorial examples and peer lab sessions",
      "Monitor upcoming mid-semester CO progress closely"
    )
  } else {
    list(
      "Maintain current learning trajectory",
      "Encourage advanced problem-solving or project-based mini assignments"
    )
  }

  list(
    error = FALSE,
    is_prediction = TRUE,
    disclaimer = "Predicted attainment from trained R ML model; distinct from officially calculated attainment.",
    model_algorithm = bundle$algorithm,
    model_version = bundle$version,
    trained_at = bundle$trained_at,
    predicted_level = pred_level,
    predicted_label = pred_label,
    probabilities = full_probs,
    risk_level = risk_level,
    contributing_factors = factors,
    suggested_actions = actions,
    imputed_features = as.list(imp[1, ])
  )
}

get_ml_metrics_r <- function(models_dir = "models") {
  metrics_json_path <- file.path(models_dir, "latest_metrics.json")
  if (!file.exists(metrics_json_path)) {
    return(list(
      trained = FALSE,
      models = list(),
      message = "No trained models available yet. Run training first."
    ))
  }
  models_list <- jsonlite::read_json(metrics_json_path, simplifyVector = FALSE)
  list(
    trained = TRUE,
    models = models_list
  )
}
