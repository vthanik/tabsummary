# Makes the small tables in docs/examples/data. Run: Rscript tools/make_data.R
#
# Three sources, named in docs/examples/data/SOURCES.txt:
# 1. pharmaverseadam (Apache 2.0) and the files of PHUSE (MIT): the CDISC pilot study.
# 2. Data sets that come with R: lung cancer, chicks, births. Penguins need R 4.5 or newer.
#    The vaccine trials need the package metadat.
# 3. Made-up patients and players, from the code below, with a fixed seed.
suppressPackageStartupMessages({
  library(pharmaverseadam)
  library(pharmaversesdtm)
})
into <- "docs/examples/data"
save <- function(data, name) {
  data <- as.data.frame(data)
  number <- vapply(data, is.double, NA)
  data[number] <- lapply(data[number], function(x) as.numeric(signif(x, 8)))
  file <- file.path(into, paste0(name, ".csv"))
  write.csv(data, file, row.names = FALSE, na = "")
  cat(sprintf("%-14s %5d rows\n", name, nrow(data)))
}
arm <- function(x) sub("Xanomeline ", "", x)
# "NASAL CONGESTION" is "Nasal congestion". Not for codes such as "MILD".
words <- function(x) ifelse(is.na(x), NA, paste0(substr(x, 1, 1), tolower(substring(x, 2))))

# ---- 1. the public CDISC pilot study

people <- subset(adsl, SAFFL == "Y")
start <- function(test) {
  rows <- subset(advs, PARAMCD == test & !is.na(ABLFL) & ABLFL == "Y" & is.na(DTYPE))
  round(rows$AVAL[match(people$USUBJID, rows$USUBJID)], 1)
}
reason <- subset(ds, DSCAT == "DISPOSITION EVENT")
people <- transform(
  people,
  TRT01P = arm(TRT01P), TRT01A = arm(TRT01A),
  TRT01AN = match(arm(TRT01A), c("Placebo", "Low Dose", "High Dose")),
  RACE = ifelse(
    grepl("INDIAN", RACE), "American Indian", words(sub(" OR .*", "", RACE))
  ),
  ETHNIC = ifelse(grepl("^NOT", ETHNIC), "Not Hispanic or Latino", "Hispanic or Latino"),
  HEIGHTBL = start("HEIGHT"), WEIGHTBL = start("WEIGHT"),
  DCSREAS = words(reason$DSDECOD[match(USUBJID, reason$USUBJID)])
)
people$BMIBL <- round(people$WEIGHTBL / (people$HEIGHTBL / 100)^2, 1)
people$DCSREAS[people$EOSSTT == "COMPLETED"] <- NA
# The efficacy population and its main score are in the first version of the study.
pilot <- function(name) {
  as.data.frame(haven::read_xpt(paste0(
    "https://github.com/phuse-org/phuse-scripts/raw/master/data/adam/cdiscpilot01/",
    name, ".xpt"
  )))
}
first <- pilot("adsl")
people$EFFFL <- first$EFFFL[match(people$USUBJID, first$USUBJID)]
people$COUNTRY <- "United States"
people$RANDFL <- ifelse(is.na(people$RANDDT), "N", "Y")
people$DTHCAUS <- words(people$DTHCAUS)
save(people[c(
  "USUBJID", "TRT01P", "TRT01A", "TRT01AN", "AGE", "AGEGR1", "SEX", "RACE", "ETHNIC",
  "HEIGHTBL", "WEIGHTBL", "BMIBL", "SAFFL", "EFFFL", "TRTDURD", "EOSSTT", "DCSREAS", "DTHFL",
  "COUNTRY", "SITEID", "RANDFL", "DTHCAUS", "LDDTHELD"
)], "adsl")

# Everybody who was screened, also those who were never randomized.
screened <- pharmaverseadam::adsl
screened$RANDDT <- as.character(screened$RANDDT)
screened$DCSREAS <- people$DCSREAS[match(screened$USUBJID, people$USUBJID)]
save(screened[c("USUBJID", "SITEID", "RANDDT", "EOSSTT", "DCSREAS")], "adscreen")

