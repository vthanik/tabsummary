# Installation

tabsummary is not on PyPI yet, so you install it from GitHub. You do this once for each project.

## Four words you will meet

| Term | Meaning |
|---|---|
| Terminal | The window where you type commands: Terminal on a Mac, PowerShell on Windows |
| pip | The program that installs Python packages. It comes with Python |
| Virtual environment | A folder with the packages of one project, so that projects do not disturb each other |
| Git | The program that fetches the package from GitHub |

## 1. Check what you have

Type both lines in a terminal. On Windows, write `py` instead of `python3`:

```bash
python3 --version
git --version
```

You need Python 3.11 or later, from [python.org](https://www.python.org/downloads/), and any version of Git, from
[git-scm.com](https://git-scm.com/downloads).

## 2. Install the package

=== "Mac and Linux"

    Go to the folder of your project, make a virtual environment and install the package in it:

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    pip install git+https://github.com/vthanik/tabsummary pandas
    ```

=== "Windows"

    Go to the folder of your project, make a virtual environment and install the package in it:

    ```powershell
    py -m venv .venv
    .venv\Scripts\activate
    pip install git+https://github.com/vthanik/tabsummary pandas
    ```

=== "uv"

    In a project of [uv](https://docs.astral.sh/uv/):

    ```bash
    uv add git+https://github.com/vthanik/tabsummary pandas
    ```

=== "Jupyter"

    Run this in a cell, then restart the kernel:

    ```text
    %pip install git+https://github.com/vthanik/tabsummary pandas
    ```

If you work with Polars, write `polars` instead of `pandas`.

## 3. Check that it works

```python
import pandas as pd
import tabsummary as ts

data = "https://vthanik.github.io/tabsummary/examples/data/"
adsl = pd.read_csv(data + "adsl.csv")

subjects = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
subjects.table().add_summary("AGE").add_count("SEX")
```

If you see this table, everything works. In a script, write `print(...)` around the last line.

## More packages for some tasks

| Task | Command |
|---|---|
| Read SAS files, as in [labels from SAS](guide/subjects.md) | `pip install pyreadstat` |
| Change a saved Word file in Python | `pip install python-docx` |

## Update to the newest version

The version number does not change with each update, so `pip install --upgrade` finds nothing new. These commands
always fetch the newest version, the second one that of `tabreport`, which prints the pages:

```bash
pip install --force-reinstall --no-deps git+https://github.com/vthanik/tabsummary
pip install --force-reinstall --no-deps git+https://github.com/vthanik/tabreport
```

With uv:

```bash
uv lock --upgrade-package tabsummary --upgrade-package tabreport
uv sync
```

The [list of changes](changelog.md) shows what is new.

## If something goes wrong

| Message | What to do |
|---|---|
| `No matching distribution found for tabsummary` | The package is not on PyPI. Use the command above, with the address of GitHub |
| `Cannot find command 'git'` | Install Git, then open a new terminal |
| `requires a different Python` | Your Python is older than 3.11. Install a newer one and make the virtual environment again |
| `No module named 'tabsummary'` | The program runs with another Python than the one that has the package. Activate the virtual environment first. In Jupyter, install with `%pip` and restart the kernel |
| The command waits and then stops with a network error | A company network can block GitHub. Ask your IT department for access to `github.com` and `pypi.org`, and to `vthanik.github.io` for the example data |

Next: [your first table](start.md).
