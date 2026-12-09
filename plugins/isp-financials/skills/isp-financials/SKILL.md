---
name: isp-financials
description: "Create and populate an ISP financial reporting working copy in EPM Alpha from published accounts, calibrated to last year's ISP result when supplied. Use for ISP financials, populating the ISP template, or editing an ISP company working model."
---

# ISP Financials

An epm project is a model of **named metrics and formulas** over axes such as fiscal years.
You change it only with batches of operations sent to the epm MCP connector. Each saved
batch is a new version that the user sees in the web app and can roll back, so every change
you make is visible and reversible.

[reference.md](reference.md) lists every tool, operation, definition field, formula
function and diagnostic.

## ISP template workflow

Two modes: **pretraining** (calibrate to last year's ISP result, then fill the latest year with the same convention) and **back-up** (fill from the template's metric descriptions only).

### Rules for every run

- **Template.** The master is `ISP_finanicals_template_cash_flow_equity`, project `p_uswi41bhb0`. Always copy this one. `p_ir5a6xgj8l` is legacy: never copy, read or edit it.
- **Never edit the master.** `duplicate_project(project_id="p_uswi41bhb0", name="<company> financials")`, then use the returned ID for every change. If the user gives an existing working copy, check it is not `p_uswi41bhb0` and continue there.
- **Metric descriptions are the mapping rules.** Each holds the S&P Capital IQ definition and breakdown, or says none exists. Read them and the Notes table (`report_06_notes`) before entering anything.
- **Set up the copy:** axis years, reporting currency, units and standalone/consolidated perimeter, consistent across all statements.
- **SOURCE line, nothing else.** On each populated metric in the copy, replace the template's `SOURCE: report title; page; line label; Excel formula.` with one line per year:
  `SOURCE FY<year>: <report title>; p.<page>; "<line label>"; =<Excel formula>`
  The Excel formula shows the source amounts, e.g. `=1234.5+67.8-12.0`. For calculated metrics, use the formula of the upstream values. No links, entity, note numbers or narrative.
- **Per-period entries are Excel formulas.** Enter each input as a `value` per period, and write every year's value as its SOURCE line's Excel formula, as text:
  `{"2023": "=1234.5+67.8-12.0", "2024": "=1301.2+70.4"}`. A single amount is `"=1234.5"`; a unit change goes inside it, `"=(1234.5+67.8)/1000"`. Only numbers, `+ - * /` and brackets: no cell references or functions such as `SUM`. epm calculates with the result, the web app shows the formula as typed, and the Excel export writes the cell as that formula, carried in brackets into every arithmetic row that reads it.
- **Where it doesn't apply.** Calculated metrics stay `formula` metrics over other metrics, never numbers typed in. A not-disclosed input is the number `0`.
- **Every year in one `value`.** `update` replaces `value` whole, so when you change one year, send the other years' entries unchanged with it.
- **Not disclosed:** enter 0 and write `not disclosed` in place of the line label. Do not invent figures.

A populated input, for example (keep the template's own unit, folder and description, and
replace only its SOURCE line):

```json
{
  "label": "Revenue FY2023-FY2024 from the annual reports",
  "ops": [
    {"op": "update", "kind": "metric", "name": "revenue", "set": {"value": {"2023": "=1234.5+67.8-12.0", "2024": "=1301.2+70.4"}, "description": "<the template's description, with its SOURCE line replaced by:>\nSOURCE FY2023: Annual Report 2023; p.45; \"Revenue from contracts with customers\"; =1234.5+67.8-12.0\nSOURCE FY2024: Annual Report 2024; p.47; \"Revenue from contracts with customers\"; =1301.2+70.4"}}
  ]
}
```

### Choose the mode

- **Pretraining**: the user supplies last year's financials, the latest financials and last year's ISP result (Excel or screenshot).
- **Back-up**: no previous result is available.

### Pretraining