of_people <- function(data) subset(data, USUBJID %in% people$USUBJID)
adae$AEBODSYS <- words(adae$AEBODSYS)
adae$AEDECOD <- words(adae$AEDECOD)
adae$AEDECOD <- sub("gram st ", "gram ST ", sub("gram t ", "gram T ", adae$AEDECOD))
adae$AEDECOD <- sub("parkinson-white", "Parkinson-White", adae$AEDECOD)
save(of_people(adae)[c(
  "USUBJID", "AEBODSYS", "AEDECOD", "AESEV", "AESER", "AEREL", "AEOUT", "ASTDY",
  "AENDY", "TRTEMFL"
)], "adae")
medicine <- subset(of_people(adcm), CMDECOD != "UNCODED")
medicine$CMCLAS <- sub(", excl.", "", words(medicine$CMCLAS), fixed = TRUE)
medicine$CMDECOD <- words(medicine$CMDECOD)
save(unique(medicine[c("USUBJID", "CMCLAS", "CMDECOD")]), "adcm")
# The disease of the study itself has no code, so it is not in this table.
history <- subset(of_people(admh), !is.na(MHDECOD))
history$MHBODSYS <- sub("(incl ", "(including ", words(history$MHBODSYS), fixed = TRUE)
history$MHDECOD <- words(history$MHDECOD)
save(unique(history[c("USUBJID", "MHBODSYS", "MHDECOD")]), "admh")

visits <- c("Baseline", "Week 8", "Week 16", "Week 24")
lab <- subset(
  of_people(adlb),
  PARAMCD %in% c("ALT", "BILI", "CREAT", "CA", "POTAS") & AVISIT %in% visits & is.na(DTYPE)
)
lab$AVISITN <- match(lab$AVISIT, visits)
lab$PARAMCD[lab$PARAMCD == "POTAS"] <- "K"
save(lab[c(
  "USUBJID", "PARAMCD", "PARAM", "AVISIT", "AVISITN", "AVAL", "BASE", "CHG", "BNRIND", "ANRIND",
  "ANRHI", "ADY"
)], "adlb")
# Four liver tests, every value after the first day of treatment, with its grade.
hepatic <- subset(
  of_people(adlb),
  PARAMCD %in% c("ALT", "AST", "ALKPH", "BILI") & ADY > 1 & is.na(DTYPE) & !is.na(AVAL)
)
save(hepatic[c("USUBJID", "PARAMCD", "PARAM", "ADY", "AVAL", "ANRHI", "R2ANRHI", "ATOXGR")], "adlbhy")

# The worst grade of each test after the first day, beside the grade at the start. A grade
# below 0 is one for a low value, so the sign is left out.
tests <- c("WBC", "LYMPH", "PLAT", "ALT", "AST", "ALKPH", "BILI", "GGT", "SODIUM", "CA")
graded <- subset(
  of_people(adlb),
  PARAMCD %in% tests & ADY > 1 & is.na(DTYPE) & !is.na(ATOXGR) & !is.na(BTOXGR)
)
graded$ATOXGR <- abs(as.integer(graded$ATOXGR))
graded$BTOXGR <- abs(as.integer(graded$BTOXGR))
graded <- graded[order(match(graded$PARAMCD, tests), graded$USUBJID, -graded$ATOXGR), ]
graded <- graded[!duplicated(graded[c("USUBJID", "PARAMCD")]), ]
save(graded[c("USUBJID", "PARAMCD", "PARAM", "BTOXGR", "ATOXGR")], "adlbgr")

