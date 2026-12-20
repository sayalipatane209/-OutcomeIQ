# Install required R packages for OutcomeIQ R Analytics & ML Engine
user_lib <- Sys.getenv("R_LIBS_USER")
if (nzchar(user_lib) && !dir.exists(user_lib)) {
  dir.create(user_lib, recursive = TRUE, showWarnings = FALSE)
}
if (nzchar(user_lib)) {
  .libPaths(c(user_lib, .libPaths()))
}

pkgs <- c(
  "plumber",
  "dplyr",
  "tidyr",
  "jsonlite",
  "ggplot2",
  "caret",
  "randomForest",
  "rpart",
  "quanteda",
  "text2vec",
  "renv",
  "testthat"
)

options(repos = c(CRAN = "https://cloud.r-project.org"))
installed <- rownames(installed.packages())
missing_pkgs <- setdiff(pkgs, installed)

if (length(missing_pkgs) > 0) {
  message("Installing missing R packages: ", paste(missing_pkgs, collapse = ", "))
  install.packages(missing_pkgs, dependencies = TRUE)
} else {
  message("All required R packages are already installed.")
}

still_missing <- setdiff(pkgs, rownames(installed.packages()))
if (length(still_missing) > 0) {
  stop("Failed to install packages: ", paste(still_missing, collapse = ", "))
}
message("All R packages verified successfully.")
