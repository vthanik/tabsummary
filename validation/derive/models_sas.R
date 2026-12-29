# Data and printed SAS results for the models. The numbers were typed from the
# sources that each line names. Run from the root of the repository:
#   Rscript validation/derive/models_sas.R <folder with adqsadas.xpt, adqscibc.xpt> \
#     <nb_data.dta>
# The two folders hold the public CDISC pilot study (ADaM) and
# https://stats.oarc.ucla.edu/stat/stata/dae/nb_data.dta
where <- commandArgs(TRUE)
save_data <- function(d, name) {
  write.csv(d, file.path("validation/data", paste0("models_", name, ".csv")),
            row.names = FALSE, na = "", quote = FALSE)
}
rows <- list()
add <- function(test, element, printed, citation) {
  digits <- ifelse(grepl("\\.", printed), nchar(sub(".*\\.", "", printed)), 0)
  # Half of the last printed digit.
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element, value = printed,
    tolerance = 0.5001 * 10^-digits, source = "SAS", citation = citation
  )
}

# ---- Public data of the CDISC pilot study ----
a <- as.data.frame(haven::read_xpt(file.path(where[1], "adqsadas.xpt")))
a <- subset(a, PARAMCD == "ACTOT" & EFFFL == "Y" & ANL01FL == "Y")
short <- c("Placebo" = "Placebo", "Xanomeline Low Dose" = "Low",
           "Xanomeline High Dose" = "High")
w <- subset(a, AVISIT == "Week 24")
c1 <- as.data.frame(haven::read_xpt(file.path(where[1], "adqscibc.xpt")))
c1 <- subset(c1, AVISIT == "Week 24" & EFFFL == "Y" & ANL01FL == "Y")
d <- data.frame(id = w$USUBJID, arm = short[w$TRTP], dose = w$TRTPN, site = w$SITEGR1,
                base = w$BASE, change = w$CHG)
d$cibic <- c1$AVAL[match(d$id, c1$USUBJID)]
d$id <- seq_len(nrow(d))
save_data(d, "adas_week24")
m <- subset(a, DTYPE != "LOCF" & AVISITN > 0)
save_data(data.frame(id = as.integer(factor(m$USUBJID)), arm = short[m$TRTP],
                     site = m$SITEGR1, visit = m$AVISITN, base = m$BASE,
                     change = m$CHG), "adas_visits")

csr <- "CDISC SDTM/ADaM Pilot Project, clinical study report, supporting table"
cite <- paste(csr, "14-3.01, PROC GLM")
add("adas", c("F model", "F arm", "F site", "F base"), c("1.77", "0.72", "2.09", "0.13"), cite)
add("adas", c("p model", "p arm", "p site", "p base"),
    c("0.0489", "0.4896", "0.0262", "0.7207"), cite)
add("adas", c("High Low", "High Placebo", "Low Placebo"),
    c("-0.53923124", "-1.00601360", "-0.46678236"), cite)
add("adas", paste(c("High Low", "High Placebo", "Low Placebo"), "std_error"),
    c("0.83610890", "0.84052936", "0.81804222"), cite)
add("adas", paste(c("High Low", "High Placebo", "Low Placebo"), "p_value"),
    c("0.5196", "0.2326", "0.5688"), cite)
add("adas", paste(c("High Low", "High Placebo", "Low Placebo"), "conf_low"),
    c("-2.187039", "-2.662534", "-2.078985"), cite)
add("adas", paste(c("High Low", "High Placebo", "Low Placebo"), "conf_high"),
    c("1.108577", "0.650506", "1.145420"), cite)
add("adas", paste("mean", c("High", "Low", "Placebo")),
    c("1.48854043", "2.02777167", "2.49455402"), cite)
add("adas", paste("mean", c("High", "Low", "Placebo"), "std_error"),
    c("0.60334071", "0.57490509", "0.58187565"), cite)
add("adas", paste("mean", c("High", "Low", "Placebo"), "conf_low"),
    c("0.299473", "0.894746", "1.347790"), cite)
add("adas", c("residual_sd", "r_squared"), c("5.157505", "0.094757"), cite)
add("adas dose", c("F dose", "F site", "F base", "p dose"),
    c("1.36", "2.10", "0.11", "0.2447"), cite)
cite <- paste(csr, "14-3.02, PROC GLM")
add("cibic", c("F arm", "F site"), c("0.48", "0.78"), cite)
add("cibic", c("High Low", "High Placebo", "Low Placebo"),
    c("0.12036016", "0.03287808", "-0.08748208"), cite)
add("cibic", paste(c("High Low", "High Placebo", "Low Placebo"), "std_error"),
    c("0.12827843", "0.12904679", "0.12615923"), cite)