vital <- subset(
  of_people(advs),
  PARAMCD %in% c("SYSBP", "DIABP", "PULSE") & AVISIT %in% visits & DTYPE == "AVERAGE"
)
vital$AVISITN <- match(vital$AVISIT, visits)
vital$BASE <- with(
  subset(vital, AVISIT == "Baseline"),
  AVAL[match(paste(vital$USUBJID, vital$PARAMCD), paste(USUBJID, PARAMCD))]
)
vital$CHG <- ifelse(vital$AVISIT == "Baseline", NA, vital$AVAL - vital$BASE)
save(vital[c("USUBJID", "PARAMCD", "PARAM", "AVISIT", "AVISITN", "AVAL", "BASE", "CHG")], "advs")

score <- subset(
  of_people(pilot("adqsadas")), PARAMCD == "ACTOT" & ANL01FL == "Y" & EFFFL == "Y"
)
score$PARAM <- "ADAS-Cog (11)"
score$AVISITN <- match(score$AVISIT, visits)
score$SITEGR1 <- paste("Site", score$SITEGR1)
save(score[c(
  "USUBJID", "PARAMCD", "PARAM", "AVISIT", "AVISITN", "AVAL", "BASE", "CHG", "SITEGR1"
)], "adqs")

# The files give both doses the same drug levels: they were made for 54 mg, but the high dose
# is 81 mg. So the levels of the high dose are 1.5 times those of the file. Times stay.
more <- function(data) ifelse(arm(data$TRT01A) == "High Dose", 81 / 54, 1)
drug <- subset(adpp, PARAMCD %in% c("AUCLST", "CMAX", "TMAX", "LAMZHL") & PPSPEC == "PLASMA")
names <- c(
  AUCLST = "AUC to the last value (h*ug/mL)", CMAX = "Cmax (ug/mL)",
  TMAX = "Tmax (h)", LAMZHL = "Half-life (h)"
)
drug$PARAM <- names[drug$PARAMCD]
drug$AVAL <- drug$AVAL * ifelse(drug$PARAMCD %in% c("AUCLST", "CMAX"), more(drug), 1)
save(drug[c("USUBJID", "PARAMCD", "PARAM", "AVAL")], "adpp")

level <- subset(
  of_people(adpc),
  PARAMCD == "XAN" & PCSPEC == "PLASMA" & AVISIT == "Day 1" & NFRLT <= 16 & is.na(DTYPE)
)
level$HOUR <- round(level$NFRLT, 2)
level$AVAL <- level$AVAL * more(level)
level$AVALC <- ifelse(startsWith(level$PCSTRESC, "<"), "<BLQ", "")
save(level[c("USUBJID", "HOUR", "AVAL", "AVALC")], "adpc")

# The same study as SDTM. The values stay as they are in the file.
known <- function(data, columns) as.data.frame(data)[columns]
save(known(dm, c("USUBJID", "RFXSTDTC", "AGE", "SEX", "RACE", "ARMCD", "ARM", "ACTARMCD", "ACTARM")), "dm")
save(known(ae, c("USUBJID", "AESEQ", "AEBODSYS", "AEDECOD", "AESEV", "AESER", "AESTDY")), "ae")
save(known(suppae, c("USUBJID", "RDOMAIN", "IDVAR", "IDVARVAL", "QNAM", "QVAL")), "suppae")
save(known(ds, c("USUBJID", "DSSEQ", "DSCAT", "DSDECOD")), "ds")
standing <- subset(vs, VSTESTCD %in% c("SYSBP", "DIABP") & VSTPTNUM == 817 & !is.na(VSSTRESN))
save(known(standing, c(
  "USUBJID", "VSTESTCD", "VSTEST", "VSSTRESN", "VSSTRESU", "VSBLFL", "VISITNUM", "VISIT"
)), "vs")

# ---- 2. data sets of R

lung <- survival::lung
save(data.frame(
  patient = seq_len(nrow(lung)), sex = c("Men", "Women")[lung$sex], age = lung$age,
  ecog = lung$ph.ecog, weight_loss = lung$wt.loss, meal_calories = lung$meal.cal,
  days = lung$time, died = lung$status - 1
), "lung")
chicks <- as.data.frame(ChickWeight)
save(data.frame(
  chick = as.integer(as.character(chicks$Chick)), diet = paste("Diet", chicks$Diet),
  day = chicks$Time, weight = chicks$weight
), "chicks")
births <- MASS::birthwt
save(data.frame(
  mother = seq_len(nrow(births)), low_weight = c("no", "yes")[births$low + 1],
  age = births$age, mother_weight = births$lwt, smokes = c("no", "yes")[births$smoke + 1],
  race = c("White", "Black", "Other")[births$race], birth_weight = births$bwt
), "births")

