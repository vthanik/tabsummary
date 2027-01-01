{{signature}}

Use it for a web page, for LaTeX, or for a format that only `great_tables` has, such as a color scale. It keeps the printed
values, the headings, the sections, the titles and the footnotes. The result has only the methods of `great_tables`, so
call the steps of this package first.

The package [great_tables](https://posit-dev.github.io/great-tables/) must be installed:
`pip install great_tables`.

## See also

| | |
|---|---|
| [Titles, borders and files](look.md) | The look of a table, without another package |
| [`save`](look.md#save) | Write PDF, Word, RTF, Excel or HTML files |

## Examples

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
table = (
    ts.table(
        adsl,
        id="USUBJID",
        columns="TRT01A",
        labels={"AGE": "Age (years)", "SEX": "Sex"},
    )
    .add_summary("AGE", stats=["mean (sd)", "median"])
    .add_count("SEX")
    .title("Table 1", "Demographic data")
    .add_footnote("Safety population")
)
```

### Go on in `great_tables`

```python
table.to_great_tables().tab_options(
    table_font_size="14px", heading_background_color="#eef3f8"
)
```

### LaTeX for an article

```python
from pathlib import Path

latex = table.to_great_tables().as_latex()
Path("table1.tex").write_text(latex, encoding="utf-8")
```

The article needs `\usepackage{booktabs, caption}` once at the top, and `\input{table1.tex}` where the table belongs. Most
medical journals want a Word file: `.save("table1.docx")`.

### What is lost

Page headers, page breaks and the lines of `.borders()` have no place in a `great_tables` table. A warning names them:

```{.python .skip}
table.page_header(left="Study 1").to_great_tables()
```

If a table has several pages, they stand below each other as sections. The numbers of subjects in the headings are left
out if they differ between the pages, also with a warning.