add("cibic", paste("mean", c("High", "Low", "Placebo")),
    c("4.31772026", "4.19736010", "4.28484218"), cite)
cite <- paste(csr, "14-3.11, PROC MIXED")
add("mmrm", c("minus2", "null"), c("3087.84303515", "3202.34096801"), cite)
add("mmrm", c("aic", "bic", "covariance test"), c("3099.8", "3120.6", "114.50"), cite)
add("mmrm", c("8 8", "16 8", "16 16", "24 8", "24 16", "24 24"),
    c("16.8209", "11.2056", "28.2581", "11.8853", "14.4451", "31.3944"), cite)
terms <- c("arm", "site", "visit", "arm*visit", "base", "base*visit")
add("mmrm", paste(terms, "df2"), c("200", "218", "159", "187", "213", "158"), cite)
add("mmrm", paste(terms, "F"), c("0.20", "2.32", "0.71", "1.25", "0.00", "0.34"), cite)
add("mmrm", paste(terms, "p"),
    c("0.8184", "0.0129", "0.4918", "0.2926", "0.9510", "0.7137"), cite)
add("mmrm", paste("mean", c("Placebo", "Low", "High")), c("1.5535", "1.5136", "1.1270"), cite)
add("mmrm", paste("mean", c("Placebo", "Low", "High"), "std_error"),
    c("0.4930", "0.5236", "0.5552"), cite)
add("mmrm", paste("mean", c("Placebo", "Low", "High"), "df"), c("180", "211", "215"), cite)
add("mmrm", paste("mean", c("Placebo", "Low", "High"), "conf_low"),
    c("0.5808", "0.4815", "0.03263"), cite)
add("mmrm", paste("mean", c("Placebo", "Low", "High"), "conf_high"),
    c("2.5263", "2.5457", "2.2213"), cite)
pairs <- c("Placebo Low", "Placebo High", "Low High")
add("mmrm", pairs, c("0.03993", "0.4266", "0.3867"), cite)
add("mmrm", paste(pairs, "std_error"), c("0.7002", "0.7237", "0.7481"), cite)
add("mmrm", paste(pairs, "df"), c("195", "196", "212"), cite)
add("mmrm", paste(pairs, "p_value"), c("0.9546", "0.5562", "0.6058"), cite)
add("mmrm", paste(pairs, "conf_low"), c("-1.3410", "-1.0007", "-1.0881"), cite)
add("mmrm", paste(pairs, "conf_high"), c("1.4209", "1.8539", "1.8614"), cite)

# ---- SAS manuals ----
guide <- "SAS/STAT 9.22 User's Guide,"
cite <- paste(guide, "PROC GLM, Example 39.3, Unbalanced ANOVA for Two-Way Design")
text <- "1 1 42 44 36 13 19 22 1 2 33 . 26 . 33 21 1 3 31 -3 . 25 25 24
 2 1 28 . 23 34 42 13 2 2 . 34 33 31 . 36 2 3 3 26 28 32 4 16
 3 1 . . 1 29 . 19 3 2 . 11 9 7 1 -6 3 3 21 1 . 9 3 .
 4 1 24 . 9 22 -2 15 4 2 27 12 12 -5 16 15 4 3 22 7 25 5 12 ."
x <- matrix(suppressWarnings(as.numeric(scan(text = text, what = "", quiet = TRUE))),
            ncol = 8, byrow = TRUE)
save_data(data.frame(drug = rep(x[, 1], each = 6), disease = rep(x[, 2], each = 6),
                     y = c(t(x[, 3:8]))), "two_way")
add("two way", c("F drug", "F disease", "F drug*disease"), c("9.05", "1.88", "1.07"), cite)
add("two way", c("SS drug", "SS disease", "SS drug*disease"),
    c("2997.471860", "415.873046", "707.266259"), cite)
add("two way", c("p disease", "p drug*disease"), c("0.1637", "0.3958"), cite)
add("two way", paste("mean", 1:4),
    c("25.9944444", "26.5555556", "9.7444444", "13.5444444"), cite)
cite <- paste(guide, "PROC GLM, Example 39.4, Analysis of Covariance")
pre <- c(11, 8, 5, 14, 19, 6, 10, 6, 11, 3, 6, 6, 7, 8, 18, 8, 19, 8, 5, 15, 16, 13, 11,
         9, 21, 16, 12, 12, 7, 12)
post <- c(6, 0, 2, 8, 11, 4, 13, 1, 8, 0, 0, 2, 3, 1, 18, 4, 14, 9, 1, 9, 13, 10, 18, 5,
          23, 12, 5, 16, 1, 20)
save_data(data.frame(drug = rep(c("A", "D", "F"), each = 10), pre = pre, post = post),
          "drug_test")
