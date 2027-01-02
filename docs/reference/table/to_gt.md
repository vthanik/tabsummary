{{signature}}

Use it for a web page, or for a format that only `great_tables` has, such as a color scale. It keeps the printed
values, the labels, the row groups, the titles and the footnotes. The result has only the methods of `great_tables`, so
call the steps of this package first.

The package [great_tables](https://posit-dev.github.io/great-tables/) must be installed:
`pip install great_tables`.

## See also

| | |
|---|---|
| [Titles, borders and files](look.md) | The look of a table, without another package |
| [`save`](look.md#save) | Write PDF, Word, RTF, Excel, HTML or LaTeX files |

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

`tab_options` belongs to `great_tables`. Here it sets the size of the letters and the color behind the title:

```python
table.to_gt().tab_options(
    table_font_size="14px", heading_background_color="#eef3f8"
)
```

### What is lost

Page headers, page breaks and the lines of `.borders()` have no place in a `great_tables` table. A warning names them:

```{.python .skip}
table.page_header(left="Study 1").to_gt()
```

If a table has several pages, they stand below each other as row groups. The numbers of subjects in the labels are left
out if they differ between the pages, also with a warning.
