# Public data for the figures: the CDISC pilot study, from the R package
# pharmaverseadam (Apache 2.0). Column names are short and our own.
#
#   Rscript validation/derive/plot_data.R <library with pharmaverseadam>

args <- commandArgs(trailingOnly = TRUE)
if (length(args)) .libPaths(c(args[1], .libPaths()))
here <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
data <- file.path(dirname(dirname(normalizePath(here))), "data")
write <- function(x, name) {
  write.csv(x, file.path(data, name), row.names = FALSE, na = "")
}
short <- c(
  "Placebo" = "Placebo", "Xanomeline Low Dose" = "Low dose",
  "Xanomeline High Dose" = "High dose"
)
person <- function(x) sub("^01-", "", x)

s <- as.data.frame(pharmaverseadam::adsl)
s <- s[s$SAFFL %in% "Y", ]
write(
  data.frame(
    id = person(s$USUBJID), group = short[s$TRT01A], sex = s$SEX, age = s$AGE
  ),
  "plot_people.csv"
)

b <- as.data.frame(pharmaverseadam::adlb)
b <- b[b$PARAMCD %in% c("ALT", "ALB") &
  grepl("^(Baseline|Week [0-9]+)$", b$AVISIT) & b$SAFFL %in% "Y", ]
week <- ifelse(b$AVISIT == "Baseline", 0, suppressWarnings(
  as.numeric(sub("Week ", "", b$AVISIT))
))
b <- data.frame(
  id = person(b$USUBJID), group = short[b$TRT01A], test = b$PARAM,
  visit = b$AVISIT, week = week, day = b$ADY, value = b$AVAL,
  change = ifelse(week == 0, NA, b$CHG)
)
stopifnot(!anyDuplicated(b[c("id", "test", "week")]))
write(b[order(b$test, b$id, b$week), ], "plot_labs.csv")

e <- as.data.frame(pharmaverseadam::adae)
e <- e[e$TRTEMFL %in% "Y" & e$SAFFL %in% "Y", ]
write(
  data.frame(
    id = person(e$USUBJID), group = short[e$TRT01A], class = e$AEBODSYS,
    term = e$AEDECOD, severity = e$AESEV
  ),
  "plot_effects.csv"
)

p <- as.data.frame(pharmaverseadam::adpc)
p <- p[p$PARAMCD == "XAN" & is.na(p$DTYPE) & !grepl("[0-9]-[0-9]", p$ATPT) &
  p$NFRLT <= 48, ]
p <- data.frame(
  id = person(p$USUBJID), group = short[p$TRT01A], hour = round(p$NFRLT, 2),
  value = ifelse(p$PCSTRESC == "<BLQ", NA, round(p$AVAL, 5)), text = p$PCSTRESC
)
p$text[!is.na(p$value)] <- ""
p <- p[!duplicated(p[c("id", "hour")]), ]
write(p[order(p$id, p$hour), ], "plot_drug.csv")
