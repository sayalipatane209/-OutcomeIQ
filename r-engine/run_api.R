# Launch OutcomeIQ R Plumber API on 0.0.0.0:8001 with unboxed JSON serializer (NULL/NA -> null)
user_lib <- Sys.getenv("R_LIBS_USER")
if (nzchar(user_lib) && dir.exists(user_lib)) {
  .libPaths(c(user_lib, .libPaths()))
}

library(plumber)

port <- as.integer(Sys.getenv("R_PORT", "8001"))
host <- Sys.getenv("R_HOST", "0.0.0.0")

pr <- plumber::plumb("plumber.R")
pr$setSerializer(plumber::serializer_unboxed_json(null = "null", na = "null"))
pr$setDocs(TRUE)
pr$run(host = host, port = port)
