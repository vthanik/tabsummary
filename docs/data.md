# The data of the examples

Every example reads a small file from a folder with the name `data`.

1. Take the file [data.zip](examples/data.zip).
2. Unpack it in the folder where you work. You then have `data/lung.csv` and the others.
3. Copy any example and run it.

{{files}}

`adsl.xpt` holds the same as `adsl.csv`, as a SAS transport file with labels.

## Where they come from

- **`adsl`, `adae`, `adcm`, `admh`, `adlb`, `adlbhy`, `adlbgr`, `advs`, `adpp`, `adpc`,
  `adscreen`**: the public pilot study of CDISC, 254 people with Alzheimer's disease on placebo, a low or a high dose. It is an
  extract of the R packages `pharmaverseadam` 1.3.0 and `pharmaversesdtm`, under the [Apache
  licence 2.0](https://www.apache.org/licenses/LICENSE-2.0). We kept fewer columns and visits, and
  shortened the names of the treatments. In this version 12 people were planned for the high dose
  and got the low one. `admh` is the medical history. `adlbhy` has four liver tests with their
  grades, every value after the first day of treatment. `adlbgr` has the worst grade of ten tests
  beside the grade at the start. `adscreen` also has the 52 people who were never randomized.
- The high dose in **`adpc`** and **`adpp`** is partly made up. The public files have the same drug
  levels for both doses, so we made those of the high dose (81 mg, not 54 mg) 1.5 times as high. The
  times stay.
- **`addv`, `adeg`**: made up, for the people of the same study. `addv` has protocol deviations,
  because the study has none in its files. `adeg` has a QTcF for each visit, because in the public
  files it is longer than 500 ms for nearly everybody.
- **`adqs`** and the column `EFFFL` of `adsl`: the memory score and the efficacy population of the
  same study, from the [files that CDISC and PHUSE
  published](https://github.com/phuse-org/phuse-scripts/tree/master/data/adam/cdiscpilot01).
- **`lung`**: 228 patients with advanced lung cancer. Loprinzi and others, Journal of
  Clinical Oncology 1994, 12(3): 601-607. In R it is `survival::lung`.
- **`chicks`**: the weights of 50 chicks on four diets. Crowder and Hand, Analysis of
  Repeated Measures, 1990. In R it is `ChickWeight`.
- **`births`**: 189 births in Springfield, Massachusetts, 1986. Hosmer and Lemeshow, Applied
  Logistic Regression, 1989. In R it is `MASS::birthwt`.
- **`liver`**: 312 patients of a trial in primary biliary cholangitis, a liver disease. Therneau
  and Grambsch, Modeling Survival Data, 2000. In R these are the first 312 rows of
  `survival::pbc`.
- **`teeth`**: the teeth of 60 guinea pigs after vitamin C. Crampton, Journal of Nutrition
  1947, 33(5): 491-504. In R it is `ToothGrowth`.
- **`penguins`**: 344 penguins of three species. Gorman and others, PLoS ONE 2014, 9(3): e90081. In
  R 4.5 it is `penguins`, free for every use (CC0).
- **`anorexia`**: the weight of 72 young women before and after a therapy. Hand and others, A
  Handbook of Small Data Sets, 1993. In R it is `MASS::anorexia`.
- **`vaccine`**: 13 trials of a vaccine against tuberculosis, one row for each trial. Colditz and
  others, JAMA 1994, 271(9): 698-702. In R it is `metadat::dat.bcg`.
- **`cancer_...`, `players`, `injuries`**: made up. No patient and no player in them exists.

`tools/make_data.R` in the package makes all of them.
