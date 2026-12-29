# How SAS and R names map

You know the name of a statistic in SAS or R, and you want it here. Search with any name that you
know:

```python
import tabular_summary as ts

ts.stat.find("PROC FREQ RISKDIFF")
```

```python
ts.stat.find("wilcox.test")
```

Below is the whole list. **Here** shows first how you write it in a table, then the function that
calculates it alone. SAS and R stand there to help you find it. Similar does not mean identical:
the help of each function says which option gives the same number.

{{catalogue}}
