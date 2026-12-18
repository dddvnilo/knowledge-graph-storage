args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2) {
    stop("Usage: Rscript verify_r.R VIRTUOSO_EXPORT.csv SOURCE_REFERENCE.csv")
}

read_qmatrix <- function(path) {
    as.matrix(read.csv(path, row.names = "item", check.names = FALSE))
}

verify_matrix <- function(received, reference) {
    stopifnot(identical(dim(received), c(19L, 9L)),
              identical(rownames(received), rownames(reference)),
              identical(colnames(received), colnames(reference)),
              all(received %in% c(0L, 1L)),
              all(received == reference))
}

exported <- read_qmatrix(args[1])
reference <- read_qmatrix(args[2])
verify_matrix(exported, reference)

# Supply reproducible demonstration responses so CDM can construct a DINA fit object.
set.seed(2026)
responses <- CDM::sim.din(N = 128, q.matrix = exported)$dat
colnames(responses) <- rownames(exported)
model <- CDM::din(responses, q.matrix = exported, rule = "DINA", maxit = 2, progress = FALSE)
received <- model$q.matrix
verify_matrix(received, reference)
cat(sprintf("CDM %s: %d item ids, %d attribute ids, %d identical cells\n",
            as.character(packageVersion("CDM")), nrow(received), ncol(received), length(received)))