1. **Copy and set up** the template. Axis = [last year, latest year].
2. **First pass, last year.** Fill the last-year column from last year's financials, following the metric descriptions.
3. **Read the result.** Excel: read the cells with pandas/openpyxl. Screenshot: `Read` the image and transcribe every row. Map each result row to its report-table row.
4. **Compare** every row, rounded to the nearest integer in the result's units (ratios to the decimals the result shows). List the mismatches.
5. **Fix the copy until it matches.** Anything in the copy may change: remap or reclassify inputs, use the mapping rows, change formulas, add metrics or rows. Never touch the template. Commit each fix as a labelled batch and recompare.
6. **Gaps.** If a row still doesn't match after reasonable effort, add `GAP FY<year>: model <x> vs result <y>` to that metric's description and carry on.
7. **Record the convention.** On every metric whose mapping or formula changed, add `CONVENTION: <what is included/excluded, which source lines, any formula change>`. These lines are the analyst's convention for this company.
8. **Fill the latest year** from the latest financials, applying every CONVENTION line the same way (same lines, same reclassifications, same formulas), as per-period formula entries sent together with last year's.
9. **Keep last year at the matched figures**, even if the latest report restates the comparatives.
10. **Verify:** `validate`, the three reconciliations and the two roll-forward checks. Report the copy link, version, rows matched, GAP rows and CONVENTION lines.

If the user supplies last year's populated working copy as the result, its values and CONVENTION lines serve as the target and the convention.

### Back-up

1. **Copy and set up** the template; axis = the years the financials cover.
2. **Fill** every year from the financials, following the metric descriptions only.
3. **Verify** as in pretraining step 10 and report the copy link, version and any not-disclosed inputs.

## Before you start

- **The connector.** Use the user's **epm** connector (tools named `epm`: `search_projects`,
  `show`, `apply_batch`, ...). Don't hardcode or ask for an endpoint URL. If the epm tools
  aren't available, ask the user to connect or enable the epm connector, and stop there.
- **The project.** Every call needs its `project_id`. If the user gave a name instead, use
  `search_projects`; if several match, ask which one. The example, `example-lbo`, is
  read-only: offer `duplicate_project` and work on the copy.

## Workflow

1. **Read before you write.** `get_project` (note `current_version`), then whatever the
   change touches: `list_objects` to find names, `show` for definitions and values,
   `trace` for what depends on what, `show_table` for statements. Never guess a name: an
   unknown name fails with `unknown_reference` and suggestions.
2. **Note the starting point.** `validate` shows problems that were already there, so you
   neither blame them on your change nor leave yours behind.
3. **Write one batch per logical change**, with a `label` the user will recognise in the
   version list ("Base rate up 100bp", not "update").
4. **Preview it**: `apply_batch(project_id, ops, mode="dry_run", label=...)`. Read `errors`
   and `new_errors`; fix and preview again until `ok` is true. Then tell the user what
   changes (`changes`) and how the key outputs move (`impact.outputs`, before → after).
5. **Commit when the user wants the change**: the same call with `mode="commit"` and
   `expected_version` set to the `current_version` you read. If it fails with
   `version_conflict`, someone saved in between: read again, re-preview, and say so. If the
   user only asked "what if", don't commit: use `run` with `overrides`, or `sweep`.
6. **Verify**: `validate`, then `show` or `run` the outputs the user cares about. Report
   the new version number.

## Making changes

- **Change a value or formula:** `update` with only the fields that change.
- **Switch how a metric is defined:** a metric has exactly one of `value`, `input` or
  `formula`, and `update` merges, so clear the old one in the same `set`
  (`{"value": null, "formula": "..."}`).
- **Add an input:** create a `value` metric with a `unit`, `folder` and, where useful, a
  `description`, then refer to it by name. Never put a new bare number in a formula.
- **Rename:** use `rename`; every formula, table, check, analysis and circularity is
  updated. Don't delete and recreate.
- **Delete:** `trace` the object `downstream` first. A delete fails while anything uses
  it, which is a safeguard, not something to work around.