add("ancova", c("F drug", "F pre", "p drug"), c("2.14", "36.01", "0.1384"), cite)
add("ancova", c("intercept", "A", "D", "pre"),
    c("-0.434671164", "-3.446138280", "-3.337166948", "0.987183811"), cite)
add("ancova", paste(c("intercept", "A", "D", "pre"), "std_error"),
    c("2.47135356", "1.88678065", "1.85386642", "0.16449757"), cite)
add("ancova", paste("mean", c("A", "D", "F")),
    c("6.7149635", "6.8239348", "10.1611017"), cite)
add("ancova", paste("mean", c("A", "D", "F"), "std_error"),
    c("1.2884943", "1.2724690", "1.3159234"), cite)
add("ancova", c("D A p_value", "A F p_value", "D F p_value"),
    c("0.9521", "0.0793", "0.0835"), cite)

cite <- paste(guide, "PROC LOGISTIC, Example 51.2, Categorical Predictors")
text <- "P F 68 1 No B M 74 16 No P F 67 30 No P M 66 26 Yes B F 67 28 No B F 77 16 No
 A F 71 12 No B F 72 50 No B F 76 9 Yes A M 71 17 Yes A F 63 27 No A F 69 18 Yes
 B F 66 12 No A M 62 42 No P F 64 1 Yes A F 64 17 No P M 74 4 No A F 72 25 No
 P M 70 1 Yes B M 66 19 No B M 59 29 No A F 64 30 No A M 70 28 No A M 69 1 No
 B F 78 1 No P M 83 1 Yes B F 69 42 No B M 75 30 Yes P M 77 29 Yes P F 79 20 Yes
 A M 70 12 No A F 69 12 No B F 65 14 No B M 70 1 No B M 67 23 No A M 76 25 Yes
 P M 78 12 Yes B M 77 1 Yes B F 69 24 No P M 66 4 Yes P F 65 29 No P M 60 26 Yes
 A M 78 15 Yes B M 75 21 Yes A F 67 11 No P F 72 27 No P F 70 13 Yes A M 75 6 Yes
 B F 65 7 No P F 68 27 Yes P M 68 11 Yes P M 67 17 Yes B M 70 22 No A M 65 15 No
 P F 67 1 Yes A M 67 10 No P F 72 11 Yes A F 74 1 No B M 80 21 Yes A F 69 3 No"
x <- matrix(scan(text = text, what = "", quiet = TRUE), ncol = 5, byrow = TRUE)
colnames(x) <- c("treatment", "sex", "age", "duration", "pain")
save_data(as.data.frame(x), "neuralgia")
full <- c("treatment", "sex", "treatment*sex", "age", "duration")
add("neuralgia full", full, c("11.9886", "5.3104", "0.1412", "7.2744", "0.0247"), cite)
add("neuralgia full", paste(full, "p"), c("0.0025", "0.0212", "0.9318", "0.0070", "0.8752"),
    cite)
add("neuralgia", c("treatment", "sex", "age"), c("12.6928", "5.3013", "7.6314"), cite)
b <- c("intercept", "A", "B", "F", "age")
add("neuralgia", paste(b, "estimate"),
    c("15.8669", "3.1790", "3.7264", "1.8235", "-0.2650"), cite)
add("neuralgia", paste(b, "std_error"),
    c("6.4056", "1.0135", "1.1339", "0.7920", "0.0959"), cite)
or <- c("A B", "A P", "B P", "F M")
add("neuralgia", paste(or, "ratio"), c("0.578", "24.022", "41.528", "6.194"), cite)
add("neuralgia", paste(or, "low"), c("0.093", "3.295", "4.500", "1.312"), cite)
add("neuralgia", paste(or, "high"), c("3.589", "175.121", "383.262", "29.248"), cite)

cite <- paste(guide, "PROC LOGISTIC, Example 51.3, Ordinal Logistic Regression")
x <- rbind(c(0, 0, 1, 7, 8, 8, 19, 8, 1), c(6, 9, 12, 11, 7, 6, 1, 0, 0),
           c(1, 1, 6, 8, 23, 7, 5, 1, 0), c(0, 0, 0, 1, 3, 7, 14, 16, 11))
save_data(data.frame(additive = rep(1:4, rowSums(x)),
                     rating = c(apply(x, 1, function(r) rep(1:9, r)))), "cheese")
add("cheese", c("1", "2", "3"), c("1.6128", "4.9645", "3.3227"), cite)
add("cheese", paste(c("1", "2", "3"), "std_error"), c("0.3778", "0.4741", "0.4251"), cite)
add("cheese", paste("cut", 1:8), c("-7.0802", "-6.0250", "-4.9254", "-3.8568", "-2.5206",
                                    "-1.5685", "-0.0669", "1.4930"), cite)
