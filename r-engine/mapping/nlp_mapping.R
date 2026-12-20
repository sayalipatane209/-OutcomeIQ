# OutcomeIQ R NLP & CO-PO/PSO Mapping Engine
# Uses quanteda and text2vec for tokenization, stop-word removal, TF-IDF, and cosine similarity.

suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(quanteda)
  library(text2vec)
})

BLOOMS_VERBS <- list(
  Remember = c("define", "list", "recall", "state", "name", "identify", "label", "memorize", "recognize", "repeat", "outline", "match"),
  Understand = c("explain", "describe", "summarize", "discuss", "interpret", "classify", "illustrate", "paraphrase", "compare", "contrast", "infer", "understand"),
  Apply = c("apply", "solve", "implement", "use", "demonstrate", "compute", "calculate", "execute", "operate", "practice", "utilize", "employ", "perform"),
  Analyze = c("analyze", "analyse", "examine", "differentiate", "distinguish", "investigate", "categorize", "deconstruct", "inspect", "diagnose", "test", "correlate"),
  Evaluate = c("evaluate", "assess", "justify", "critique", "validate", "measure", "judge", "appraise", "defend", "verify", "benchmark", "select"),
  Create = c("design", "develop", "create", "formulate", "construct", "build", "propose", "architect", "invent", "synthesize", "engineer", "devise")
)

BLOOMS_ORDER <- c("Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create")

# Domain keywords aligning Engineering/CSE Course Outcomes with PO1-PO12 & PSO1-PSO3
OUTCOME_DOMAIN_KEYWORDS <- list(
  PO1 = c("mathematics", "science", "engineering", "fundamentals", "algorithm", "theory", "linear", "probability", "statistics", "matrix", "calculus", "concept", "principle", "architecture"),
  PO2 = c("problem", "analysis", "analyze", "formulate", "identify", "investigate", "diagnose", "complexity", "requirements", "dataset", "pattern", "evaluate", "error"),
  PO3 = c("design", "develop", "solution", "system", "component", "architecture", "model", "software", "database", "schema", "algorithm", "build", "construct", "application"),
  PO4 = c("investigate", "research", "experiment", "data", "statistical", "hypothesis", "empirical", "validation", "benchmark", "interpretation", "simulation", "analysis"),
  PO5 = c("tool", "modern", "python", "r", "software", "framework", "library", "cloud", "docker", "tensorflow", "scikit", "sql", "git", "ide", "api", "ocr", "ml"),
  PO6 = c("society", "societal", "health", "safety", "legal", "cultural", "public", "community", "accessibility", "privacy", "security"),
  PO7 = c("environment", "sustainability", "sustainable", "energy", "green", "efficiency", "optimization", "resource"),
  PO8 = c("ethics", "ethical", "integrity", "privacy", "bias", "fairness", "plagiarism", "responsibility", "professional"),
  PO9 = c("team", "individual", "collaborate", "collaboration", "group", "leadership", "multidisciplinary", "project"),
  PO10 = c("communication", "report", "documentation", "present", "presentation", "write", "diagram", "explain", "visualize"),
  PO11 = c("project", "management", "finance", "cost", "budget", "schedule", "agile", "scrum", "planning", "risk"),
  PO12 = c("lifelong", "learning", "emerging", "recent", "trend", "self", "continuous", "adaptive", "research"),
  PSO1 = c("recent", "technology", "cloud", "mobile", "ai", "machine", "learning", "web", "distributed", "iot", "modern", "analytics"),
  PSO2 = c("programming", "python", "java", "c", "r", "sql", "coding", "language", "syntax", "scripting", "data structure"),
  PSO3 = c("software", "development", "design", "testing", "deployment", "application", "engineering", "lifecycle", "maintenance", "system")
)

clean_and_tokenize <- function(texts) {
  if (length(texts) == 0) return(list())
  texts_clean <- tolower(ifelse(is.na(texts), "", as.character(texts)))
  texts_clean <- gsub("[^a-z0-9\\s]", " ", texts_clean)
  toks <- quanteda::tokens(
    texts_clean,
    remove_punct = TRUE,
    remove_numbers = FALSE
  )
  toks <- quanteda::tokens_remove(toks, pattern = quanteda::stopwords("en"))
  as.list(toks)
}

