# epm: user guide

## What is this?

epm is a replacement for Excel for financial models (LBO, DCF, budgets, three-statement).

In Excel, a formula looks like `=B14*(1+C3)-D9`. Nobody knows what B14 is. In epm, you name
things and write formulas with the names:

```
revenue = prev(revenue) * (1 + revenue_growth)
```

What that gets you:

- **No cell references.** No broken links, no "who moved row 40".
- **Every change is saved as a version.** You can see what changed and undo it.
- **An AI assistant can build and edit the model for you**, and you can edit it yourself in the web app. Both work on the same model.
- **Checks run all the time.** "Does the balance sheet balance?" is shown at the top of the screen.

> **There is no login.** Access is by a private link that contains a secret token. Anyone
> who has that link can see and change every project, so keep it to yourself.

---

## Step 1: Connect the AI assistant

You only do this once. You need your service's private link, which looks like this (ask
whoever runs the service for the real one):

```
https://<host>/mcp/<token>
```

Copy it. Then follow the steps for the assistant you use.

### Claude (claude.ai or the Claude desktop app)

1. Click your name (bottom-left), then **Settings**.
2. Click **Connectors**.
3. Click **Add custom connector**.
4. In **Name**, type `epm`.
5. In the URL box, paste the link above.
6. Click **Add**.
7. Start a new chat. Click the **+** (or tools) button in the message box and make sure
   **epm** is switched on.

### ChatGPT

ChatGPT moves its menus often, so the names below may differ slightly on your screen.

1. Click your name (bottom-left), then **Settings**.
2. Find **Apps** (older versions call it **Connectors**).
3. Click **Create** (or **Add connector** / **New connector**).
4. In **Name**, type `epm`.
5. In **MCP server URL**, paste the link above.
6. Set authentication to **None** (there is no login yet).
7. Tick the box saying you trust this app, then click **Create**.
8. Start a new chat. Click **+** and pick **epm**.

If you don't see a way to add your own connector, look for a **Developer mode** switch
under **Settings** (try **Advanced settings**) and turn it on first.

### Check that it works

Type: **"List my epm projects."**

You should see a list that includes **Example: LBO**. If so, you're connected.

### What to ask it

- *"Make an editable copy of Example: LBO and call it Atlas."*
- *"In Atlas, change the interest rate to 5%. Show me the effect on equity IRR before you save."*
- *"Build me a simple 5-year DCF for a software company."*
- *"The balance sheet check is failing. Why?"*
- *"Undo that."*

The assistant shows you what will change first and saves only after you say so.

### Open the link it gives you

When the assistant creates a model, it replies with a **link** to it. **Click that link.**
It opens the model in the web app. That's all you need to do to get from chat to your model.
Whatever the assistant changes later shows up there within a few seconds.

---

## Step 2: Open the web app

**If the assistant gave you a link, click it and skip to Step 3.** You're already in your
model.

Otherwise, go to **https://epm-alpha.nommo.cloud**. You land on the **Projects** page. You'll see **Example: LBO**. It is read-only, so you
can't break it.

1. Click **Make an editable copy**.
2. Type a name, for example `Atlas`. Click OK.
3. The model opens. This is your own copy. Change whatever you like.

Other buttons on the Projects page:

- **New project**: an empty model.
- **Duplicate**: copy one of your projects.
- **Import…**: upload a model file you downloaded earlier (`.epm`), or a model's JSON file.
  The JSON file can have any name, as long as it holds a valid model.
- **Delete**: hides a project. **Show recently deleted → Restore** brings it back (30 days).

---

## Step 3: Find your way around

A model opens on its first table. The screen has these parts:

| Where | What is there |
| --- | --- |
| **Top bar** | The project name (click it to rename). The save status: **Saved · v3** means everything is saved. The checks and problems indicators. **Copy link**, **Upload…** and **Export**. |
| **Left side: Explorer** | Everything in the model. **Tables**, **Analyses** and **Checks** come first and are open. **Inputs** and **Calculations** come next and are folded: click one to open it, or use the search box to find anything by name or formula. The **+ New** menu adds new things. |
| **Middle** | Whatever you opened, in tabs. The first tab is always the **Dependency graph** (a map of what feeds what). |
| **Right side: Inspector** | Click any item and it shows its value for each year, its unit, what it depends on, and what depends on it. |
| **Bottom** | Three tabs: **Versions** (history), **Files** (uploaded data), **Outputs** (saved results). |

The words you'll see:

- **Metric**: one named number or row of numbers. Revenue, interest rate, EBITDA.
- **Assumption**: a metric you type in (an input). Found under **Assumptions** in the explorer.
- **Table**: a formatted statement, like an income statement, made from metrics.
- **Check**: a test that should always pass, like "assets = liabilities + equity".
- **Analysis**: a sensitivity table or chart, like IRR by entry and exit multiple.

