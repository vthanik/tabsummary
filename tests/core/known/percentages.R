# The known answers of test_known_percentages.py. Run: Rscript percentages.R
#
# They come from sentences, not from the package:
#   column_n     all persons of the treatment, also those without any record
#   with_record  the persons of the treatment with at least one record in this part of
#                the table, also if the value is missing
#   with_value   the persons of the treatment with at least one value of this variable
#                in this part of the table
#   row_total    the persons of this row, all columns together
#   by:<name>    the persons of the treatment with the same value of <name>, in this
#                part of the table
#
# A person with several records counts once. "Total" is a column with all persons.

set.seed(20270102)
people <- data.frame(
  id = sprintf("P%02d", 1:40),
  arm = rep(c("A", "B", "C"), c(17, 12, 11)),
  sex = rep(c("F", "M", "F", "F", "M"), 8)
)
# P05, P17, P18 and all of C after P35 have no record at all
with_records <- setdiff(people$id, c("P05", "P17", "P18", sprintf("P%02d", 36:40)))
records <- do.call(rbind, lapply(with_records, function(id) {
  visits <- sample(c("Day 1", "Week 2", "Week 9"), 6, replace = TRUE)
  visits <- visits[seq_len(sample(1:6, 1))] # some visits are missing, some come twice
  data.frame(
    id = id, visit = visits,
    base = sample(c("Normal", "High"), 1), # one value for each person
    value = sample(c("Low", "Normal", "High", NA), length(visits), TRUE,
                   c(.2, .4, .2, .2)),
    term = sample(c("Ache", "Fever", "Itch", "Rash", "Yawn"), length(visits), TRUE,
                  c(.3, .3, .15, .15, .1))
  )
}))
# nobody in C has a low value: a count of zero
records$value[records$id %in% people$id[people$arm == "C"] &
                records$value %in% "Low"] <- "Normal"
write.csv(people, "people.csv", row.names = FALSE, na = "")
write.csv(records, "records.csv", row.names = FALSE, na = "")

r <- merge(records, people, by = "id")
count <- function(id) length(unique(id))
out <- list()
keep <- function(...) out[[length(out) + 1]] <<- data.frame(...)
columns <- list(A = "A", B = "B", C = "C", Total = c("A", "B", "C"))

# part: which records and which persons belong to this part of the table
cells <- function(case, part, inside, persons) {
  for (level in c("Low", "Normal", "High")) for (column in names(columns)) {
    own <- inside & r$arm %in% columns[[column]]
    hit <- own & r$value %in% level
    whole <- c(
      column_n = sum(persons & people$arm %in% columns[[column]]),
      with_record = count(r$id[own]),
      with_value = count(r$id[own & !is.na(r$value)]),
      row_total = count(r$id[inside & r$value %in% level])
    )
    for (word in names(whole)) keep(
      case = case, word = word, part = part, row = level, column = column,
      n = count(r$id[hit]), N = whole[[word]]
    )
  }
}
all_records <- rep(TRUE, nrow(r))
everybody <- rep(TRUE, nrow(people))
cells("plain", "", all_records, everybody)
for (v in unique(r$visit)) cells("visit", v, r$visit == v, everybody)
for (s in c("F", "M")) cells("sex", s, r$sex == s, people$sex == s)
for (s in c("F", "M")) for (v in unique(r$visit))
  cells("sex and visit", paste(s, v), r$sex == s & r$visit == v, people$sex == s)

# The base grade beside each other below the treatment: each base is 100 % for itself
for (v in unique(r$visit)) for (level in c("Low", "Normal", "High"))
  for (arm in c("A", "B", "C")) for (b in c("High", "Normal")) {
    own <- r$visit == v & r$arm == arm & r$base == b
    keep(case = "base", word = "by:base", part = v, row = level,
         column = paste(arm, b), n = count(r$id[own & r$value %in% level]),
         N = count(r$id[own]))
  }

out <- do.call(rbind, out)
stopifnot(all(out$n <= out$N))
write.csv(out, "percentages.csv", row.names = FALSE)

# The order of the rows. Equal rows stand from A to Z.
terms <- sort(unique(r$term), method = "radix")
persons <- sapply(terms, function(x) sum(tapply(r$id[r$term == x], r$arm[r$term == x], count)))
events <- sapply(terms, function(x) sum(r$term == x))
inside <- function(arm) sapply(terms, function(x) count(r$id[r$term == x & r$arm == arm]))
rule <- list(frequency = persons, events = events, "by:A" = inside("A"),
             "by:B" = inside("B"), "by:C" = inside("C"))
orders <- do.call(rbind, lapply(names(rule), function(word) data.frame(
  word = word, place = seq_along(terms),
  term = terms[order(-rule[[word]], terms, method = "radix")],
  size = sort(rule[[word]], decreasing = TRUE)
)))
orders <- rbind(orders, data.frame(word = "alphabetical", place = seq_along(terms),
                                   term = terms, size = NA))
write.csv(orders, "orders.csv", row.names = FALSE, na = "")
print(orders)
print(table(out$n == 0, out$case))
