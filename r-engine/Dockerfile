FROM rocker/r-ver:4.4.2

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libsodium-dev \
    libcurl4-openssl-dev \
    libssl-dev \
    libxml2-dev \
    zlib1g-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN Rscript -e "install.packages(c('plumber', 'dplyr', 'tidyr', 'jsonlite', 'ggplot2', 'caret', 'randomForest', 'rpart', 'quanteda', 'text2vec', 'renv', 'testthat'), repos='https://cloud.r-project.org')"

COPY . .

EXPOSE 8001

CMD ["Rscript", "run_api.R"]
