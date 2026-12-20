# OutcomeIQ R Attainment Calculation Engine
# Authoritative R engine for CO, PO, and PSO attainment following configurable institutional policies.

suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
})

`%||%` <- function(a, b) if (!is.null(a) && length(a) > 0 && !is.na(a[1])) a else b

derive_attainment_level <- function(pct, policy) {
  if (is.null(pct) || is.na(pct)) return(NA_integer_)
  l3 <- as.numeric(policy$level3_pct %||% 70)
  l2 <- as.numeric(policy$level2_pct %||% 60)
  l1 <- as.numeric(policy$level1_pct %||% 50)

  if (pct >= l3) 3L
  else if (pct >= l2) 2L
  else if (pct >= l1) 1L
  else 0L
}

is_external_assessment <- function(assessment_type) {
  tolower(trimws(as.character(assessment_type))) %in% c("end-semester examination", "end semester examination", "external")
}

calculate_co_attainment_r <- function(payload) {
  # Expected payload fields:
  # - course_outcomes: data.frame(id, co_code, attainment_target)
  # - assessments: data.frame(id, title, assessment_type, max_marks, weight_percentage, absent_policy)
  # - question_mappings: data.frame(question_id, assessment_id, course_outcome_id, max_marks, allocation_weight)
  # - student_marks: data.frame(student_id, assessment_id, question_id, marks_obtained, is_absent)
  # - surveys: optional data.frame(course_outcome_id, normalized_pct)
  # - policy: list(...)

  cos <- payload$course_outcomes
  assessments <- payload$assessments
  q_maps <- payload$question_mappings
  marks <- payload$student_marks
  surveys <- payload$surveys
  policy <- payload$policy %||% list()

  score_threshold <- as.numeric(policy$co_score_threshold_pct %||% 60)
  internal_w <- as.numeric(policy$internal_weight_pct %||% 30) / 100.0
  external_w <- as.numeric(policy$external_weight_pct %||% 70) / 100.0
  direct_w <- as.numeric(policy$direct_weight_pct %||% 80) / 100.0
  indirect_w <- as.numeric(policy$indirect_weight_pct %||% 20) / 100.0
  missing_indirect_policy <- as.character(policy$missing_indirect_policy %||% "direct_only")

  warnings <- character(0)
  if (is.null(cos) || nrow(cos) == 0) {
    stop("No Course Outcomes provided for attainment calculation.")
  }

  # Helper to calculate attainment percentage for a subset of assessments for a given CO
  calc_bucket <- function(co_id, assess_ids) {
    if (length(assess_ids) == 0 || is.null(q_maps) || nrow(q_maps) == 0 || is.null(marks) || nrow(marks) == 0) {
      return(list(pct = NA_real_, eligible = 0L, met = 0L, max_possible = 0))
    }

    co_q <- q_maps[q_maps$course_outcome_id == co_id & q_maps$assessment_id %in% assess_ids, , drop = FALSE]
    if (nrow(co_q) == 0) {
      return(list(pct = NA_real_, eligible = 0L, met = 0L, max_possible = 0))
    }

    # Join marks with question mappings
    m_sub <- marks[marks$assessment_id %in% assess_ids & marks$question_id %in% co_q$question_id, , drop = FALSE]
    if (nrow(m_sub) == 0) {
      return(list(pct = NA_real_, eligible = 0L, met = 0L, max_possible = 0))
    }

    merged <- merge(m_sub, co_q, by = c("assessment_id", "question_id"))
    merged <- merge(merged, assessments[, c("id", "absent_policy"), drop = FALSE], by.x = "assessment_id", by.y = "id", all.x = TRUE)

    # Handle missing values vs zero vs absent students
    merged$is_absent <- ifelse(is.na(merged$is_absent), FALSE, as.logical(merged$is_absent))
    merged$absent_policy <- ifelse(is.na(merged$absent_policy), "exclude", as.character(merged$absent_policy))

    # For absent students: if policy is 'zero', treat marks_obtained as 0; if 'exclude', drop row
    merged$effective_mark <- ifelse(
      merged$is_absent & merged$absent_policy == "zero",
      0,
      ifelse(merged$is_absent & merged$absent_policy == "exclude", NA_real_, as.numeric(merged$marks_obtained))
    )

    # Drop NA marks (unattempted / missing / excluded absent)
    valid <- merged[!is.na(merged$effective_mark) & !is.na(merged$max_marks) & merged$max_marks > 0, , drop = FALSE]
    if (nrow(valid) == 0) {
      return(list(pct = NA_real_, eligible = 0L, met = 0L, max_possible = 0))
    }

    valid$weighted_obtained <- valid$effective_mark * as.numeric(valid$allocation_weight)
    valid$weighted_max <- as.numeric(valid$max_marks) * as.numeric(valid$allocation_weight)

    per_student <- valid %>%
      dplyr::group_by(student_id) %>%
      dplyr::summarise(
        total_obtained = sum(weighted_obtained, na.rm = TRUE),
        total_max = sum(weighted_max, na.rm = TRUE),
        .groups = "drop"
      ) %>%
      dplyr::filter(total_max > 0)

    if (nrow(per_student) == 0) {
      return(list(pct = NA_real_, eligible = 0L, met = 0L, max_possible = 0))
    }

    per_student$score_pct <- round((per_student$total_obtained / per_student$total_max) * 100, 4)
    eligible <- nrow(per_student)
    met <- sum(per_student$score_pct >= score_threshold)
    att_pct <- round((met / eligible) * 100, 2)

    list(
      pct = att_pct,
      eligible = as.integer(eligible),
      met = as.integer(met),
      max_possible = round(mean(per_student$total_max), 2)
    )
  }

  internal_assess_ids <- integer(0)
  external_assess_ids <- integer(0)
  if (!is.null(assessments) && nrow(assessments) > 0) {
    is_ext <- sapply(assessments$assessment_type, is_external_assessment)
    external_assess_ids <- assessments$id[is_ext]
    internal_assess_ids <- assessments$id[!is_ext]
  }

  co_results <- lapply(seq_len(nrow(cos)), function(i) {
    co <- cos[i, ]
    co_id <- co$id
    co_code <- co$co_code
    target_pct <- as.numeric(co$attainment_target %||% score_threshold)

    int_res <- calc_bucket(co_id, internal_assess_ids)
    ext_res <- calc_bucket(co_id, external_assess_ids)
    all_res <- calc_bucket(co_id, c(internal_assess_ids, external_assess_ids))

    # Step 4: Direct attainment using configured internal/external weights
    direct_pct <- NA_real_
    if (!is.na(int_res$pct) && !is.na(ext_res$pct)) {
      w_sum <- internal_w + external_w
      if (w_sum > 0) {
        direct_pct <- round((internal_w * int_res$pct + external_w * ext_res$pct) / w_sum, 2)
      }
    } else if (!is.na(int_res$pct)) {
      direct_pct <- int_res$pct
      warnings <<- c(warnings, paste0(co_code, ": End-semester assessment data unavailable; direct attainment reflects internal assessments only."))
    } else if (!is.na(ext_res$pct)) {
      direct_pct <- ext_res$pct
      warnings <<- c(warnings, paste0(co_code, ": Internal assessment data unavailable; direct attainment reflects external assessment only."))
    }

    # Step 5: Indirect attainment from surveys (already normalized to 0..100%)
    indirect_pct <- NA_real_
    if (!is.null(surveys) && nrow(surveys) > 0) {
      s_sub <- surveys[surveys$course_outcome_id == co_id & !is.na(surveys$normalized_pct), , drop = FALSE]
      if (nrow(s_sub) > 0) {
        indirect_pct <- round(mean(as.numeric(s_sub$normalized_pct)), 2)
      }
    }

    # Step 6: Final CO Attainment
    final_pct <- NA_real_
    data_status <- "insufficient_data"

    if (!is.na(direct_pct) && !is.na(indirect_pct)) {
      d_sum <- direct_w + indirect_w
      if (d_sum > 0) {
        final_pct <- round((direct_w * direct_pct + indirect_w * indirect_pct) / d_sum, 2)
        data_status <- "complete"
      }
    } else if (!is.na(direct_pct) && is.na(indirect_pct)) {
      if (missing_indirect_policy == "direct_only") {
        final_pct <- direct_pct
        data_status <- "direct_only"
        warnings <<- c(warnings, paste0(co_code, ": Indirect survey unavailable; using configured direct-only policy."))
      } else {
        final_pct <- NA_real_
        data_status <- "insufficient_data"
        warnings <<- c(warnings, paste0(co_code, ": Indirect survey missing; marked incomplete per policy."))
      }
    } else {
      warnings <<- c(warnings, paste0(co_code, ": Insufficient assessment marks to calculate direct attainment (N/A)."))
    }

    level <- derive_attainment_level(final_pct, policy)
    target_met <- if (!is.na(final_pct)) (final_pct >= target_pct) else NA

    list(
      course_outcome_id = co_id,
      co_code = co_code,
      eligible_students = all_res$eligible,
      students_meeting_target = all_res$met,
      internal_pct = if (is.na(int_res$pct)) NULL else int_res$pct,
      external_pct = if (is.na(ext_res$pct)) NULL else ext_res$pct,
      direct_pct = if (is.na(direct_pct)) NULL else direct_pct,
      indirect_pct = if (is.na(indirect_pct)) NULL else indirect_pct,
      final_pct = if (is.na(final_pct)) NULL else final_pct,
      attainment_level = if (is.na(level)) NULL else level,
      display_value = if (is.na(final_pct)) "N/A" else paste0(final_pct, "%"),
      target_pct = target_pct,
      target_met = if (is.na(target_met)) NULL else target_met,
      data_status = data_status,
      calculation_breakdown = list(
        score_threshold_pct = score_threshold,
        internal_eligible = int_res$eligible,
        internal_met = int_res$met,
        external_eligible = ext_res$eligible,
        external_met = ext_res$met,
        internal_weight_pct = internal_w * 100,
        external_weight_pct = external_w * 100,
        direct_weight_pct = direct_w * 100,
        indirect_weight_pct = indirect_w * 100,
        missing_indirect_policy = missing_indirect_policy
      )
    )
  })

  list(
    formula_version = "R-OBE-1.0",
    co_attainments = co_results,
    warnings = as.list(unique(warnings))
  )
}

