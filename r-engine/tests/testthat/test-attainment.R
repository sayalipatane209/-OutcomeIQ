test_that("CO attainment matches exact 60 students / 45 passing = 75% Level 3 requirement", {
  cos <- data.frame(id = 1, co_code = "CO1", attainment_target = 60, stringsAsFactors = FALSE)
  assessments <- data.frame(
    id = 1, title = "Unit Test 1", assessment_type = "Unit Test",
    max_marks = 20, weight_percentage = 100, absent_policy = "exclude", stringsAsFactors = FALSE
  )
  q_maps <- data.frame(
    question_id = 1, assessment_id = 1, course_outcome_id = 1,
    max_marks = 20, allocation_weight = 1.0, stringsAsFactors = FALSE
  )
  # 45 students score >= 12/20 (60%), 15 students score < 12/20
  marks_vals <- c(rep(15, 45), rep(8, 15))
  student_marks <- data.frame(
    student_id = seq_len(60), assessment_id = 1, question_id = 1,
    marks_obtained = marks_vals, is_absent = FALSE, stringsAsFactors = FALSE
  )
  policy <- list(
    co_score_threshold_pct = 60,
    level3_pct = 70, level2_pct = 60, level1_pct = 50,
    internal_weight_pct = 30, external_weight_pct = 70,
    direct_weight_pct = 80, indirect_weight_pct = 20,
    missing_indirect_policy = "direct_only"
  )

  res <- calculate_co_attainment_r(list(
    course_outcomes = cos,
    assessments = assessments,
    question_mappings = q_maps,
    student_marks = student_marks,
    surveys = NULL,
    policy = policy
  ))

  co1 <- res$co_attainments[[1]]
  expect_equal(co1$eligible_students, 60L)
  expect_equal(co1$students_meeting_target, 45L)
  expect_equal(co1$final_pct, 75)
  expect_equal(co1$attainment_level, 3L)
  expect_equal(co1$data_status, "direct_only")
})

test_that("PO attainment matches exact CO1=80%(3) and CO2=70%(2) -> 76% requirement", {
  co_att <- data.frame(
    course_id = c(1, 1),
    course_outcome_id = c(1, 2),
    co_code = c("CO1", "CO2"),
    final_pct = c(80, 70),
    course_credits = c(4, 4),
    stringsAsFactors = FALSE
  )
  mappings <- data.frame(
    course_id = c(1, 1, 1),
    course_outcome_id = c(1, 2, 1),
    target_id = c(1, 1, 2),
    target_code = c("PO1", "PO1", "PO2"),
    strength = c(3, 2, 0),
    stringsAsFactors = FALSE
  )
  targets <- data.frame(
    id = c(1, 2),
    code = c("PO1", "PO2"),
    title = c("Engineering Knowledge", "Problem Analysis"),
    target_pct = c(60, 60),
    stringsAsFactors = FALSE
  )

  res <- calculate_po_attainment_r(list(
    co_attainments = co_att,
    mappings = mappings,
    targets = targets,
    policy = list(level3_pct = 70, level2_pct = 60, level1_pct = 50, dept_aggregation_mode = "equal")
  ))

  po1 <- res$outcomes[[1]]
  po2 <- res$outcomes[[2]]
  expect_equal(po1$attainment_pct, 76)
  expect_equal(po1$attainment_level, 3L)
  # Zero strength mapping must return N/A
  expect_null(po2$attainment_pct)
  expect_equal(po2$display_value, "N/A")
})

test_that("Missing marks, absent policies, multi-CO allocation, and insufficient data handle edge cases cleanly", {
  cos <- data.frame(id = c(1, 2), co_code = c("CO1", "CO2"), attainment_target = c(60, 60), stringsAsFactors = FALSE)
  assessments <- data.frame(
    id = c(1, 2), title = c("Internal", "External"),
    assessment_type = c("Unit Test", "End-Semester Examination"),
    max_marks = c(20, 100), weight_percentage = c(30, 70),
    absent_policy = c("exclude", "zero"), stringsAsFactors = FALSE
  )
  q_maps <- data.frame(
    question_id = c(1, 1), assessment_id = c(1, 1),
    course_outcome_id = c(1, 2), max_marks = c(20, 20),
    allocation_weight = c(0.5, 0.5), stringsAsFactors = FALSE
  )
  # Student 1: present 14/20; Student 2: absent (exclude in UT); Student 3: missing NA; Student 4: explicit 0
  student_marks <- data.frame(
    student_id = c(1, 2, 3, 4), assessment_id = 1, question_id = 1,
    marks_obtained = c(14, NA, NA, 0), is_absent = c(FALSE, TRUE, FALSE, FALSE), stringsAsFactors = FALSE
  )

  res <- calculate_co_attainment_r(list(
    course_outcomes = cos,
    assessments = assessments,
    question_mappings = q_maps,
    student_marks = student_marks,
    surveys = NULL,
    policy = list(co_score_threshold_pct = 60, missing_indirect_policy = "incomplete")
  ))

  # Student 1 passes (70% >= 60%), Student 4 fails (0% < 60%), Students 2 & 3 excluded -> 1/2 = 50%
  expect_equal(res$co_attainments[[1]]$eligible_students, 2L)
  expect_equal(res$co_attainments[[1]]$students_meeting_target, 1L)
  expect_equal(res$co_attainments[[1]]$direct_pct, 50)
  # Incomplete indirect survey policy marks final as NULL / N/A
  expect_null(res$co_attainments[[1]]$final_pct)
  expect_equal(res$co_attainments[[1]]$display_value, "N/A")
})