add("cheese", paste("cut", 1:8, "std_error"),
    c("0.5624", "0.4755", "0.4272", "0.3902", "0.3431", "0.3086", "0.2658", "0.3310"), cite)
add("cheese", c("aic", "bic", "lr", "score p"), c("733.348", "770.061", "148.4539", "0.6936"),
    cite)
# SAS stops a little before the top, which moves the last digits of a score test.
add("cheese", "score", "17.287", cite)
add("cheese", c("1 2 ratio", "1 2 low", "1 2 high"), c("0.035", "0.015", "0.080"), cite)

cite <- paste(guide, "PROC GENMOD, Poisson Regression, Figures 37.3 to 37.6")
save_data(data.frame(n = c(500, 1200, 100, 400, 500, 300), c = c(42, 37, 1, 101, 73, 14),
                     car = c("small", "medium", "large"), age = rep(1:2, each = 3)),
          "insure")
b <- c("intercept", "large", "medium", "1")
add("insure", b, c("-1.3168", "-1.7643", "-0.6928", "-1.3199"), cite)
add("insure", paste(b, "std_error"), c("0.0903", "0.2724", "0.1282", "0.1359"), cite)
add("insure", paste(b, "low"), c("-1.4937", "-2.2981", "-0.9441", "-1.5863"), cite)
add("insure", paste(b, "high"), c("-1.1398", "-1.2304", "-0.4414", "-1.0536"), cite)
add("insure", c("car", "age"), c("72.82", "104.64"), cite)
add("insure", c("deviance", "pearson", "loglik", "aic", "bic"),
    c("2.8207", "2.8416", "-16.4638", "40.9276", "40.0946"), cite)

cite <- paste("UCLA Statistical Consulting, SAS Data Analysis Examples,",
              "Negative Binomial Regression (PROC GENMOD output)")
x <- as.data.frame(haven::read_dta(where[2]))
save_data(data.frame(days = x$daysabs, math = x$math, prog = x$prog), "absent")
b <- c("intercept", "math", "2", "3")
add("absent", b, c("2.6153", "-0.0060", "-0.4408", "-1.2787"), cite)
add("absent", paste(b, "std_error"), c("0.1964", "0.0025", "0.1826", "0.2020"), cite)
add("absent", c("k", "k std_error", "pearson", "math lr", "prog lr"),
    c("0.9683", "0.0995", "339.88", "5.61", "45.05"), cite)

cite <- paste(guide, "PROC TTEST, AB/BA Crossover Design (data of Senn 2002)")
one <- c(310, 310, 370, 410, 250, 380, 330, 370, 310, 380, 290, 260, 90)
two <- c(270, 260, 300, 390, 210, 350, 365, 385, 400, 410, 320, 340, 220)
first <- rep(c("for", "sal"), c(7, 6))
save_data(data.frame(id = rep(1:13, 2), period = rep(1:2, each = 13),
                     drug = c(first, ifelse(first == "for", "sal", "for")),
                     pef = c(one, two)), "asthma")
add("asthma", c("estimate", "low", "high", "period"),
    c("46.6071", "22.8881", "70.3262", "15.8929"), cite)
add("asthma", c("t", "p", "period t", "period p", "df"),
    c("4.32", "0.0012", "1.47", "0.1683", "11"), cite)

cite <- paste("SAS/STAT 9.2 User's Guide, PROC MIANALYZE, Example 55.1, Reading Means",
              "and Standard Errors from a DATA= Data Set, EDF=30")
v <- c("Oxygen", "RunTime", "RunPulse")
add("fitness", paste(v, "mean"), c("47.180993", "10.511906", "171.517500"), cite)
add("fitness", paste(v, "between"), c("0.041478", "0.002948", "0.191086"), cite)
add("fitness", paste(v, "within"), c("0.930853", "0.073142", "3.114442"), cite)
add("fitness", paste(v, "total"), c("0.980626", "0.076679", "3.343744"), cite)
add("fitness", paste(v, "df"), c("26.298", "26.503", "25.463"), cite)
add("fitness", paste(v, "increase"), c("0.053471", "0.048365", "0.073626"), cite)
add("fitness", paste(v, "missing"), c("0.051977", "0.047147", "0.070759"), cite)
add("fitness", paste(v, "efficiency"), c("0.989712", "0.990659", "0.986046"), cite)
add("fitness", paste(v, "std_error"), c("0.990266", "0.276910", "1.828591"), cite)
add("fitness", paste(v, "low"), c("45.1466", "9.9432", "167.7549"), cite)
add("fitness", paste(v, "high"), c("49.2154", "11.0806", "175.2801"), cite)

out <- do.call(rbind, rows)
write.csv(out, "validation/expected/models_sas.csv", row.names = FALSE)
cat(nrow(out), "values\n")
