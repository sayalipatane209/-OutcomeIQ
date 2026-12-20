test_that("NLP CO identification and CO-PO mapping produce valid scores and Bloom's recommendations", {
  blooms <- recommend_blooms_level("Design and develop a supervised machine learning pipeline")
  expect_equal(blooms$recommended_level, "Create")

  cos <- data.frame(
    id = c(1, 2, 3),
    co_code = c("CO1", "CO2", "CO3"),
    description = c(
      "Understand fundamental machine learning concepts and supervised learning paradigms.",
      "Apply regression and classification algorithms to solve real-world prediction problems.",
      "Evaluate model performance metrics including accuracy, precision, recall, and F1-score."
    ),
    blooms_level = c("Understand", "Apply", "Evaluate"),
    stringsAsFactors = FALSE
  )

  co_id_res <- identify_course_outcome(
    question_text = "Explain supervised learning concepts and their classification paradigms.",
    outcomes_df = cos
  )
  expect_equal(co_id_res$recommended_co_code, "CO1")
  expect_true(co_id_res$heuristic_confidence > 0)

  pos <- data.frame(
    id = c(1, 2),
    code = c("PO1", "PO3"),
    title = c("Engineering Knowledge", "Design and Development of Solutions"),
    description = c(
      "Apply knowledge of mathematics, science, and engineering fundamentals.",
      "Design solutions for complex engineering problems and develop software systems."
    ),
    stringsAsFactors = FALSE
  )
  map_res <- recommend_copo_mappings(cos, pos)
  expect_equal(length(map_res$po_mappings), 6L)
  expect_true(all(sapply(map_res$po_mappings, function(x) x$strength %in% 0:3)))
})
