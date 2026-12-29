# Calculates the published examples again in R and writes ../r_results.csv.
# Run it with: Rscript validation/sas/check/run.R
# With names of procedures behind it, only those are done again.
# For the pilot study: Rscript validation/sas/check/run.R validation/pilot/check
local({
  extra <- Sys.getenv("R_LIBS_VALIDATION")
  if (nzchar(extra)) .libPaths(c(extra, .libPaths()))
})
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))))
wanted <- commandArgs(TRUE)
if (length(wanted) && dir.exists(wanted[1])) {
  here <- normalizePath(wanted[1])
  wanted <- wanted[-1]
}
root <- dirname(here)
found <- list()
now <- NULL
data_of <- function(name) {
  now <<- name
  file <- file.path(root, "examples", name, "data.csv")
  if (!file.exists(file)) file <- file.path(root, "cache", paste0(name, ".csv"))
  read.csv(file, check.names = FALSE, tryLogical = FALSE)
}
# put("name", value, "package"): one number. Names with a list of values: put(c(a = 1, b = 2), "stats").
put <- function(values, package = "stats", tolerance = 1e-6, prefix = "") {
  version <- if (package %in% c("stats", "base")) {
    paste0("R ", getRversion(), " ", package)
  } else {
    paste(package, packageVersion(package))
  }
  values <- unlist(values)
  stopifnot(length(names(values)) == length(values), all(nzchar(names(values))))
  # What cannot be estimated is a point in SAS, and is not in the list of numbers.
  values <- values[!is.na(values)]
  if (!length(values)) return(invisible())
  found[[length(found) + 1]] <<- data.frame(
    example = now, element = paste0(prefix, names(values)),
    value = formatC(as.numeric(values), digits = 15, format = "g"),
    from = version, tolerance = tolerance
  )
}
limits <- function(x, name = "") stats::setNames(as.numeric(x)[1:2], trimws(paste(name, c("low", "high"))))
files <- setdiff(sort(list.files(here, "[.]R$")), c("run.R", "ordered.R"))
if (length(wanted)) files <- intersect(files, paste0(wanted, ".R"))
for (f in files) {
  message(f)
  source(file.path(here, f), local = new.env(parent = globalenv()))
}
out <- do.call(rbind, found)
if (is.null(out)) quit(status = 0)
file <- file.path(root, "r_results.csv")
if (length(wanted) && file.exists(file)) {
  old <- read.csv(file, colClasses = "character")
  out$tolerance <- format(out$tolerance)
  out <- rbind(old[!old$example %in% out$example, ], out)
}
twice <- duplicated(out[c("example", "element")])
if (any(twice)) stop("Written twice: ", paste(out$example[twice], out$element[twice], collapse = "; "))
out <- out[order(out$example, method = "radix"), ]
out$tolerance <- vapply(as.numeric(out$tolerance), format, "")
write.csv(out, file, row.names = FALSE, quote = TRUE)
message(nrow(out), " numbers in ", file)