liver <- survival::pbc[1:312, ]
save(data.frame(
  patient = liver$id, treatment = c("Drug", "Placebo")[liver$trt],
  age = round(liver$age), sex = c(m = "Men", f = "Women")[as.character(liver$sex)],
  stage = liver$stage, bilirubin = liver$bili, albumin = liver$albumin,
  cholesterol = liver$chol, copper = liver$copper, triglycerides = liver$trig,
  platelets = liver$platelet, days = liver$time,
  outcome = c("alive", "transplant", "died")[liver$status + 1]
), "liver")
save(data.frame(
  animal = seq_len(nrow(ToothGrowth)),
  given_as = c(OJ = "Orange juice", VC = "Vitamin C")[as.character(ToothGrowth$supp)],
  dose = ToothGrowth$dose, length = ToothGrowth$len
), "teeth")
birds <- datasets::penguins
save(data.frame(
  species = birds$species, island = birds$island,
  sex = c(female = "Female", male = "Male")[as.character(birds$sex)],
  bill_length = birds$bill_len, bill_depth = birds$bill_dep,
  flipper_length = birds$flipper_len, body_mass = birds$body_mass
), "penguins")
girls <- MASS::anorexia
save(data.frame(
  patient = seq_len(nrow(girls)),
  therapy = c(CBT = "Cognitive", Cont = "Usual care", FT = "Family")[as.character(girls$Treat)],
  before = girls$Prewt, after = girls$Postwt
), "anorexia")
trials <- metadat::dat.bcg[order(metadat::dat.bcg$year), ]
save(data.frame(
  study = sub(" et al", " and others", sub(" & ", " and ", trials$author)), year = trials$year,
  sick_vaccine = trials$tpos, n_vaccine = trials$tpos + trials$tneg,
  sick_control = trials$cpos, n_control = trials$cpos + trials$cneg
), "vaccine")

# ---- 3. made up: a cancer trial

set.seed(20261229)
n <- 160
drug_arm <- rep(c("Chemotherapy", "New drug"), n / 2)
new <- drug_arm == "New drug"
id <- sprintf("C-%03d", seq_len(n))
stage <- sample(c("III", "IV"), n, TRUE, c(.4, .6))
cancer <- data.frame(
  USUBJID = id, TRT01P = drug_arm, AGE = pmin(84, pmax(34, round(rnorm(n, 63, 9)))),
  SEX = sample(c("F", "M"), n, TRUE), ECOG = sample(0:2, n, TRUE, c(.45, .42, .13)),
  STAGE = stage, ITTFL = "Y"
)
draw <- runif(n)
response <- ifelse(
  new,
  as.character(cut(draw, c(0, .10, .44, .74, .95, 1), c("CR", "PR", "SD", "PD", "NE"))),
  as.character(cut(draw, c(0, .03, .22, .56, .94, 1), c("CR", "PR", "SD", "PD", "NE")))
)
cancer$BOR <- response
low <- c(CR = -100, PR = -88, SD = -29, PD = -12, NE = NA)[response]
high <- c(CR = -100, PR = -31, SD = 18, PD = 72, NE = NA)[response]
cancer$BESTCHG <- round(low + (high - low) * runif(n), 1)
risk <- exp(-0.55 * new + 0.45 * (stage == "IV") + 0.3 * cancer$ECOG)
slow <- c(CR = .35, PR = .55, SD = .9, PD = 1.9, NE = 1.3)[response]
grow <- rexp(n, .085 * risk * slow) + 1.2
dead <- grow + rexp(n, .055 * risk) + .5
seen <- runif(n, 9, 32)
months <- function(x) round(x, 1)
last <- pmin(dead, seen)
cancer$TRTDURM <- months(pmin(grow * runif(n, .8, 1), last))
cancer$EOTSTT <- ifelse(cancer$TRTDURM >= months(last) - .1 & dead > seen, "ONGOING", "STOPPED")
cancer$DTHMONTH <- ifelse(dead <= seen, months(dead), NA)
save(cancer, "cancer_adsl")
event <- function(name, text, when) {
  data.frame(
    USUBJID = id, PARAMCD = name, PARAM = text,
    AVAL = pmax(.1, months(pmin(when, seen))), CNSR = as.integer(when > seen)
  )
}
save(rbind(
  event("OS", "Overall survival (months)", dead),
  event("PFS", "Survival without progression (months)", pmin(grow, dead))
), "cancer_adtte")

