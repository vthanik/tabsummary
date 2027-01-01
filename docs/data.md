# Example data

The examples read small files from a folder named `data`. Anybody can use them, and there are two ways.

## Without a download

Put the address of the website before the name of the file:

```{.python .skip}
import pandas as pd

data = "https://vthanik.github.io/tabsummary/examples/data/"
adsl = pd.read_csv(data + "adsl.csv")
adae = pd.read_csv(data + "adae.csv")
```

The rest of an example stays as it is. This needs access to the internet. If your organization blocks the
website, or Python reports an error with `CERTIFICATE_VERIFY_FAILED`, use the download below.

## With a download

1. Download [data.zip](examples/data.zip).
2. Unpack it in your working folder. It contains `data/lung.csv` and the other files.
3. Copy any example and run it.

{{files}}

`adsl.xpt` has the same content as `adsl.csv`, as a SAS transport file with labels.

## Sources

- **`adsl`, `adae`, `adcm`, `admh`, `adlb`, `adlbhy`, `adlbgr`, `advs`, `adpp`, `adpc`,
  `adscreen`**: the public CDISC pilot study, with 254 randomized patients with Alzheimer's disease who
  received placebo, a low dose or a high dose. The files are an extract of the R packages
  `pharmaverseadam` 1.3.0 and `pharmaversesdtm`, under the [Apache License
  2.0](https://www.apache.org/licenses/LICENSE-2.0). They have fewer columns and visits than the
  original, and shorter treatment names. In this version, 12 patients were randomized to the high dose
  but received the low dose. `admh` is the medical history. `adlbhy` has four liver tests with
  their grades, for all values after the first day of treatment. `adlbgr` has the worst
  post-baseline grade of ten tests, with the grade at baseline. `adscreen` also includes the 52
  patients who were screened but not randomized.
- **`dm`, `ae`, `suppae`, `vs`, `ds`**: the same study in the SDTM format, from `pharmaversesdtm`, under
  the same license. They have fewer columns and rows than the original. The values are unchanged.
- The high dose in **`adpc`** and **`adpp`** is partly simulated. The public files have the same drug
  concentrations for both doses, so the concentrations of the high dose (81 mg instead of 54 mg) were
  multiplied by 1.5. The sampling times are unchanged.
- **`adcoa`**: the visits of the same study with a cognitive score.
- **`adds`, `adexcl`, `adice`, `adie`, `adliver`, `adsu`, `adur`**: simulated, for the patients of the same
  study: periods of the study, reasons for exclusion, intercurrent events, criteria not met, liver events,
  tobacco and alcohol, and urine tests.
- **`addv`, `adeg`, `adegint`**: simulated, for the patients of the same study. `addv` has protocol deviations,
  because the public files have none. `adeg` has a QTcF value for each visit, because in the public
  files nearly every value is longer than 500 ms. `adegint` has the assessment of the ECG by a doctor at
  each visit.
- **`adqs`** and the column `EFFFL` of `adsl`: the cognitive score (ADAS-Cog) and the efficacy
  population of the same study, from the [files that CDISC and PHUSE
  published](https://github.com/phuse-org/phuse-scripts/tree/master/data/adam/cdiscpilot01).
- **`lung`**: 228 patients with advanced lung cancer. Loprinzi and others, Journal of
  Clinical Oncology 1994, 12(3): 601-607. In R: `survival::lung`.
- **`chicks`**: the weights of 50 chicks on four diets. Crowder and Hand, Analysis of
  Repeated Measures, 1990. In R: `ChickWeight`.
- **`births`**: 189 births in Springfield, Massachusetts, 1986. Hosmer and Lemeshow, Applied
  Logistic Regression, 1989. In R: `MASS::birthwt`.
- **`liver`**: 312 patients of a randomized trial in primary biliary cholangitis, a liver disease.
  Therneau and Grambsch, Modeling Survival Data, 2000. In R: the first 312 rows of `survival::pbc`.
- **`teeth`**: tooth growth in 60 guinea pigs that received vitamin C. Crampton, Journal of Nutrition
  1947, 33(5): 491-504. In R: `ToothGrowth`.
- **`penguins`**: 344 penguins of three species. Gorman and others, PLoS ONE 2014, 9(3): e90081. In
  R 4.5: `penguins`, in the public domain (CC0).
- **`anorexia`**: the weights of 72 young women before and after therapy. Hand and others, A
  Handbook of Small Data Sets, 1993. In R: `MASS::anorexia`.
- **`vaccine`**: 13 trials of a vaccine against tuberculosis, one row per trial. Colditz and
  others, JAMA 1994, 271(9): 698-702. In R: `metadat::dat.bcg`.
- **`cancer_...`, `crossover`, `dose_adsl`, `inj_...`, `pk_...`, `twodoses`, `vax_...`, `players`, `injuries`**:
  simulated. They contain no real patients, volunteers or players.

The script `tools/make_data.R` in the repository creates all files.