recommend_blooms_level <- function(text) {
  toks <- unlist(clean_and_tokenize(text))
  if (length(toks) == 0) {
    return(list(
      recommended_level = "Understand",
      matched_verbs = list(),
      confidence_score = 0.25,
      verb_matches_by_level = list()
    ))
  }

  matches_by_level <- list()
  scores <- numeric(length(BLOOMS_ORDER))
  names(scores) <- BLOOMS_ORDER

  for (lvl in BLOOMS_ORDER) {
    verbs <- BLOOMS_VERBS[[lvl]]
    hits <- unique(toks[toks %in% verbs])
    # Also check prefix stems for common verb inflections (e.g., "analyzing" -> "analyz", "designed" -> "design")
    if (length(hits) == 0) {
      stem_hits <- unique(unlist(lapply(verbs, function(v) {
        prefix <- substr(v, 1, max(4, nchar(v) - 1))
        toks[startsWith(toks, prefix)]
      })))
      hits <- unique(stem_hits)
    }
    matches_by_level[[lvl]] <- as.list(hits)
    scores[lvl] <- length(hits)
  }

  matched_levels <- names(scores[scores > 0])
  if (length(matched_levels) == 0) {
    return(list(
      recommended_level = "Understand",
      matched_verbs = list(),
      confidence_score = 0.35,
      verb_matches_by_level = matches_by_level
    ))
  }

  # Weight exact match frequency and cognitive hierarchy slightly toward primary action verb
  best_lvl <- matched_levels[which.max(scores[matched_levels])]
  # Tie-break toward higher cognitive level if equal match counts
  max_cnt <- max(scores[matched_levels])
  tied <- matched_levels[scores[matched_levels] == max_cnt]
  best_lvl <- tied[length(tied)]

  total_hits <- sum(scores)
  conf <- min(0.95, 0.55 + 0.12 * max_cnt + 0.05 * min(3, total_hits))

  list(
    recommended_level = best_lvl,
    matched_verbs = matches_by_level[[best_lvl]],
    confidence_score = round(conf, 4),
    verb_matches_by_level = matches_by_level
  )
}

compute_tfidf_similarity_matrix <- function(query_texts, target_texts) {
  n_q <- length(query_texts)
  n_t <- length(target_texts)
  sim_mat <- matrix(0, nrow = n_q, ncol = n_t)

  if (n_q == 0 || n_t == 0) return(sim_mat)

  all_texts <- c(as.character(query_texts), as.character(target_texts))
  all_tokens <- clean_and_tokenize(all_texts)

  # Ensure non-empty token lists
  non_empty <- sapply(all_tokens, length) > 0
  if (!any(non_empty)) return(sim_mat)

  it <- text2vec::itoken(all_tokens, progressbar = FALSE)
  vocab <- text2vec::create_vocabulary(it)

  if (nrow(vocab) == 0) return(sim_mat)

  vectorizer <- text2vec::vocab_vectorizer(vocab)
  dtm <- text2vec::create_dtm(it, vectorizer)

  # Apply TF-IDF weighting when corpus has >= 2 documents with tokens
  if (nrow(dtm) >= 2 && sum(Matrix::rowSums(dtm) > 0) >= 2) {
    tfidf <- text2vec::TfIdf$new()
    dtm_tfidf <- tfidf$fit_transform(dtm)
  } else {
    dtm_tfidf <- dtm
  }

  q_mat <- dtm_tfidf[seq_len(n_q), , drop = FALSE]
  t_mat <- dtm_tfidf[(n_q + 1):(n_q + n_t), , drop = FALSE]

  raw_sim <- as.matrix(text2vec::sim2(x = q_mat, y = t_mat, method = "cosine", norm = "l2"))
  raw_sim[is.na(raw_sim) | is.nan(raw_sim)] <- 0
  raw_sim
}

