# How well the BLIM of each knowledge space in pisa.result.json predicts respondents it was not
# estimated on: 10-fold cross-validation, 5 times. Also checks that the estimates on the whole data
# are not local optima (60 random starts). Needs the packages pks and jsonlite; about half a minute.
#
#   Rscript cross_validation.R pisa.result.json ../data/pisa.csv
suppressPackageStartupMessages({library(jsonlite); library(pks)})
args <- commandArgs(trailingOnly = TRUE)
steps <- fromJSON(args[1])$steps
data <- as.matrix(read.csv(args[2]))
relations <- c("iita-v2", "iita-v3", "ita")
patterns <- as.matrix(expand.grid(rep(list(0:1), ncol(data))))
observed <- as.pattern(data)

space <- function(relation) {
  K <- as.matrix(steps[[paste0(relation, "-space")]]$result$states)
  storage.mode(K) <- "integer"
  dimnames(K) <- list(as.pattern(K), colnames(data))
  K
}
estimate <- function(K, rows, ...) suppressWarnings(blim(K, as.pattern(data[rows, ], freq = TRUE), method = "ML", ...))

# Probability of every response pattern under a fitted model.
predicted <- function(fit, K) {
  given_state <- apply(K, 1, function(state) apply(patterns, 1, function(r)
    prod(ifelse(state == 1, ifelse(r == 1, 1 - fit$beta, fit$beta), ifelse(r == 1, fit$eta, 1 - fit$eta)))))
  setNames(as.vector(given_state %*% fit$P.K), as.pattern(patterns))
}

set.seed(1)
everyone <- seq_len(nrow(data))
for (relation in relations) {
  K <- space(relation)
  starts <- replicate(60, as.numeric(logLik(estimate(K, everyone, randinit = TRUE))))
  cat(sprintf("%-8s log-likelihood %.1f, best of 60 random starts %.1f\n", relation,
              as.numeric(logLik(estimate(K, everyone))), max(starts)))
}

result <- matrix(0, 5, length(relations), dimnames = list(1:5, relations))
for (repetition in 1:5) {
  fold <- sample(rep(1:10, length.out = nrow(data)))
  for (f in 1:10) for (relation in relations) {
    K <- space(relation)
    p <- predicted(estimate(K, fold != f), K)
    result[repetition, relation] <- result[repetition, relation] + sum(log(pmax(p[observed[fold == f]], 1e-12)))
  }
}
cat("\nlog-likelihood of respondents left out, per repetition and on average:\n")
print(round(rbind(result, mean = colMeans(result)), 1))
