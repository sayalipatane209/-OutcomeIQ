# OutcomeIQ R Plumber REST API
# Exposes R NLP, CO-PO mapping, Attainment calculations, and Machine Learning services on port 8001.

suppressPackageStartupMessages({
  library(plumber)
  library(jsonlite)
  library(dplyr)
})

source("mapping/nlp_mapping.R")
source("attainment/attainment_engine.R")
source("machine-learning/ml_pipeline.R")

MODELS_DIR <- file.path(getwd(), "models")

parse_body <- function(req) {
  if (is.null(req$postBody) || !nzchar(req$postBody)) return(list())
  jsonlite::fromJSON(req$postBody, simplifyDataFrame = TRUE, simplifyMatrix = FALSE)
}

#* @apiTitle OutcomeIQ R Analytics & Machine Learning Engine
#* @apiDescription Core R Plumber REST service for CO identification, CO-PO/PSO similarity mapping, OBE attainment calculations, and predictive ML modeling.

#* Health check endpoint
#* @get /health
function() {
  active_exists <- file.exists(file.path(MODELS_DIR, "active_model.rds"))
  list(
    status = "healthy",
    service = "outcomeiq-r-engine",
    r_version = R.version.string,
    packages = list("plumber", "dplyr", "tidyr", "jsonlite", "ggplot2", "caret", "randomForest", "rpart", "quanteda", "text2vec"),
    ml_model_ready = active_exists,
    timestamp = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")
  )
}

#* Recommend Bloom's Taxonomy level from outcome or question text
#* @post /recommend-blooms
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    text <- body$text %||% ""
    if (!nzchar(trimws(text))) {
      res$status <- 400
      return(list(error = "Text field is required."))
    }
    recommend_blooms_level(text)
  }, error = function(e) {
    res$status <- 500
    list(error = e$message)
  })
}

#* Identify relevant Course Outcome for an assessment question
#* @post /identify-co
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    q_text <- body$question_text %||% ""
    if (!nzchar(trimws(q_text))) {
      res$status <- 400
      return(list(error = "question_text is required."))
    }
    outcomes_df <- as.data.frame(body$course_outcomes)
    identify_course_outcome(
      question_text = q_text,
      syllabus_text = body$syllabus_text %||% "",
      outcomes_df = outcomes_df,
      assessment_title = body$assessment_title %||% ""
    )
  }, error = function(e) {
    res$status <- 400
    list(error = e$message)
  })
}

#* Generate AI-assisted CO-PO and CO-PSO mapping recommendations
#* @post /recommend-mapping
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    outcomes_df <- as.data.frame(body$course_outcomes)
    po_df <- if (!is.null(body$program_outcomes) && length(body$program_outcomes) > 0) as.data.frame(body$program_outcomes) else NULL
    pso_df <- if (!is.null(body$program_specific_outcomes) && length(body$program_specific_outcomes) > 0) as.data.frame(body$program_specific_outcomes) else NULL
    thresholds <- body$thresholds %||% list(t1 = 0.12, t2 = 0.25, t3 = 0.42)
    recommend_copo_mappings(outcomes_df, po_df, pso_df, thresholds)
  }, error = function(e) {
    res$status <- 400
    list(error = e$message)
  })
}

#* Calculate Course Outcome (CO) attainment
#* @post /calculate-co-attainment
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    payload <- list(
      course_outcomes = as.data.frame(body$course_outcomes),
      assessments = if (!is.null(body$assessments) && length(body$assessments) > 0) as.data.frame(body$assessments) else data.frame(),
      question_mappings = if (!is.null(body$question_mappings) && length(body$question_mappings) > 0) as.data.frame(body$question_mappings) else data.frame(),
      student_marks = if (!is.null(body$student_marks) && length(body$student_marks) > 0) as.data.frame(body$student_marks) else data.frame(),
      surveys = if (!is.null(body$surveys) && length(body$surveys) > 0) as.data.frame(body$surveys) else NULL,
      policy = body$policy %||% list()
    )
    calculate_co_attainment_r(payload)
  }, error = function(e) {
    res$status <- 400
    list(error = e$message)
  })
}

#* Calculate Program Outcome (PO) and Program Specific Outcome (PSO) attainment
#* @post /calculate-po-attainment
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    payload <- list(
      co_attainments = if (!is.null(body$co_attainments) && length(body$co_attainments) > 0) as.data.frame(body$co_attainments) else data.frame(),
      mappings = if (!is.null(body$mappings) && length(body$mappings) > 0) as.data.frame(body$mappings) else data.frame(),
      targets = as.data.frame(body$targets),
      policy = body$policy %||% list()
    )
    calculate_po_attainment_r(payload)
  }, error = function(e) {
    res$status <- 400
    list(error = e$message)
  })
}

#* Train Decision Tree, Random Forest, and Majority Baseline models
#* @post /ml/train
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    dataset_path <- body$dataset_path %||% NULL
    seed <- as.integer(body$seed %||% 2026)
    train_ml_models_r(dataset_path = dataset_path, models_dir = MODELS_DIR, seed = seed)
  }, error = function(e) {
    res$status <- 400
    list(error = e$message)
  })
}

#* Predict student future CO attainment level using active trained model
#* @post /ml/predict
function(req, res) {
  tryCatch({
    body <- parse_body(req)
    features <- body$features %||% body
    algorithm <- body$algorithm %||% NULL
    out <- predict_attainment_r(features, models_dir = MODELS_DIR, algorithm = algorithm)
    if (isTRUE(out$error)) {
      res$status <- 400
    }
    out
  }, error = function(e) {
    res$status <- 400
    list(error = TRUE, message = e$message)
  })
}

#* Retrieve real evaluation metrics for trained models
#* @get /ml/metrics
function(res) {
  tryCatch({
    get_ml_metrics_r(models_dir = MODELS_DIR)
  }, error = function(e) {
    res$status <- 500
    list(error = e$message)
  })
}