- **Keep the model's style:** its units, folder names and naming pattern.
- **Checks:** fix the model, not the check. Loosen a tolerance only if that is the actual
  fix, and say so.
- **Same-period loops:** `circular_reference` lists the loop's members. Use `prev()` if the
  loop should cross periods; otherwise add the members to a circularity.

## Scenarios without saving

- `run(project_id, overrides={"exit_multiple": 8}, outputs=["equity_irr", "moic"])`
  evaluates a what-if; the model doesn't change.
- `sweep(project_id, inputs={"interest_rate": [0.04, 0.05, 0.06]}, outputs=["equity_irr"])`
  runs a grid of scenarios. A series output needs a period: `tlb_close@2029`.
- To keep a sensitivity, save it as an analysis (below), then
  `run_analysis(project_id, name, save=True, plot=True)`; the results and chart become
  downloadable outputs (`list_outputs`).

## Undo and roll back

- `undo(project_id)` goes back one change; calling it again keeps going back.
- `rollback(project_id, version)` restores any version from `list_versions`.
- Both save the restored state as a new version, so they can be undone too. Use them when
  the user asks, or to reverse your own committed mistake, and say what you did.

## Examples on a copy of the sample LBO

Each block is one `apply_batch` call (its `label` and `ops`).

A changed assumption. The preview shows the equity IRR moving from 17.3% to 17.0%:

```json
{
  "label": "Base rate up 100bp",
  "ops": [
    {"op": "update", "kind": "metric", "name": "interest_rate", "set": {"value": 0.05}}
  ]
}
```

A new assumption, wired into an existing formula:

```json
{
  "label": "Add a management fee",
  "ops": [
    {"op": "create", "kind": "metric", "name": "management_fee_rate", "def": {"value": 0.01, "unit": "%", "folder": "Assumptions/Operations", "description": "Sponsor management fee, share of revenue"}},
    {"op": "create", "kind": "metric", "name": "management_fee", "def": {"formula": "revenue * management_fee_rate * is_forecast()", "unit": "USD m", "folder": "Income statement"}},
    {"op": "update", "kind": "metric", "name": "sga", "set": {"formula": "revenue * sga_pct_revenue + management_fee"}}
  ]
}
```

A value turned into a formula: clear `value` in the same update:

```json
{
  "label": "Split the tax rate into federal and state",
  "ops": [
    {"op": "create", "kind": "metric", "name": "federal_tax_rate", "def": {"value": 0.21, "unit": "%", "folder": "Assumptions/Operations"}},
    {"op": "create", "kind": "metric", "name": "state_tax_rate", "def": {"value": 0.04, "unit": "%", "folder": "Assumptions/Operations"}},
    {"op": "update", "kind": "metric", "name": "tax_rate", "set": {"value": null, "formula": "federal_tax_rate + state_tax_rate"}}
  ]
}
```

A clearer name, with every reference updated:

```json
{
  "label": "Spell out working capital days",
  "ops": [
    {"op": "rename", "kind": "metric", "name": "dso", "to": "receivable_days"},
    {"op": "update", "kind": "metric", "name": "receivable_days", "set": {"unit": "days", "description": "Receivables as days of revenue"}}
  ]
}
```

A sensitivity to keep, and a check:

```json
{
  "label": "Tax rate sensitivity",
  "ops": [
    {"op": "create", "kind": "analysis", "name": "tax_sensitivity", "def": {"inputs": [{"metric": "tax_rate", "range": {"start": 0.2, "stop": 0.3, "step": 0.025}}], "outputs": ["equity_irr", "moic"], "plot": {"kind": "line", "x": "tax_rate", "y": ["equity_irr"], "format": ".1%"}}},
    {"op": "create", "kind": "check", "name": "leverage_below_seven", "def": {"expr": "leverage <= 7", "severity": "warning", "description": "Total debt stays below 7x EBITDA"}}
  ]
}
```