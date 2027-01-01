# Use with an AI assistant

An AI assistant such as Claude Code, Codex, Cursor or GitHub Copilot can write the program for you. This package is
new, so an assistant does not know it well and guesses names that do not exist. The **skill** of `tabsummary`
corrects that.

- **Assistant**: a program that you ask in plain words, and that writes and runs code.
- **Skill**: a folder of text files that the assistant reads when it needs them. It says which step adds which
  rows, and has a program for each usual table. We run all its programs in our tests.
- **Prompt**: the message that you type.

## Install the skill

You do this once. Choose the line for your assistant.

**Claude Code.** Type this in Claude Code:

```text
/plugin install tabsummary --marketplace vthanik/tabsummary
```

To save the tables as PDF, Word, RTF or Excel, install the skill of `tabreport` too:

```text
/plugin install tabreport --marketplace vthanik/tabsummary
```

**Codex, Cursor, GitHub Copilot and others.** Type this in a terminal, in the folder of your project. It needs
[Node.js](https://nodejs.org), and asks which assistant you use:

```sh
npx skills add vthanik/tabsummary
```

**Claude.ai and the Claude app.** Download [tabsummary-skill.zip](tabsummary-skill.zip), and add the file as a skill in the
settings of Claude.

**Any other assistant.** Give it this address, and ask it to read the file first:

```text
https://raw.githubusercontent.com/vthanik/tabsummary/main/skills/tabsummary/SKILL.md
```

## Ask for a table

You do not need to name the skill. The assistant finds it by itself when you ask for a table. Copy a prompt, and
change the parts in `<angle brackets>`.

### Say which files and which table

```text
Use tabsummary to make a table of baseline characteristics from <data/adsl.csv>.
Show <age, sex, race and weight> for each <treatment group, TRT01A>.
Save it as <baseline.docx>.
```

You have no data yet? The [example data](data.md) are free to use.

### Say who is counted

The assistant cannot know which subjects your analysis plan includes. If you say it, the first table is right:

```text
Use tabsummary to make a table of adverse events by class and term.
The subjects are in <data/adsl.csv>, the events in <data/adae.csv>.
Count only <subjects of the safety population, SAFFL = Y>
and <treatment-emergent events, TRTEMFL = Y>.
Show terms with at least <5%> in any group.
```

### Name the method, or ask which one was used

```text
Use tabsummary to compare survival between <the two arms> in <data/adtte.csv>.
Use <a Cox model, stratified by STAGE>, and draw the Kaplan-Meier curves.
Tell me which methods and settings you used.
```

### Ask for a check

An assistant can make mistakes. Ask it to count one number again in another way:

```text
Count the subjects with <pruritus> in <the high dose group> again with plain pandas.
Is it the same number as in the table?
```

Look at the notes below the table as well. They name the methods and the subjects that were excluded.

## Make it the rule in a project

Put these lines in the file `AGENTS.md` of your project, or in `CLAUDE.md` for Claude Code. Then the assistant uses
the package without being asked:

```text
Make tables, statistics and figures with tabsummary, and save them with tabreport.
Read the tabsummary skill before you write the code.
Do not calculate counts, percentages or p-values by hand.
```

## What the skill does with your data

The skill holds only text and programs to copy. It runs nothing by itself and sends nothing. `tabsummary` calculates
on your computer.

**The assistant is a different matter.** What it reads, such as a printed table or the first rows of a file, goes to
the company that runs it. Ask in your organization what is allowed before you use it with patient data. To try it,
use the [example data](data.md): they are public already.

## Without the skill

An assistant that can read the web finds all pages of this website in one list,
[llms.txt](https://vthanik.github.io/tabsummary/llms.txt). Give it this address together with your question.

## Read the skill

The files are on GitHub:
[SKILL.md](https://github.com/vthanik/tabsummary/blob/main/skills/tabsummary/SKILL.md),
[programs for the usual tables](https://github.com/vthanik/tabsummary/blob/main/skills/tabsummary/references/tables.md) and
[figures](https://github.com/vthanik/tabsummary/blob/main/skills/tabsummary/references/figures.md). If an assistant
still writes something wrong, [open an issue](https://github.com/vthanik/tabsummary/issues) with your prompt.