### See where a number comes from

- **In a table, hover over a calculated number.** A small card shows the formula and the
  numbers it was made from, added up to the total, like this:

  ```
  gross_profit                  453.60
    revenue                    1,080.0
  − cogs                        626.40
  = gross_profit                453.60
  ```

  Click a name in the card to open that metric.
- **On a metric's page**, **Calculated from** lists what its formula reads and **Used by**
  lists what reads it. Only the direct neighbours are listed: click one to follow the chain
  a step at a time.
- **In the dependency graph**, click a metric once. Everything it is calculated from, and
  everything calculated from it, lights up; the rest fades. Folded folders stay folded and
  light up if part of the chain is inside. Click the metric again to open it. Click an empty
  spot to switch the highlight off.

---

## Step 4: Change a number

Example: change the interest rate.

1. In the explorer, open **Assumptions → Financing → interest_rate**.
2. Change the value to `0.05` (that's 5%).
3. Click **Preview**.
4. Look at the **Changes** panel. It shows what you changed, and how the key outputs, like
   equity IRR, move. **Nothing is saved yet.**
5. Happy? Click **Save**. The top bar changes to **Saved · v2**.
6. Not happy? Click **Revert**.

If the model rejects your change (for example you typed a name that doesn't exist), it tells
you why and does not save.

### Undo

You can always go back. Open the **Versions** tab at the bottom.

- **View**: look at an old version (read-only).
- **Restore**: make an old version the current one again. Nothing is deleted. The restore is
  itself a new version.

---

## Step 5: Add something new

Click **+ New** in the explorer and pick what to add: **Metric**, **Table**, **Analysis**,
**Check**, **Function**, **Source**, **Circularity** or **Axis**. Start with **Metric**.

When you make a metric, fill in:

- **Name**: no spaces, for example `management_fee`.
- **Formula**: use other metrics' names, for example `revenue * management_fee_rate`.
  Or a **value** if it is an input.
- **Unit**: for example `USD m` or `%`.
- **Folder**: where it sits in the explorer, for example `Assumptions/Operations`.

Then **Preview**, then **Save**.

Two rules that keep models clean:

1. **Never type a number inside a formula.** Make it its own assumption. Write
   `revenue * management_fee_rate`, not `revenue * 0.01`.
2. **Balances that carry over use `prev()`.** Cash this year = last year's cash plus this
   year's cash flow: `prev(cash) + fcf`.

---

## Step 6: Edit the whole model as text (the JSON editor)

Behind the buttons and forms, a model is one text file called **model.json**. The JSON
editor lets you see and edit all of it at once. Use it when you want to make many changes
fast, or paste in something you got from the AI assistant.

### Open it

1. In the explorer on the left, scroll down to the **Files** folder.
2. Click **model.json**.

The whole model opens in a text editor in the middle of the screen.

### What you are looking at

It looks like this (shortened):

```json
{
  "settings": {
    "name": "Atlas",
    "key_outputs": ["equity_irr", "moic"]
  },
  "metrics": {
    "interest_rate": {
      "unit": "%",
      "folder": "Assumptions/Financing",
      "value": 0.04
    },
    "revenue": {
      "unit": "USD m",
      "folder": "Income statement",
      "formula": "prev(revenue) * (1 + revenue_growth)"
    }
  }
}
```

How to read it:

- **`metrics`** holds every metric. Each one has a name (`interest_rate`) and a definition
  in curly brackets `{ }`.
- A definition has a **`value`** (an input you type) or a **`formula`** (calculated from
  other metrics), plus **`unit`** and **`folder`**.
- **`settings`** has the model's name and its **`key_outputs`**: the results shown whenever
  you preview a change.
- Other sections (`tables`, `checks`, `analyses`, `axes`, `sources`) work the same way:
  a name, then a definition.

### Make an edit

Example: add a management fee.

1. In `"metrics"`, after the last metric, type a comma, then add:

   ```json
   "management_fee_rate": {
     "unit": "%",
     "folder": "Assumptions/Operations",
     "value": 0.01
   }
   ```

2. Click **Preview**. Read the errors or the Changes panel.
3. Click **Save**.

### JSON rules (the usual mistakes)

- Text goes in **double quotes** `"like this"`. Not single quotes.
- Put a **comma between items**, but **not after the last one** in a list.
- Every `{` needs a closing `}`. Every `[` needs a closing `]`.
- Percentages are decimals: 5% is `0.05`.

If you break the rules, the editor says `not valid JSON` and refuses to save. Your text
stays on screen so you can fix it.

### Save, autosave and safety

- **Preview** checks your edit and shows what would change. Saves nothing.
- **Save** saves it as a new version.
- **Autosave** is switched on by default: it saves a few seconds after you stop typing.
  Untick **autosave** at the top of the editor if you'd rather save by hand.
- A bad edit is **never saved**. The model must pass its checks first.
- Something went wrong anyway? Go to **Versions** and **Restore** the one before.

### One thing to avoid

**Don't rename a metric by changing its name in the JSON.** The editor sees that as
"delete the old one, create a new one", and every formula that used the old name breaks.
To rename, right-click the metric in the explorer and choose **Rename**. That updates every
formula for you.

### The other file: functions.py

Next to model.json is **functions.py**. Open it the same way. It holds your own
custom calculations, written in Python. You can ignore it unless you need something the
built-in formulas can't do.

---

## Share and download

- **Copy link** (top bar) copies the project's web address. Anyone with it can open the
  project (this is the early test version).
- **Export** (top bar) offers two downloads:
  - **Excel workbook (.xlsx)**: the tables, one sheet each. A number that is plain
    arithmetic is a formula you can click on: if `c = b - a`, `b = 2 + 3` and `a = 1.5`, the
    cell shows `=(2+3)-1.5`. Anything more involved (a custom function, `prev()`, a loop) is
    written as its number. **Export to Excel** on a table's page downloads just that table.
  - **Model archive (.epm)**: the whole model as one file. Upload it later with **Import…**
    on the Projects page.
- **Upload…** (top bar) adds a file to the open project and saves a new version:
  - a data file (CSV or Excel) is stored with the model, ready to be read by a source;
  - a `.py` file replaces **functions.py**;
  - a `.json` file replaces the model's definitions (**model.json**). Your data files and
    functions stay. You are asked first.

---

## Command line: `fm`

`fm` is epm's command line. It does everything the app does (look at a model, run what-ifs,
change it, undo) from a terminal, so it suits scripts and coding agents. It works on model
**files on your computer**, not on the hosted service. To work on a hosted project, download
it (**Export → Model archive (.epm)**), run `fm` on the file, and upload the result with
**Import…** on the Projects page. That makes a new project; it doesn't update the original.

To get `fm`, install epm from its repository with `pip install -e ".[dev]"`. On Windows,
`epm.exe fm ...` runs the same commands.

The examples below use the sample LBO. Set `EPM_MODEL` once so you don't repeat the path:

```bash
export EPM_MODEL=examples/lbo
```

### The basics

```
fm [--model PATH] [--json] COMMAND [OPTIONS] [ARGUMENTS]
```

| Option | Meaning |
| --- | --- |
| `--model PATH`, `-m PATH` | The model: a `.epm` file, a model folder, or a model's JSON file. Can also be set with the `EPM_MODEL` environment variable. |
| `--json` | Print one JSON object instead of text (see below). |
| `--help` | On `fm` or on any command: what it does and its options. |

- **Global options come before the command.** `fm -m deal.epm list` works; `fm list -m
  deal.epm` is rejected (exit code 2).
- **Which model.** Without `-m` or `EPM_MODEL`, `fm` uses the model in the current folder
  if there is exactly one, otherwise the only `.epm` file in the current folder. If it finds
  none or several it stops with `no_model` or `ambiguous_model`.
- **Edits are saved straight away**, to the model file. Each editing command is one
  **atomic batch**: if any part fails, or the result would have a new error (an unknown
  metric name, say), nothing is saved. It prints what changed and how the key outputs move.
  `metric set` and `apply` have `--allow-errors` to save anyway. A check that fails is not
  such an error: it is reported, but doesn't stop a save.
- **Text or JSON.** Text is for people: tables, with problems printed as `error: ...` and
  `warning: ...` on stderr. With `--json`, every command prints
  `{"ok": ..., "data": ..., "errors": [...], "warnings": [...]}`. Every error has a `code`
  and a `message`; misspelled names come with suggestions.
- **Exit codes.** `0` success. `1` the command failed (`ok` is false). `2` the command was
  malformed (unknown option, missing argument).

### All commands at a glance

| Command | What it does |
| --- | --- |
| [`list`](#look-around) | List metrics, inputs, axes, sources, functions, tables, checks, circularities, analyses, files, or the built-in formula functions. |
| [`show`](#look-around) | One object's definition; for a metric also its value, unit, status and neighbours. |
| [`trace`](#look-around) | What a metric is calculated from, what uses it, or both. |
| [`validate`](#look-around) | Report every problem in the model. |
| [`run`](#calculate-and-try-ideas) | Calculate the model, optionally with temporary assumptions. |
| [`sweep`](#calculate-and-try-ideas) | Run many scenarios across input values. |
| [`metric`](#metrics) | `set`, `rename`, `delete` metrics. |
| [`axis`](#axes) | `set`, `rename`, `delete` axes (the periods, such as years). |
| [`source`](#data-files-and-sources) | `set`, `add`, `rename`, `delete` the mappings from CSV/Excel files to series. |
| [`file`](#data-files-and-sources) | `add`, `rename`, `delete` files stored in the model's `inputs/` folder. |
| [`function`](#custom-functions) | `set` (alias `add`), `show`, `rename`, `delete` custom Python functions. |
| [`table`](#tables-checks-loops-and-settings) | `set`, `show`, `rename`, `delete` tables. |
| [`check`](#tables-checks-loops-and-settings) | `set`, `rename`, `delete` checks. |
| [`circularity`](#tables-checks-loops-and-settings) | `set`, `rename`, `delete` declared loops. |
| [`settings`](#tables-checks-loops-and-settings) | `set` the model's name, currency and so on. |
| [`analysis`](#saved-analyses) | `set`, `run`, `rename`, `delete` saved sensitivities. |
| [`apply`](#apply-a-batch-of-changes) | Apply a JSON batch of operations in one go, or preview it. |
| [`init`](#create-pack-and-export) | Create a new model. |
| [`pack`, `unpack`](#create-pack-and-export) | Turn a model folder into a `.epm` file, and back. |
| [`export`](#create-pack-and-export) | Write the tables to an Excel workbook. |
| [`serve`](#live-sessions-undo-and-proposals) | Open the model in the local web app, and keep a live session. |
| [`pending`, `history`, `undo`, `redo`, `rollback`](#live-sessions-undo-and-proposals) | Review proposed changes and step back through changes (need `fm serve`). |

### Look around

These commands never change the model.

**`fm list [KIND]`** lists objects. `KIND` is `metrics` (the default), `inputs` (metrics you
type in or read from a file, not formulas), `axes`, `sources`, `functions`, `tables`,
`checks`, `circularities`, `analyses`, `files`, or `builtins` (the functions you can use in
formulas, with their signatures; this one needs no model).

| Option | Meaning |
| --- | --- |
| `--folder FOLDER` | Only objects in exactly this folder, such as `Assumptions/Operations`. |
| `--search TEXT` | Only objects whose name, folder or description contains the text (not case-sensitive). |

```bash
fm list inputs --folder Assumptions/Operations
```

```text
name             kind   axis  unit  folder                  definition
---------------  -----  ----  ----  ----------------------  ------------------------------------
revenue_growth   value  fy    %     Assumptions/Operations  {'2025': 0.08, '2026': 0.07, ... }
gross_margin     value        %     Assumptions/Operations  0.42
sga_pct_revenue  value        %     Assumptions/Operations  0.19
```

(The real output shows every period of `revenue_growth`; it is shortened here.)

A metric's `kind` is `value`, `input` (read from a file), `formula`, or `formula+history`.
Add `--json` to get every field.

**`fm show NAME`** shows one object. For a metric it gives the definition, unit, axis,
status, what it depends on, what uses it, and its values:

```bash
fm show interest_expense
```

```text
metric interest_expense  [USD m]  axis fy
  formula: tlb_interest + notes_interest + revolver_interest
  history: is:Interest expense
  status: ok (solved by circularity 'average_balance_interest' in 9 iterations)
  depends on: tlb_interest, notes_interest, revolver_interest
  used by: ebt
  relation: complex (solved in circularity 'average_balance_interest')

fy                 2022   2023   2024   2025   2026   2027   2028   2029   2030
----------------  -----  -----  -----  -----  -----  -----  -----  -----  -----
interest_expense  20.00  19.00  18.00  96.50  92.05  86.18  79.10  70.90  61.55
```

`fm show settings` shows the model's settings. If two kinds of object share a name, add
`--kind` (`metric`, `axis`, `source`, `table`, `check`, `circularity`, `analysis`,
`function` or `settings`).

**`fm trace NAME`** follows the chain of calculation.

| Option | Meaning |
| --- | --- |
| `--upstream` (default) | What the metric is calculated from. |
| `--downstream` | What is calculated from the metric. |
| `--both` | Every chain through the metric: what it reads and what reads it. |
| `--depth N` | Follow only N levels (default: all the way). |

```bash
fm trace tax_rate --downstream --depth 1
```

**`fm validate`** checks references, axes, units, data files and functions, without
calculating scenarios. It prints `model is valid`, or the problems, and exits with `1` if
there is an error (warnings alone don't fail it).

### Calculate and try ideas

`run` and `sweep` never change the model. They are for "what if?".

**`fm run`** calculates the model.

| Option | Meaning |
| --- | --- |
| `--set NAME=VALUE` | Use this value for `NAME` in this run only. Repeat for several. `VALUE` is a number, or a JSON value. |
| `--output NAME`, `-o NAME` | Show only these metrics. Repeat, or separate with commas. Without it, everything is shown. |
| `--save-cache` | Keep the calculated values in the model's `cache/` so the next run starts faster. |

```bash
fm run --set interest_rate=0.06 -o equity_irr,moic
```

```text
equity_irr  16.56%
moic         2.15x
```

Without `--output`, `run` calculates every metric **and runs the checks**. It reports how
many passed and lists any that failed, and exits with `1` if a check with severity `error`
failed. With `--output`, checks are not run.

**`fm sweep`** runs many scenarios at once.

| Option | Meaning |
| --- | --- |
| `--input NAME=VALUES`, `-i` | The input to vary (required, repeatable). `VALUES` is a list, `0.04,0.06,0.08`, or a range, `0.04:0.08:0.02` (start:stop:step, both ends included). |
| `--output NAME`, `-o` | What to report (required, repeatable). A series needs a period: `tlb_close@2027`. |
| `--mode grid\|zip` | `grid` (default) tries every combination. `zip` pairs the values by position. |
| `--set NAME=VALUE` | A value held fixed in every scenario. |

```bash
fm sweep -i interest_rate=0.04:0.08:0.02 -o equity_irr
```

```text
interest_rate  equity_irr  status  error
-------------  ----------  ------  -----
0.04               0.1735  ok
0.06               0.1656  ok
0.08                0.157  ok
```

A scenario that fails shows its `status` and `error` on its own row; the others still run.
A thousand scenarios of the sample LBO take a few seconds.

### Changing the model

Most objects have the same commands: `set` creates the object or changes the fields you
give (fields you leave out stay as they are), `rename` changes the name and **updates every
reference** to it, and `delete` removes it, **failing while anything still uses it**.

```text
fm metric rename dso receivable_days
fm metric delete revenue_growth
error: delete metric 'revenue_growth': metric 'revenue_growth' is still used by metric 'revenue'
```

`rename` and `delete` exist for `metric`, `axis`, `source`, `file`, `function`, `table`,
`check`, `circularity` and `analysis`. `settings` has only `set`.

In a `set` command, give an option an empty value to clear that field (`--folder ""`). A
`set` with no options fails with `nothing to set; pass at least one option`.

#### Metrics

**`fm metric set NAME`** creates a metric or changes one. A metric is defined by **one** of
`--value`, `--values`, `--formula`, `--input` or `--cell`; passing two is an error.

| Option | Meaning |
| --- | --- |
| `--value N` | A single number: `--value 0.25`. |
| `--values PERIOD=N,...` | A number per period: `--values "2025=0.2,2026=0.25"`. Use `2027=null` for a gap. |
| `--formula TEXT` | A formula over other metrics' names: `--formula "ebitda - depreciation_amortization"`. |
| `--input SOURCE:ITEM` | A series read from a source, by its row or column label: `--input ops:volume`. |
| `--cell SOURCE:CELL` | A single value read from a cell: `--cell deal:B4`. |
| `--history SOURCE:ITEM` | Fill the historical periods of a formula metric from a source. |
| `--no-history` | Remove the history binding. |
| `--scale N` | Multiply the values read from the source, such as `0.001` to go from thousands to millions. Applies to `--input`, `--cell` or `--history` in the same command. |
| `--unit TEXT` | `"USD m"`, `%`, `x`, `days`. Worked out from the formula when left out. |
| `--axis NAME` | The axis. Usually worked out from the formula. |
| `--scope all\|forecast` | `forecast` means the metric only exists after the historical periods. |
| `--folder TEXT` | Where it sits in the explorer, such as `Assumptions/Financing`. |
| `--description TEXT` | A note for readers. |
| `--allow-errors` | Save even if the model would then have errors. |

```bash
fm metric set tax_rate --value 0.25 --unit % --folder Assumptions/Financing
```

```bash
fm metric set revenue --formula "prev(revenue, init=100) * (1 + revenue_growth)" --unit "USD m"
```

```text
committed: upsert metric 'revenue' [1dfc0e3a]
  added    metric revenue
effect on outputs:
  revenue: new
```

The id in brackets is the saved change; the app lists it under **Versions**. Switching a
metric to a value or an input drops its history binding, because history only belongs to
formulas. A formula that names a metric that doesn't exist is refused:

```text
error: validation: metric:bad: unknown metric 'nope'
```

#### Axes

An axis is the list of periods metrics run along. **`fm axis set NAME`** creates or changes
one.

| Option | Meaning |
| --- | --- |
| `--values LIST` | `2024-2030` for a run of years, or labels: `base,up,down`. |
| `--historical LIST` | Which of the values are actuals, e.g. `2024-2025`. |
| `--kind period\|category` | `period` for time, `category` for scenarios or segments. |
| `--label TEXT` | A display name. |

#### Data files and sources

A **source** says how to read a CSV or Excel file stored in the model's `inputs/` folder.
Metrics then read from the source by name.

**`fm file add LOCAL_FILE`** copies a file from your computer into `inputs/`, replacing a
file at the same path. `--as PATH` stores it under another path inside the model, such as
`inputs/is_2024.xlsx`. Without `--as` it goes to `inputs/<its name>`.

**`fm source add NAME --file LOCAL_FILE`** copies a file in and creates the source in one
step. It fails if the name is taken.

| Option | Meaning |
| --- | --- |
| `--file LOCAL_FILE` | The local CSV or Excel file to copy into `inputs/`. Required. |
| `--sheet TEXT` | The Excel sheet. |
| `--range A1:H40` | The cells to read. |
| `--orientation rows\|columns` | `rows` (default): each row is a series and the first row holds the period labels. `columns`: each column is a series. |
| `--axis NAME` | The axis the labels belong to. |

**`fm source set NAME`** creates a source or changes some of its fields. It takes
the same options plus the following.

| Option | Meaning |
| --- | --- |
| `--file LOCAL_FILE` | Copy a local file in (with `--as PATH` to choose where) and point the source at it. |
| `--path PATH` | Point the source at a file already in the model, such as `inputs/ops.csv`. |
| `--index N_OR_LETTER` | Where the period labels are: a row number (`rows`) or a column letter (`columns`). |
| `--labels LETTER_OR_N` | Where the series names are: a column letter (`rows`) or a row number (`columns`). |
| `--delimiter TEXT` | The separator in a CSV file. |

```bash
fm source add ops --file ops.csv --orientation columns --axis fy
```

```bash
fm metric set volume --input ops:volume
```

```bash
fm metric set price --input ops:price --scale 2
```

`fm list files` shows what is stored and how big each file is; `fm list sources` lists the
sources.

#### Custom functions

For logic the built-in formula functions can't express, write a Python function. **`fm
function set NAME`** adds or replaces one `@function` in the model's `functions.py`. Give
**exactly one** of:

| Option | Meaning |
| --- | --- |
| `--file PATH` | A Python file that holds the function. |
| `--code TEXT` | The function's source text. |

```bash
fm function set double --code $'@function\ndef double(x):\n    return x * 2\n'
```

```bash
fm metric set volume_doubled --formula "double(volume)"
```

`fm function show NAME` prints a function's source, and `fm list functions` lists them with
their signatures. Functions run in a separate, restricted process, but that is not a
security boundary: only open models whose functions you trust.

#### Tables, checks, loops and settings

**`fm table set NAME`** creates or changes a table.

| Option | Meaning |
| --- | --- |
| `--rows LIST` | Comma-separated rows. A metric name is a row; `name:subtotal` gives it a style; `#Some text` is a heading. |
| `--axis NAME` | The axis to show. |
| `--folder TEXT` | Where the table sits in the explorer. |

```bash
fm table set income --rows "#Income statement,revenue,ebitda:subtotal,ebit"
```

`--rows` replaces all the rows. A row can't have a comma in it, and custom row labels aren't
available here; use a [batch](#apply-a-batch-of-changes) for those. **`fm table show
NAME`** prints the table with calculated values.

**`fm check set NAME`** creates or changes a check, a rule that should always hold.

| Option | Meaning |
| --- | --- |
| `--expr TEXT` | The test. It passes where the expression is true, or within the tolerance of zero: `total_assets - total_liabilities_and_equity`. |
| `--tolerance N` | How close to zero counts as zero. |
| `--severity error\|warning` | `error` (the default): a failure makes `fm run` exit with `1`. `warning`: a failure is only reported. Neither stops a change from being saved. |

**`fm circularity set NAME`** declares a loop that is solved by repeating the calculation.
It is for same-period loops, such as interest on average debt balances (a loop through
`prev()` is not one and needs no declaring).

| Option | Meaning |
| --- | --- |
| `--metrics A,B,C` | Every metric in the loop. |
| `--tol N` | How small the change must get before it stops. |
| `--max-iter N` | The most repeats. |
| `--damping N` | Below 1 to calm a loop that swings. `1` is no damping. |
| `--seed N` | The starting value. |

**`fm settings set`** changes the model's settings.

| Option | Meaning |
| --- | --- |
| `--name TEXT` | The model's name. |
| `--currency TEXT` | For example `USD`. |
| `--default-axis NAME` | The axis to use when a formula doesn't say. |
| `--strict-units` / `--no-strict-units` | Make a unit mismatch an error rather than a warning. |
| `--key-outputs A,B,C` | The metrics shown in every preview. |

#### Saved analyses

An analysis is a sensitivity you keep, with an optional chart. **`fm analysis set NAME`**
creates or changes one:

| Option | Meaning |
| --- | --- |
| `--input NAME=VALUES`, `-i` | An input to vary, same format as `sweep`. Repeat for several. Replaces the saved inputs. |
| `--output NAME`, `-o` | Outputs to report: a metric, or `metric@period`. |
| `--mode grid\|zip` | Every combination, or values paired by position. |
| `--set NAME=VALUE` | A value held fixed. |
| `--plot line\|heatmap` | Add a chart. |
| `--x`, `--y`, `--z` | What goes on the chart. By default `x` is the first input. For a `line`, `y` is the outputs (comma-separated). For a `heatmap`, `y` is the second input and `z` is the first output. |
| `--format TEXT` | How to show values, such as `.1%`. |

```bash
fm analysis set entry_exit --input entry_multiple=8,9,10 --input exit_multiple=8,9,10 -o equity_irr --plot heatmap --format .1%
```

**`fm analysis run NAME`** runs a saved analysis against the current model and prints the
results. `--plot out.png` also saves the chart as an image.

#### Apply a batch of changes

**`fm apply FILE`** applies a JSON batch of operations as one atomic change. It is the
right tool for several related edits, and for anything the single commands don't cover. The
format, with every kind of object and operation, is in the [agent
guide](agent-guide.md#changing-a-model). A small one:

```json
{
  "label": "Raise the tax rate",
  "ops": [
    {"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": 0.3}}
  ]
}
```

| Option | Meaning |
| --- | --- |
| `FILE` | The batch file, or `-` to read it from standard input. |
| `--dry-run` | **Preview only.** Shows what would change and how the key outputs move; saves nothing. |
| `--propose` | Queue it for review in a running `fm serve` session (see below). With no session it shows a preview instead and warns. |
| `--allow-errors` | Save even if validation errors appear. |

```bash
fm apply raise_tax.json --dry-run
```

```text
preview: Raise the tax rate
  changed  metric tax_rate
effect on outputs:
  equity_irr: 0.1735 → 0.1687
  moic: 2.23 → 2.18
  equity_irr_3y: 0.1904 → 0.1851
  tax_rate: 0.25 → 0.3
```

Run it again without `--dry-run` to save. The first line says `preview`, `proposed` or
`committed` so you can tell which happened. With `--json`, `data` also lists every definition
`before` and `after`, and any new errors.

### Create, pack and export

**`fm init PATH`** creates a new, empty model.

| Option | Meaning |
| --- | --- |
| `--name TEXT` | The model's name (default: the file's name). |
| `--axis NAME` | The name of the period axis (default `fy`). |
| `--years 2024-2030` | The axis values. |
| `--historical 2024-2025` | Which of them are actuals. |

```bash
fm init deal.epm --years 2024-2030 --historical 2024
```

**Always end the path with `.epm`.** Such a path is refused if it already exists. A path
without the extension has `.epm` added, and that check is skipped, so `fm init deal` replaces
an existing `deal.epm` without asking. An empty folder works as a path too.

**`fm pack FOLDER ARCHIVE`** zips a model folder, or one model JSON file, into a `.epm` file.
**`fm unpack ARCHIVE FOLDER`** extracts one into an empty folder. A `.epm` file is an
ordinary ZIP archive.

**`fm export FILE.xlsx`** writes the tables to an Excel workbook, one sheet per table. The
path must end in `.xlsx`. `--table NAME`, `-t NAME` picks tables (repeatable); without it
you get all of them. It is the same workbook as **Export** in the app: plain arithmetic
becomes formulas on numbers, everything else is a number, and the workbook doesn't
recalculate the model.

```bash
fm export atlas.xlsx -t income_statement -t returns
```

### Live sessions: undo and proposals

Each `fm` command is its own short session, so it has no history to undo. **`fm serve`**
keeps a session open, and with it come undo, redo and proposed changes. It is also how you
open the model in the local web app.

```bash
fm -m lbo serve --open
```

| Option | Meaning |
| --- | --- |
| `--port N` | The port (default `8765`; `0` picks a free one). |
| `--host ADDRESS` | The interface (default `127.0.0.1`, this computer only). |
| `--open` / `--no-open` | Open the app in your browser (default: don't). |
| `--no-auth` | Skip the session token. For development only. |
| `--frontend PATH` | The built app's folder, if it isn't in the usual place. |

`serve` prints the address and keeps running; stop it with Ctrl+C. The app needs to be built
once (`npm ci && npm run build` inside `frontend-local/`), unless you use `epm.exe`, which
has it built in. If you give `serve` a model JSON file, it first imports it into a `.epm`
file beside it, and changes are saved there.

While the session runs, **every other `fm` command for that model runs inside it**
(a lock file next to the model says where). So changes from the terminal, an AI agent and
the browser share one history, and show up in the app straight away. Three things to know:

- `serve`, `init`, `pack`, `unpack`, `export` and `--help` always run on your terminal's side.
- Files you name in other commands (`apply FILE`, `file add`, `source set --file`,
  `analysis run --plot`) are read, and written, **where the session was started**. Use full
  paths if your terminal is in another folder.
- If the session has gone away, the command quietly runs on its own instead.

| Command | What it does |
| --- | --- |
| `fm apply FILE --propose` | Queue a batch for review. It appears in the app's **Changes** panel with its diff and its effect; nothing is saved until someone commits it. The result carries the proposal's id. |
| `fm pending list` | The proposals waiting for review. |
| `fm pending show ID` | One proposal: what it changes and its effect. |
| `fm pending commit ID` | Save a proposal. It is saved as a new change with a new id. |
| `fm pending reject ID` | Throw a proposal away. |
| `fm history` | The changes saved in this session, oldest first. |
| `fm undo` | Undo the last saved change. |
| `fm redo` | Redo the change you just undid. |
| `fm rollback ID` | Undo everything saved **after** the change `ID`, which stays. Take the id from `fm history`. |

```text
$ fm apply raise_tax.json --propose
proposed: Raise the tax rate [40b9aea1]
...
$ fm pending commit 40b9aea1
committed: Raise the tax rate [76810533]
$ fm history
id        committed
--------  ---------------------
76810533  Raise the tax rate
```

Outside a session, `pending`, `history`, `undo`, `redo` and `rollback` fail with
`no_session`. On the hosted service the same ideas are **Versions** (see Undo, above).

### Recipes

**Build a small model from nothing:**

```bash
fm init deal.epm --years 2024-2030 --historical 2024
```

```bash
export EPM_MODEL=deal.epm
fm metric set revenue_growth --value 0.05 --unit % --folder Assumptions
fm metric set revenue --formula "prev(revenue, init=100) * (1 + revenue_growth)" --unit "USD m"
fm check set revenue_positive --expr "revenue > 0" --severity warning
fm table set income --rows "#Income statement,revenue"
fm settings set --key-outputs revenue
fm validate
```

**Try an idea without saving it,** then keep it:

```bash
fm run --set exit_multiple=8 -o equity_irr,moic
```

```bash
fm apply change.json --dry-run
```

```bash
fm apply change.json
```

**Let an agent suggest, and you decide.** With the model open in the app (`fm serve`), the
agent runs `fm apply change.json --propose`. You read the diff in the **Changes** panel and
commit or reject it there, or from the terminal with `fm pending commit ID`.

**Feed a script.** `--json` output is stable and easy to parse:

```bash
fm --json run -o moic | python -c "import sys, json; print(json.load(sys.stdin)['data']['values']['moic']['value'])"
```

### Common errors

| Code | What happened | Do this |
| --- | --- | --- |
| `no_model` | No model was named and none is in this folder. | Pass `-m PATH` or set `EPM_MODEL`. |
| `ambiguous_model` | Several `.epm` files in this folder. | Pass `-m PATH`. |
| `not_found` | No object has that name. | `fm list` to see the names; `--kind` if two kinds share one. |
| `invalid_input` | An option's value isn't in the expected form: `NAME=VALUE`, `start:stop:step`, `SOURCE:ITEM`. Also: two definitions at once, or nothing to set. | Read the message; see the option's table above. |
| `exists` | `fm init` was given a path that exists. | Choose another path. |
| `invalid_path` | `fm export` needs a path ending in `.xlsx`. | Rename the file. |
| `no_session` | The command needs a running `fm serve`. | Start one, or use **Versions** in the app. |
| `unknown_reference` | A formula, table, check or analysis names something that doesn't exist. Shown as `validation: ...`. | Use one of the suggested names, or create the metric first. |

For the rest of the codes (`circular_reference`, `unit_mismatch`, `check_failed`, ...) see
the table of diagnostics in the [agent guide](agent-guide.md#diagnostics).

---

## Stuck?

| Problem | Do this |
| --- | --- |
| The assistant can't see epm | Check the connector is switched on in the chat (Step 1, last point). |
| **Not saved: changed elsewhere** | Someone, or the assistant, saved while you were editing. Reload the page, redo your edit, save again. |
| Red problem count at the top | Click it. It lists what is wrong and where. |
| I broke something | **Versions** tab, then **Restore** an earlier version. |
| `fm` says `no_model`, or rejects `-m` | Pass `-m PATH` (or set `EPM_MODEL`) and put it **before** the command: `fm -m deal.epm list`. See [Command line](#command-line-fm). |