scans <- do.call(rbind, lapply(which(!is.na(cancer$BESTCHG)), function(i) {
  at <- seq(2, min(12, max(2, floor(last[i] / 2) * 2)), 2)
  best <- cancer$BESTCHG[i]
  turn <- which.min(abs(at - runif(1, 2, 8)))
  way <- if (best < 0) c(best * seq_len(turn) / turn, best + cumsum(runif(length(at) - turn, 2, 14))) else best + (seq_along(at) - 1) * runif(1, 4, 11)
  data.frame(
    USUBJID = id[i], MONTH = c(0, at), PCHG = round(c(0, way), 1), AVALC = response[i],
    TRT01P = drug_arm[i]
  )
}))
save(scans, "cancer_adtr")
answer <- which(response %in% c("CR", "PR"))
first <- months(pmin(2 + 2 * rbinom(length(answer), 2, .4), pmax(cancer$TRTDURM[answer] * .6, .5)))
save(data.frame(
  USUBJID = id[answer], AVALC = response[answer], STARTM = first,
  ENDM = pmax(first + .5, months(pmin(grow[answer], last[answer])))
), "cancer_adrs")

# ---- 3. made up: injuries in three sports

players <- data.frame(
  player = seq_len(240), sport = rep(c("Football", "Handball", "Basketball"), each = 80),
  sex = sample(c("Women", "Men"), 240, TRUE), age = round(rnorm(240, 23, 3.6)),
  hours = round(rnorm(240, 210, 45))
)
save(players, "players")
count <- rpois(240, players$hours / 1000 * rep(c(4.6, 5.4, 3.3), each = 80))
places <- list(
  Football = c(Knee = .27, Ankle = .30, Thigh = .29, Shoulder = .04, Hand = .03, Head = .07),
  Handball = c(Knee = .26, Ankle = .22, Thigh = .09, Shoulder = .23, Hand = .15, Head = .05),
  Basketball = c(Knee = .23, Ankle = .42, Thigh = .07, Shoulder = .07, Hand = .16, Head = .05)
)
who <- rep(players$player, count)
injuries <- data.frame(
  player = who,
  body_part = vapply(who, function(i) {
    p <- places[[players$sport[i]]]
    sample(names(p), 1, prob = p)
  }, ""),
  days_lost = pmax(1, round(rlnorm(length(who), 2, .95)))
)
injuries$severity <- as.character(cut(injuries$days_lost, c(0, 7, 28, Inf), c("Mild", "Moderate", "Severe")))
save(injuries, "injuries")

# ---- 3. made up: for people of the pilot study, what its files do not have

set.seed(20261230)
kinds <- data.frame(
  DVCAT = c("Eligibility", "Eligibility", "Study conduct", "Study conduct", "Study conduct"),
  DVTERM = c(
    "Inclusion criterion not met", "Exclusion criterion met", "Visit outside the window",
    "Medication that is not allowed", "Wrong dose taken"
  ),
  chance = c(.04, .03, .12, .06, .03)
)
deviations <- do.call(rbind, lapply(seq_len(nrow(kinds)), function(i) {
  who <- people$USUBJID[runif(nrow(people)) < kinds$chance[i]]
  # A visit can be late more than once.
  if (kinds$DVTERM[i] == "Visit outside the window") who <- rep(who, 1 + rbinom(length(who), 1, .3))
  data.frame(USUBJID = who, kinds[rep(i, length(who)), c("DVCAT", "DVTERM")])
}))
save(deviations[order(deviations$USUBJID), ], "addv")