identify_course_outcome <- function(question_text, syllabus_text = "", outcomes_df, assessment_title = "") {
  if (is.null(outcomes_df) || nrow(outcomes_df) == 0) {
    stop("At least one Course Outcome is required for CO identification.")
  }

  query_combined <- trimws(paste(question_text, assessment_title))
  target_texts <- paste(
    outcomes_df$co_code,
    outcomes_df$description,
    ifelse(!is.null(outcomes_df$blooms_level), outcomes_df$blooms_level, ""),
    ifelse(nzchar(syllabus_text), substr(syllabus_text, 1, 250), "")
  )

  tfidf_sim <- compute_tfidf_similarity_matrix(c(query_combined), outcomes_df$description)[1, ]
  q_tokens <- unique(unlist(clean_and_tokenize(query_combined)))
  blooms_rec <- recommend_blooms_level(question_text)
  q_blooms <- blooms_rec$recommended_level

  results <- lapply(seq_len(nrow(outcomes_df)), function(i) {
    co_row <- outcomes_df[i, ]
    co_tokens <- unique(unlist(clean_and_tokenize(co_row$description)))
    overlap <- intersect(q_tokens, co_tokens)
    jaccard <- if (length(union(q_tokens, co_tokens)) > 0) {
      length(overlap) / length(union(q_tokens, co_tokens))
    } else {
      0
    }

    blooms_bonus <- 0
    if (!is.null(co_row$blooms_level) && !is.na(co_row$blooms_level)) {
      q_idx <- match(q_blooms, BLOOMS_ORDER)
      co_idx <- match(co_row$blooms_level, BLOOMS_ORDER)
      if (!is.na(q_idx) && !is.na(co_idx)) {
        if (q_idx == co_idx) blooms_bonus <- 0.15
        else if (abs(q_idx - co_idx) == 1) blooms_bonus <- 0.06
      }
    }

    combined <- min(0.99, round(0.65 * tfidf_sim[i] + 0.25 * jaccard + blooms_bonus, 4))

    explanation <- if (length(overlap) > 0) {
      paste0(
        "Matched keywords (", paste(head(overlap, 5), collapse = ", "),
        ") with TF-IDF cosine similarity ", round(tfidf_sim[i], 3),
        " and Bloom's alignment (", q_blooms, " vs ", co_row$blooms_level, ")."
      )
    } else {
      paste0(
        "TF-IDF cosine similarity ", round(tfidf_sim[i], 3),
        " and Bloom's cognitive alignment (", q_blooms, " vs ", co_row$blooms_level, ")."
      )
    }

    list(
      course_outcome_id = co_row$id,
      co_code = co_row$co_code,
      description = co_row$description,
      co_blooms_level = co_row$blooms_level,
      similarity_score = round(tfidf_sim[i], 4),
      heuristic_confidence = combined,
      matched_keywords = as.list(overlap),
      explanation = explanation
    )
  })

  # Sort descending by heuristic_confidence
  ord <- order(sapply(results, function(x) x$heuristic_confidence), decreasing = TRUE)
  sorted_results <- results[ord]
  best <- sorted_results[[1]]

  list(
    recommended_co_id = best$course_outcome_id,
    recommended_co_code = best$co_code,
    recommended_blooms_level = q_blooms,
    blooms_matched_verbs = blooms_rec$matched_verbs,
    similarity_score = best$similarity_score,
    heuristic_confidence = best$heuristic_confidence,
    matched_keywords = best$matched_keywords,
    explanation = best$explanation,
    disclaimer = "Heuristic NLP similarity score; faculty verification is required before final mapping.",
    alternatives = sorted_results
  )
}

