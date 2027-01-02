# Check the numbers yourself

This folder shows that the package calculates right. It takes examples whose results other people have
already published, calculates each one again, and puts the numbers side by side: SAS, R, Python
packages, and this package. We also ran 4041 of the numbers in SAS ourselves, to see all their digits.
You need no SAS and no R to run the check.

On 29 December 2026 it compared 6111 numbers from 138 examples. We know the reason of every
difference (see "Why some numbers differ").

## Words you will meet

- **Example**: one small data set with a result that somebody published.
- **SAS manual**: output that SAS or a paper printed. Often it has only four digits.
- **SAS run**: what SAS 9.4 M9 (9.04.01M9P060525, SAS/STAT 15.4) gave when we ran the example on 29
  December 2026. It has all digits.
- **Equal to a SAS manual**: our number, rounded as SAS prints it, shows the same digits.
- **Equal to a SAS run, to R or to Python**: our number is the same to about six digits.
- **Reason known**: the numbers differ, and we can say why. It is still counted as different.
- **Not compared**: the package does not calculate this number, or another program has no function for
  it. The report says which.

## Run it

1. Put the folders `tabreport` and `tabsummary` beside each other.
2. Open a terminal in the folder `tabsummary`.
3. Install everything with [uv](https://docs.astral.sh/uv/):

   ```bash
   uv sync
   ```

4. Get the data that may not be copied into this folder. This downloads about 30 MB, one time:

   ```bash
   uv run python validation/sas/fetch.py
   uv run python validation/pilot/fetch.py
   ```

   If you skip this step, the pilot study and the heart attack study are "not compared", and the program
   tells you so.

5. Compare:

   ```bash
   uv run python validation/run.py --without-tests
   ```

   It takes about 5 seconds. Without `--without-tests` it also runs the tests of the package, and
   takes half a minute.

6. Read the last line. `VALIDATION RESULT: PASS` means that every difference has a reason.
   `VALIDATION RESULT: FAIL` means that a number is wrong or missing, and the lines above it name
   which.
7. Open `validation/report.html` in your browser. The summary comes first, then the reasons, then
   every number. `validation/report.csv` has the same numbers for Excel.

## Make the PDF for readers

`how-we-validate.pdf` shows the comparison to people who do not run it: for each test the call and the
number in SAS, R, Python and this package, side by side.

1. Do steps 1 to 5 of "Run it". The PDF needs the downloaded data.
2. Type:

   ```bash
   uv run python validation/make_pdf.py
   ```

   It compares every number again, so a change in the package shows up in the PDF.
3. Read the last line. If a number is missing or differs without a reason, you get `No PDF was made`,
   and the lines above it say which number.

To show another test, add a `[[test]]` block to `calls.toml`: the calls, and the names of the numbers as
they stand in `report.csv`. Take each call from the scripts or the printed source, not from memory.

After a change in the package, run `run.py` and then `make_pdf.py`. `tests/test_validation.py` fails if
the PDF and `report.csv` do not show the same numbers.

## See it fail

A check that cannot fail is worth nothing, so try it. Open
`validation/sas/examples/ttest_two_groups/expected.csv`, change one digit, and run step 5 again. You
get `FAIL`, with the name of the number. Then change the digit back. The tests in
`tests/test_validation.py` do the same with a wrong digit, a missing number, a wrong name and a number
that is listed twice.

## What was compared

| Where the numbers come from | Examples | Against a SAS manual | Against our SAS run | Against R | Against Python |
|---|---|---|---|---|---|
| Published SAS output | 88 | 2107 equal, 108 different | 1855 equal, 281 different | 2214 equal | 1472 equal, 31 different |
| Help pages of R | 26 | SAS did not publish these | 181 equal, 34 different | 229 equal | 212 equal |
| Report of the CDISC pilot study | 9 | 1826 equal, 19 different | 12 equal, 59 different | 1845 equal | 1709 equal |
| Our own examples, for what no manual prints | 15 | none | 1594 equal, 25 different | 1105 equal, 7 different | none |
| Together | 138 | 3933 equal, 127 different | 3642 equal, 399 different | 5393 equal, 7 different | 3393 equal, 31 different |

Of the 399 numbers that differ from our SAS run, 383 are equal as soon as SAS gets stricter limits for
the end of its steps.

The CDISC pilot study is a clinical trial that was made public to show how a submission looks. We
calculated nine kinds of tables from its data and compared them with the printed report: who stopped
early, who took part, three efficacy scores, adverse events, and laboratory values.

## Why some numbers differ

Most differences with SAS have one cause. A model is found in steps, and SAS stops a step or two early.
We checked it in SAS itself: the same program with stricter limits for the end gives our number. Both
numbers stand in `sas_run.csv` (`value` and `strict`) and in `report.csv`, and `run.py` compares them. It
does not take our word for it.

For the others, `differences.csv` in each folder names the reason. A reason counts only if a second
program gives our number, or if our formula, changed as the reason says, gives the number of SAS. These
are the ones to know:

- The study report seems to round its p-values two times. It prints 0.058 where the value is 0.05745.
- The public data of the pilot study changed after the report. The report has 39 people who stopped
  because of an adverse event, the data have 40.
- statsmodels 0.15.0 has an error in its interval of Miettinen and Nurminen, and one in the robust
  error of a Cox model with several rows per person. SAS and R agree with us on both.
- Six standard errors in table 14-3.11 of the study differ from ours by up to 0.014%. The report is of
  2006. SAS of today, with the same program and data and stricter limits, gives our numbers.
- In an MMRM, R differs from SAS in seven p-values of tests with several degrees of freedom. Ours are
  those of SAS.

## Models and adjusted means, side by side

`run_models` puts one data set, the public pilot study with three groups, through every kind of model:
analysis of covariance, MMRM, logistic, ordinal, Cox, Poisson and negative binomial, with adjusted means,
all differences and Dunnett, and plain groups with Tukey. `run_crossover` is a crossover study. SAS and this
package agree on all 1223 numbers. Nine p-values of SAS are not compared, because this package has no Tukey
correction for adjusted means. Change of the score at week 24, analysis of covariance:

| | SAS | R | `.add_comparison("adjusted mean (ci)", "difference (ci)", "p-value", reference="Placebo", covariates=["base", "site"])` |
|---|---|---|---|
| Adjusted mean, placebo | 2.473676 | 2.473676 | 2.473676 |
| Adjusted mean, low dose | 2.006893 | 2.006893 | 2.006893 |
| Adjusted mean, high dose | 1.467662 | 1.467662 | 1.467662 |
| High dose - placebo | -1.006014 | -1.006014 | -1.006014 |
| 95% interval | -2.662534 to 0.650506 | -2.662534 to 0.650506 | -2.662534 to 0.650506 |
| p-value | 0.232641 | 0.232641 | 0.232641 |

## What is not proven

- We ran SAS on one day, through SAS OnDemand for Academics. `run.py` compares with the numbers of that
  day, it does not start SAS.
- Of the pilot study only table 14-3.11 was run in SAS. The rest is compared with the printed report, and
  so is the heart attack study with its printed output. A manual that prints four digits cannot check a
  fifth.
- 147 numbers of the SAS examples are not compared. For most of them the package has no method: the Firth
  correction of a Cox model, Savage scores, or models of repeated visits fitted by plain maximum
  likelihood. For some it uses another formula on purpose. The report lists every one.
- scipy is not independent of us. We use it for the normal, t, F and chi-square distributions and to
  search for the best fit, so an error there would be in both columns. SAS and R are independent.
- 2684 of the 6111 Python cells are empty. For 2196 of them we asked no Python package. For most of the
  others the Python packages that we used have no method, such as the model of repeated visits (MMRM) or
  the exact test of Fisher for more than two groups. Each empty cell gives its reason.
- From the study report we left out the tables of laboratory means (14-6.01), of shifts (14-6.05), of
  vital signs, and the survival figure. For the laboratory ranges we begin with the counts that the
  report prints, not with the data.
- `MIANALYZE` begins with the printed results of each data set, because the manual does not print the
  data that were filled in.

Other places where SAS, R and we do not agree stand in [FINDINGS.md](FINDINGS.md), by topic.

## Make the numbers of R again

You need this only if you want to check the R column. Install R, and the packages that the column "R
from" in `report.csv` names. Then:

```bash
Rscript validation/sas/check/run.R
Rscript validation/r/make.R
Rscript validation/sas/check/run.R validation/pilot/check
```

If your packages are in a folder of their own, name it first:

```bash
export R_LIBS_VALIDATION=<folder with your R packages>
```

## Make the numbers of SAS again

You need this only if you want to check the column "SAS run". SAS OnDemand for Academics is free and is
enough. The programs hold their data, so there is nothing to load.

1. Open SAS Studio and paste `sas/programs/macros.sas`. Run it. It makes four small helpers and prints
   nothing.
2. In the same session paste the program of an example, such as `sas/programs/ttest_paired.sas`. Run it.
3. The result is one long table. Each line names the step, the table of SAS, the row, the column and the
   number with all digits.
4. Find the line of your number: the column `place in the run` in `report.csv` gives step, table, row and
   column.

`sas_run.csv` in `sas`, `r`, `pilot` and `runs` keeps the numbers. `strict` is the number of the same
program with stricter limits. `Rscript check.R`, typed in the folder `runs`, makes the four numbers in R
that settle where SAS and we differ.

## Add an example

1. Make a folder: `validation/sas/examples/<name>`.
2. Put the data in `data.csv`.
3. Copy the printed numbers into `expected.csv`, with the digits exactly as printed. Never copy a
   number from this package.
4. Write in `about.csv` where the example comes from.
5. Add a function with the same `<name>` to a file in `validation/sas/ours`. It takes the data and gives
   back the numbers by name.
6. Run step 5 of "Run it".

## What is in the folders

| Folder or file | What it holds |
|---|---|
| `sas`, `r`, `pilot`, `runs` | The four groups of examples. `runs` has those that we made ourselves and ran in SAS |
| `sas/programs` | The SAS programs, with their data |
| `calls.toml`, `make_pdf.py` | What the PDF shows, and the script that makes it |
| `*/examples` | Data and printed numbers |
| `*/ours` | How this package calculates them |
| `*/others` | How scipy, statsmodels, lifelines and pandas calculate them |
| `*/r_results.csv` | What R gave |
| `*/sas_run.csv` | What SAS gave when we ran it |
| `*/differences.csv`, `*/proofs.csv` | Why a number differs, and the numbers that show it |
| `expected`, `derive`, `data` | Numbers for the tests of the package, and the R scripts that made them |

## Sources and licences

Only data and results were taken, no text and no programs. `about.csv` in each example has the address.

- 68 examples: the SAS/STAT and Base SAS manuals, SAS Institute, support.sas.com. The manuals are
  protected by copyright.
- 17 examples: [CAMIS](https://psiaims.github.io/CAMIS/), which compares SAS, R and Python. Apache 2.0.
- 1 example, `freq_cholesterol`: the counts and percents from a run of SAS 9.4 on its data
  `sashelp.heart`. No manual prints them, so you cannot look them up.
- 2 examples: SAS output in the R package [mmrm](https://github.com/openpharma/mmrm). Apache 2.0.
- 26 examples: data sets from R and its package survival. R is GPL 2 or 3, survival is LGPL 2 or later.
- The heart attack study (WHAS500) belongs to its authors, so `fetch.py` gets it from the University of
  California.
- The [CDISC pilot study](https://github.com/cdisc-org/sdtm-adam-pilot-project) is public. Its report is
  copied as numbers, and its data are downloaded.

The R column was made with R 4.5.3, the Python column with scipy 1.18.1, statsmodels 0.15.0, lifelines
0.30.3 and pandas 2.3.3.