# In the study, the QTcF of nearly everybody is longer than 500 ms, which no table can show.
heart <- subset(vital, PARAMCD == "PULSE")[c("USUBJID", "AVISIT", "AVISITN")]
heart <- heart[order(heart$USUBJID, heart$AVISITN), ]
dose <- people$TRT01AN[match(heart$USUBJID, people$USUBJID)]
usual <- setNames(rnorm(nrow(people), 418, 16), people$USUBJID)
later <- heart$AVISITN > 1
heart$PARAMCD <- "QTCF"
heart$PARAM <- "QTcF (ms)"
heart$AVAL <- round(
  usual[heart$USUBJID] + rnorm(nrow(heart), 0, 11) + later * c(0, 3, 6)[dose] +
    later * rbinom(nrow(heart), 1, .03) * runif(nrow(heart), 25, 60)
)
start <- subset(heart, AVISITN == 1)
heart$BASE <- start$AVAL[match(heart$USUBJID, start$USUBJID)]
heart$CHG <- ifelse(later, heart$AVAL - heart$BASE, NA)
save(heart[c("USUBJID", "PARAMCD", "PARAM", "AVISIT", "AVISITN", "AVAL", "BASE", "CHG")], "adeg")

# What the doctor says about the ECG of each visit. Own seed: the tables above stay as they are.
set.seed(20261229)
finding <- c("Normal", "Abnormal, not clinically significant", "Abnormal, clinically significant")
visits <- heart[c("USUBJID", "AVISIT", "AVISITN")]
usual <- setNames(rnorm(nrow(people)), people$USUBJID)
visits$grade <- findInterval(
  usual[visits$USUBJID] + rnorm(nrow(visits), 0, .7) +
    (visits$AVISITN > 1) * c(0, .1, .2)[people$TRT01AN[match(visits$USUBJID, people$USUBJID)]],
  c(.7, 2.4)
)
first <- subset(visits, AVISITN == 1)
worst <- aggregate(grade ~ USUBJID, subset(visits, AVISITN > 1), max)
worst <- data.frame(USUBJID = worst$USUBJID, AVISIT = "Worst on treatment", AVISITN = 99, grade = worst$grade)
visits <- rbind(visits, worst)
visits <- visits[order(visits$USUBJID, visits$AVISITN), ]
step <- sign(visits$grade - first$grade[match(visits$USUBJID, first$USUBJID)])
visits$AVALC <- finding[visits$grade + 1]
visits$CHGCAT <- ifelse(visits$AVISITN > 1, c("Better", "No change", "Worse")[step + 2], NA)
save(visits[c("USUBJID", "AVISIT", "AVISITN", "AVALC", "CHGCAT")], "adegint")

# A crossover trial of two formulations of a drug. Own seed, as above.
set.seed(20261230)
who <- data.frame(SUBJECT = sprintf("S%02d", 1:24), SEQUENCE = rep(c("RT", "TR"), 12))
usual <- rnorm(24, 0, .30)
crossover <- do.call(rbind, lapply(1:2, function(period) {
  drug <- ifelse(substr(who$SEQUENCE, period, period) == "T", "Test", "Reference")
  size <- usual + rnorm(24, 0, .12) + .04 * (drug == "Test") + .03 * (period == 2)
  data.frame(
    who, PERIOD = period, TREATMENT = drug,
    AUC = round(exp(log(850) + size), 1), CMAX = round(exp(log(96) + size + rnorm(24, 0, .10)), 1)
  )
}))
save(crossover[order(crossover$SUBJECT, crossover$PERIOD), ], "crossover")