calculate_po_attainment_r <- function(payload) {
  # Expected payload:
  # - co_attainments: data.frame(course_id, course_outcome_id, co_code, final_pct, course_credits)
  # - co_po_mappings: data.frame(course_id, course_outcome_id, target_id, target_code, strength)
  # - targets: data.frame(id, code, title, target_pct)
  # - policy: list(dept_aggregation_mode = 'equal'|'credit_weighted', level3_pct, level2_pct, level1_pct)

  co_att <- payload$co_attainments
  mappings <- payload$mappings
  targets <- payload$targets
  policy <- payload$policy %||% list()
  agg_mode <- as.character(policy$dept_aggregation_mode %||% "credit_weighted")

  if (is.null(targets) || nrow(targets) == 0) {
    stop("Target outcomes (PO/PSO) are required.")
  }

  # Pre-join co_att with mappings and keep only positive strength (> 0) and non-NA final_pct
  valid_rows <- data.frame()
  if (!is.null(co_att) && nrow(co_att) > 0 && !is.null(mappings) && nrow(mappings) > 0) {
    co_att$final_pct <- suppressWarnings(as.numeric(co_att$final_pct))
    co_att$course_credits <- suppressWarnings(as.numeric(co_att$course_credits %||% 4))
    co_att$course_credits[is.na(co_att$course_credits) | co_att$course_credits <= 0] <- 4

    merged <- merge(
      mappings,
      co_att,
      by = intersect(names(mappings), c("course_id", "course_outcome_id")),
      all = FALSE
    )
    merged$strength <- suppressWarnings(as.numeric(merged$strength))
    valid_rows <- merged[!is.na(merged$strength) & merged$strength > 0 & !is.na(merged$final_pct), , drop = FALSE]
  }

  results <- lapply(seq_len(nrow(targets)), function(i) {
    t_row <- targets[i, ]
    t_id <- t_row$id
    t_code <- t_row$code
    target_pct <- as.numeric(t_row$target_pct %||% 60)

    sub <- if (nrow(valid_rows) > 0) valid_rows[valid_rows$target_id == t_id, , drop = FALSE] else data.frame()

    if (nrow(sub) == 0 || sum(sub$strength) <= 0) {
      return(list(
        target_id = t_id,
        target_code = t_code,
        title = t_row$title,
        attainment_pct = NULL,
        attainment_level = NULL,
        display_value = "N/A",
        target_pct = target_pct,
        attainment_gap = NULL,
        data_status = "insufficient_data",
        calculation_breakdown = list(
          mapped_co_count = 0L,
          aggregation_mode = agg_mode,
          reason = "No valid approved CO mappings with positive strength and calculated CO attainment."
        )
      ))
    }

    # First compute per-course PO attainment: sum(CO * strength) / sum(strength)
    course_level <- sub %>%
      dplyr::group_by(course_id) %>%
      dplyr::summarise(
        course_po_pct = sum(final_pct * strength) / sum(strength),
        total_strength = sum(strength),
        mapped_cos = dplyr::n(),
        credits = dplyr::first(course_credits),
        .groups = "drop"
      )

    if (nrow(course_level) == 1 || agg_mode == "equal") {
      att_pct <- round(mean(course_level$course_po_pct), 2)
    } else {
      att_pct <- round(sum(course_level$course_po_pct * course_level$credits) / sum(course_level$credits), 2)
    }

    level <- derive_attainment_level(att_pct, policy)
    gap <- round(att_pct - target_pct, 2)

    list(
      target_id = t_id,
      target_code = t_code,
      title = t_row$title,
      attainment_pct = att_pct,
      attainment_level = level,
      display_value = paste0(att_pct, "%"),
      target_pct = target_pct,
      attainment_gap = gap,
      data_status = "complete",
      calculation_breakdown = list(
        aggregation_mode = agg_mode,
        courses_contributing = nrow(course_level),
        mapped_co_count = nrow(sub),
        sum_mapping_strength = sum(sub$strength),
        weighted_sum = round(sum(sub$final_pct * sub$strength), 2),
        course_contributions = lapply(seq_len(nrow(course_level)), function(k) {
          list(
            course_id = course_level$course_id[k],
            course_po_pct = round(course_level$course_po_pct[k], 2),
            credits = course_level$credits[k],
            mapped_cos = course_level$mapped_cos[k]
          )
        })
      )
    )
  })

  # Identify strongest and weakest outcomes among complete targets
  complete_idx <- which(sapply(results, function(x) !is.null(x$attainment_pct)))
  strongest <- NULL
  weakest <- NULL
  if (length(complete_idx) > 0) {
    vals <- sapply(results[complete_idx], function(x) x$attainment_pct)
    strongest <- results[[complete_idx[which.max(vals)]]]$target_code
    weakest <- results[[complete_idx[which.min(vals)]]]$target_code
  }

  list(
    formula_version = "R-OBE-1.0",
    aggregation_mode = agg_mode,
    strongest_outcome = strongest,
    weakest_outcome = weakest,
    outcomes = results
  )
}