recommend_copo_mappings <- function(outcomes_df, po_df, pso_df = NULL, thresholds = list(t1 = 0.12, t2 = 0.25, t3 = 0.42)) {
  if (is.null(outcomes_df) || nrow(outcomes_df) == 0) {
    stop("Course outcomes are required for mapping recommendation.")
  }

  t1 <- as.numeric(thresholds$t1 %||% 0.12)
  t2 <- as.numeric(thresholds$t2 %||% 0.25)
  t3 <- as.numeric(thresholds$t3 %||% 0.42)

  co_texts <- paste(outcomes_df$description, outcomes_df$blooms_level)

  score_target_set <- function(targets_df, target_type) {
    if (is.null(targets_df) || nrow(targets_df) == 0) return(list())
    target_texts <- paste(targets_df$title, targets_df$description)
    sim_mat <- compute_tfidf_similarity_matrix(co_texts, target_texts)

    cells <- list()
    idx <- 1
    for (i in seq_len(nrow(outcomes_df))) {
      co_row <- outcomes_df[i, ]
      co_toks <- unique(unlist(clean_and_tokenize(co_row$description)))
      co_bloom_idx <- match(co_row$blooms_level, BLOOMS_ORDER)

      for (j in seq_len(nrow(targets_df))) {
        t_row <- targets_df[j, ]
        t_code <- t_row$code
        t_toks <- unique(unlist(clean_and_tokenize(paste(t_row$title, t_row$description))))
        domain_kw <- OUTCOME_DOMAIN_KEYWORDS[[t_code]] %||% character(0)

        direct_overlap <- intersect(co_toks, t_toks)
        domain_hits <- intersect(co_toks, domain_kw)
        domain_score <- if (length(domain_kw) > 0) min(1, length(domain_hits) / 3) else 0

        # Bloom's relevance bonus for higher-order analytical/design POs (PO2, PO3, PO4, PSO3)
        blooms_bonus <- 0
        if (!is.na(co_bloom_idx)) {
          if (t_code %in% c("PO1", "PO12") && co_bloom_idx >= 1) blooms_bonus <- 0.04
          if (t_code %in% c("PO2", "PO4") && co_bloom_idx >= 4) blooms_bonus <- 0.08
          if (t_code %in% c("PO3", "PSO3") && co_bloom_idx >= 5) blooms_bonus <- 0.09
          if (t_code %in% c("PO5", "PSO1", "PSO2") && co_bloom_idx >= 3) blooms_bonus <- 0.07
        }

        tfidf_val <- sim_mat[i, j]
        combined_score <- min(0.99, round(0.50 * tfidf_val + 0.38 * domain_score + blooms_bonus, 4))

        strength <- if (combined_score >= t3) {
          3L
        } else if (combined_score >= t2) {
          2L
        } else if (combined_score >= t1) {
          1L
        } else {
          0L
        }

        matched_all <- unique(c(direct_overlap, domain_hits))
        explanation <- if (strength == 0L) {
          paste0("Low textual and domain alignment (score ", combined_score, " < threshold ", t1, ").")
        } else {
          paste0(
            "Strength ", strength, " (similarity ", combined_score, "): ",
            if (length(matched_all) > 0) paste0("matched keywords [", paste(head(matched_all, 5), collapse = ", "), "]") else "semantic/Bloom's alignment",
            ", Bloom's ", co_row$blooms_level, " relevance."
          )
        }

        cells[[idx]] <- list(
          target_type = target_type,
          course_outcome_id = co_row$id,
          co_code = co_row$co_code,
          target_id = t_row$id,
          target_code = t_code,
          strength = strength,
          similarity_score = combined_score,
          tfidf_cosine = round(tfidf_val, 4),
          matched_keywords = as.list(matched_all),
          explanation = explanation
        )
        idx <- idx + 1
      }
    }
    cells
  }

  po_cells <- score_target_set(po_df, "PO")
  pso_cells <- score_target_set(pso_df, "PSO")

  list(
    po_mappings = po_cells,
    pso_mappings = pso_cells,
    thresholds = list(t1 = t1, t2 = t2, t3 = t3),
    disclaimer = "AI-suggested similarity correlations; requires faculty review and HOD approval before official attainment."
  )
}

`%||%` <- function(a, b) if (!is.null(a) && length(a) > 0 && !is.na(a[1])) a else b
