import { expect, type Page, test } from "@playwright/test";

// One server and one model for the whole file, so the tests run in order and each leaves
// the model as it found it.
test.describe.configure({ mode: "serial" });

/** A model with tables opens on the first of them. */
async function openApp(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("table-editor")).toBeVisible();
}

async function openGraph(page: Page) {
  await page.getByTestId("tab-graph").click();
  const node = page.locator('[data-testid="graph"] .react-flow__node').first();
  await expect(node).toBeVisible();
  // the graph zooms to fit once it is laid out: wait until it has stopped moving
  let last = "";
  await expect
    .poll(
      async () => {
        const box = JSON.stringify(await node.boundingBox());
        const still = box === last;
        last = box;
        return still;
      },
      { intervals: [200] },
    )
    .toBe(true);
}

/** A point of the graph's canvas with no node or edge on it. */
async function blankPoint(page: Page) {
  const point = await page.evaluate(() => {
    const pane = document.querySelector('[data-testid="graph"] .react-flow__pane')!;
    const box = pane.getBoundingClientRect();
    for (let fx = 0.95; fx > 0; fx -= 0.1) {
      for (let fy = 0.95; fy > 0; fy -= 0.1) {
        const [x, y] = [box.left + box.width * fx, box.top + box.height * fy];
        if (document.elementFromPoint(x, y) === pane) return { x, y };
      }
    }
    return null;
  });
  expect(point).not.toBeNull();
  return point!;
}

async function openFromExplorer(page: Page, id: string, search?: string) {
  if (search) await page.getByTestId("explorer-search").fill(search);
  await page.getByTestId(`explorer-${id}`).click();
}

/** Type into the Monaco editor inside ``testId``, replacing what it holds. */
async function typeInEditor(page: Page, testId: string, text: string) {
  await page.locator(`[data-testid="${testId}"] .monaco-editor`).click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.type(text);
}

test("opens on the first table with checks passing, and the graph one tab over", async ({ page }) => {
  await openApp(page);
  await expect(page.getByTestId("tab-table:sources_and_uses")).toHaveClass(/active/);
  await expect(page.getByTestId("checks-pill")).toHaveText("4 checks passing");
  await expect(page.getByTestId("problems-pill")).toHaveText("0 errors · 0 warnings");

  const sections = await page
    .locator('[data-testid^="explorer-section-"]')
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-testid")!.replace("explorer-section-", "")));
  expect(sections.slice(0, 5)).toEqual(["tables", "analyses", "checks", "inputs", "metrics"]);
  // tables, analyses and checks start open; inputs and calculations start closed
  await expect(page.getByTestId("explorer-table:income_statement")).toBeVisible();
  await expect(page.getByTestId("explorer-analysis:entry_exit_irr")).toBeVisible();
  await expect(page.getByTestId("explorer-check:sources_equal_uses")).toBeVisible();
  await expect(page.getByTestId("explorer-metric:tax_rate")).toBeHidden();
  await expect(page.getByTestId("explorer-metric:ebit")).toBeHidden();
  await page.getByTestId("explorer-section-metrics").click();
  await expect(page.getByTestId("explorer-metric:ebit")).toBeVisible();

  await openGraph(page);
  await expect(page.getByTestId("tab-graph")).toHaveClass(/active/);
  await expect(page.getByTestId("tab-table:sources_and_uses")).toBeVisible();
});

test("edits an input with a preview of its effect, then undoes it", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("metric-editor")).toBeVisible();
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");

  await page.getByTestId("metric-value").fill("0.3");
  await page.getByTestId("preview").click();
  const impact = page.getByTestId("impact");
  await expect(impact).toContainText("equity_irr");
  await expect(impact).toContainText("17.3%");
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%"); // nothing saved yet

  await page.getByTestId("save").click();
  await expect(page.getByTestId("inspector-value")).toHaveText("30.0%");
  await expect(page.getByTestId("metric-value")).toHaveValue("0.3");

  await page.getByTestId("undo").click();
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
  await expect(page.getByTestId("metric-value")).toHaveValue("0.25");
});

test("takes a spreadsheet formula as a per-period value", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "metric:revenue_growth", "revenue_growth");
  const cell = page.getByTestId("metric-period-2025");
  await expect(cell).toHaveValue("0.08");

  await cell.fill("=0.05+");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("editor-errors")).toContainText("2025");

  await cell.fill("=0.05+0.04");
  await expect(page.getByTestId("metric-period-result-2025")).toHaveText("= 0.09");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("editor-errors")).toBeHidden();
  // kept as typed, so the Excel export writes it back as a formula
  await expect(cell).toHaveValue("=0.05+0.04");
  await expect(page.getByTestId("metric-period-result-2025")).toHaveText("= 0.09");

  await page.getByTestId("undo").click();
  await expect(cell).toHaveValue("0.08");
});

test("creates a metric, rejects an invalid formula, then deletes it", async ({ page }) => {
  await openApp(page);
  page.once("dialog", (dialog) => dialog.accept("revenue_doubled"));
  await page.getByTestId("explorer-new").selectOption("metric");
  await expect(page.getByTestId("tab-metric:revenue_doubled")).toBeVisible();

  await typeInEditor(page, "metric-formula", "revenue */ 2");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("editor-errors")).toBeVisible();

  await typeInEditor(page, "metric-formula", "revenue * 2");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("editor-errors")).toBeHidden();
  await expect(page.getByTestId("inspector-value")).toHaveText("2,809.0");

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByTestId("delete").click();
  await expect(page.getByTestId("tab-metric:revenue_doubled")).toBeHidden();
  await page.getByTestId("explorer-search").fill("revenue_doubled");
  await expect(page.getByTestId("explorer-metric:revenue_doubled")).toBeHidden();
});

test("runs fm commands in the terminal", async ({ page }) => {
  await openApp(page);
  await page.getByTestId("bottom-terminal").click();
  const terminal = page.getByTestId("terminal");
  await terminal.click();
  await page.keyboard.type("show equity_irr");
  await page.keyboard.press("Enter");
  await expect(terminal).toContainText("irr(equity_cash_flows)");
});

test("reviews and commits an agent's proposal", async ({ page, request }) => {
  await openApp(page);
  const token = await page.locator('meta[name="epm-token"]').getAttribute("content");
  const response = await request.post("/api/batches", {
    headers: { "X-EPM-Token": token ?? "" },
    data: {
      label: "lower the tax rate",
      mode: "propose",
      ops: [{ op: "update", kind: "metric", name: "tax_rate", set: { value: 0.2 } }],
    },
  });
  expect(response.ok()).toBe(true);

  await page.getByTestId("bottom-changes").click();
  const proposal = page.locator('[data-testid^="pending-"]');
  await expect(proposal).toContainText("lower the tax rate");
  await proposal.click();
  await expect(page.getByTestId("impact")).toContainText("equity_irr");
  await page.getByTestId("commit-pending").click();
  await expect(proposal).toBeHidden();

  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("inspector-value")).toHaveText("20.0%");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
});

test("runs an analysis and charts it", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "analysis:entry_exit_irr");
  await page.keyboard.press("ControlOrMeta+Enter"); // the Run shortcut
  await expect(page.getByTestId("chart")).toBeVisible();
  await expect(page.locator('[data-testid="analysis-results"] tbody tr')).toHaveCount(25);
});

test("shows tables and the raw model files", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "table:income_statement");
  await expect(page.getByTestId("table-editor")).toContainText("net_income");

  await openFromExplorer(page, "file:model.json");
  await expect(page.getByTestId("file-model.json")).toContainText("Project Atlas LBO");
});

test("saves a new analysis built in the form", async ({ page }) => {
  await openApp(page);
  page.once("dialog", (dialog) => dialog.accept("tax_check"));
  await page.getByTestId("explorer-new").selectOption("analysis");
  const editor = page.getByTestId("analysis-editor");
  await editor.getByRole("button", { name: "Add input" }).click();
  await editor.locator("select").filter({ hasText: "metric…" }).selectOption("tax_rate");
  await editor.getByPlaceholder("0.04, 0.06, 0.08").fill("0.2, 0.3");
  await editor.locator("select").filter({ hasText: "add output…" }).selectOption("equity_irr");
  await expect(page.getByTestId("action-status")).toHaveText("Unsaved changes");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("action-status")).toHaveText("No unsaved changes");
  await expect(page.getByTestId("editor-errors")).toBeHidden();

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByTestId("delete").click();
  await expect(page.getByTestId("tab-analysis:tax_check")).toBeHidden();
});

test("the inspector follows the active tab", async ({ page }) => {
  await openApp(page);
  const heading = page.locator('[data-testid="inspector"] h2');
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await openFromExplorer(page, "table:income_statement", "income_statement");
  await expect(heading).toHaveText("income_statement");
  await page.getByTestId("tab-metric:tax_rate").click();
  await expect(heading).toHaveText("tax_rate");
  await page.getByTestId("tab-table:income_statement").click();
  await expect(heading).toHaveText("income_statement");
});

test("edits a definition as JSON and saves it with the keyboard", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await openApp(page);
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await page.getByTestId("view-json").click();
  await expect(page.getByTestId("definition-json")).toContainText('"value": 0.25');
  await page.locator('[data-testid="definition-json"] .monaco-editor').click();
  await page.keyboard.press("ControlOrMeta+A");
  // pasted, not typed: Monaco would auto-close the brackets and quotes as they are typed
  const json = '{"unit": "%", "folder": "Assumptions/Operations", "value": 0.3}';
  await page.evaluate((text) => navigator.clipboard.writeText(text), json);
  await page.keyboard.press("ControlOrMeta+V");
  // the clipboard paste lands asynchronously; save once it has
  await expect(page.getByTestId("action-status")).toHaveText("Unsaved changes");
  await page.keyboard.press("ControlOrMeta+S");
  await expect(page.getByTestId("inspector-value")).toHaveText("30.0%");
  await expect(page.getByTestId("action-status")).toHaveText("No unsaved changes");

  await page.getByTestId("view-form").click();
  await expect(page.getByTestId("metric-value")).toHaveValue("0.3");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
});

test("drags graph nodes, and resets the layout", async ({ page }) => {
  await openApp(page);
  await openGraph(page);
  await expect(page.locator(".react-flow__minimap")).toHaveCount(0);
  const node = page.locator('[data-testid="graph"] .react-flow__node').first();
  // where the layout puts it, in graph coordinates, whatever the zoom and pan
  const laidOut = await node.evaluate((el) => (el as HTMLElement).style.transform);
  const before = (await node.boundingBox())!;
  await page.mouse.move(before.x + before.width / 2, before.y + before.height / 2);
  await page.mouse.down();
  await page.mouse.move(before.x + before.width / 2 + 120, before.y + before.height / 2 + 90, { steps: 8 });
  await page.mouse.up();
  const after = (await node.boundingBox())!;
  expect(after.x - before.x).toBeGreaterThan(60);
  await expect(page.getByTestId("reset-layout")).toBeEnabled();

  await page.getByTestId("reset-layout").click();
  await expect.poll(() => node.evaluate((el) => (el as HTMLElement).style.transform)).toBe(laidOut);
  await expect(page.getByTestId("reset-layout")).toBeDisabled();
});

test("links a calculated metric to what it is calculated from and to what uses it", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "metric:cogs", "cogs");
  // one step each way: cogs reads revenue, which reads revenue_growth, and that is not listed
  const from = page.getByTestId("calculated-from");
  await expect(from).toHaveText(/^Calculated from\s*revenue\s*gross_margin$/);
  await expect(page.getByTestId("used-by")).toHaveText(/^Used by\s*gross_profit\s*inventory\s*payables$/);

  await from.getByText("revenue", { exact: true }).click();
  await expect(page.getByTestId("tab-metric:revenue")).toHaveClass(/active/);
  await expect(page.getByTestId("calculated-from")).toContainText("revenue_growth");
  await expect(page.getByTestId("used-by")).toContainText("cogs");

  // an input is calculated from nothing, so it only says what uses it
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("used-by")).toContainText("taxes");
  await expect(page.getByTestId("calculated-from")).toBeHidden();
});

test("breaks a calculated value down when its cell is hovered", async ({ page }) => {
  await openApp(page);
  await openFromExplorer(page, "table:income_statement");
  const cell = (metric: string, column: number) =>
    page.locator('[data-testid="table-editor"] table.grid tbody tr').filter({ hasText: metric }).first().locator("td").nth(column);
  const card = page.getByTestId("breakdown");

  await cell("gross_profit", 4).hover(); // 2025, the first forecast year
  await expect(card).toContainText("revenue - cogs");
  await expect(card.locator(".b-lines")).toHaveText(/revenue\s*1,080\.0\s*−\s*cogs\s*626\.40\s*=\s*gross_profit\s*453\.60/);
  await expect(card).toContainText("Plain arithmetic: exported to Excel as a formula.");

  // a recurrence is not arithmetic on the same period, so it lists what it read instead
  await cell("revenue", 4).hover();
  await expect(card).toContainText("previous period");
  await expect(card).toContainText("Exported to Excel as a number: uses prev().");
  // history is read from a source, whatever the formula says
  await cell("revenue", 1).hover();
  await expect(card).toContainText("A reported value");

  // the lines of a card open the metrics they name
  await cell("gross_profit", 4).hover();
  await expect(card).toContainText("revenue - cogs");
  await card.getByRole("button", { name: "cogs" }).click();
  await expect(page.getByTestId("tab-metric:cogs")).toHaveClass(/active/);
  await expect(card).toBeHidden();
});

test("highlights the chain through a metric in the graph, and opens it on a second click", async ({ page }) => {
  await openApp(page);
  await openGraph(page);
  await page.getByTestId("group-income_statement").dblclick(); // expand one folder; the rest stay collapsed
  const node = page.getByTestId("node-ebit");
  await expect(node).toBeVisible();

  await node.click();
  await expect(page.getByTestId("chain-pill")).toContainText("ebit");
  await expect(page.getByTestId("tab-graph")).toHaveClass(/active/); // highlighted, not opened
  await expect(node).toHaveClass(/focus/);
  // the whole chain, not just the neighbours: revenue is three steps up, net_income three down
  await expect(page.getByTestId("node-revenue")).toHaveClass(/chain/);
  await expect(page.getByTestId("node-ebitda")).toHaveClass(/chain/);
  await expect(page.getByTestId("node-net_income")).toHaveClass(/chain/);
  // a collapsed folder that holds part of the chain lights up without opening
  await expect(page.getByTestId("group-cash_flow")).toHaveClass(/chain/);
  await expect(page.getByTestId("group-cash_flow")).toBeVisible();
  await expect(page.locator('[data-testid="graph"] .faded').first()).toBeVisible();

  // a click on the empty canvas clears it
  const blank = await blankPoint(page);
  await page.mouse.click(blank.x, blank.y);
  await expect(page.getByTestId("chain-pill")).toBeHidden();
  await expect(page.locator('[data-testid="graph"] .chain')).toHaveCount(0);
  await expect(page.locator('[data-testid="graph"] .faded')).toHaveCount(0);

  // the second click on a highlighted metric opens it, and the highlight is kept
  await node.click();
  await expect(page.getByTestId("chain-pill")).toContainText("ebit");
  await node.click();
  await expect(page.getByTestId("tab-metric:ebit")).toHaveClass(/active/);
  await expect(page.getByTestId("metric-editor")).toBeVisible();
  await page.getByTestId("tab-graph").click();
  await expect(page.getByTestId("node-ebit")).toHaveClass(/focus/);
  await page.getByTestId("clear-chain").click();
  await expect(page.getByTestId("chain-pill")).toBeHidden();
});

test("exports the tables to Excel, or the whole model as an archive", async ({ page }) => {
  await openApp(page);
  await page.getByTestId("export").click();
  let download = page.waitForEvent("download");
  await page.getByTestId("export-xlsx").click();
  expect((await download).suggestedFilename()).toBe("lbo.xlsx");
  await expect(page.getByTestId("export-xlsx")).toBeHidden(); // the menu closes

  await page.getByTestId("export").click();
  download = page.waitForEvent("download");
  await page.getByTestId("export-epm").click();
  expect((await download).suggestedFilename()).toBe("lbo.epm");

  // one table on its own
  await expect(page.getByTestId("export-table")).toHaveAttribute("href", /format=xlsx&table=sources_and_uses/);
  download = page.waitForEvent("download");
  await page.getByTestId("export-table").click();
  expect((await download).suggestedFilename()).toBe("lbo.xlsx");
});

test("adds a data file, a model's JSON and a functions script, each of which can be undone", async ({ page }) => {
  await openApp(page);
  const upload = page.getByTestId("upload-any");

  await upload.setInputFiles("e2e/fixtures/budget.csv");
  await expect(page.getByTestId("explorer-file:inputs/budget.csv")).toBeVisible();
  await expect(page.getByTestId("undo")).toHaveAttribute("title", "upload inputs/budget.csv");

  // a model's JSON replaces the definitions, name included; files and functions stay
  page.once("dialog", (dialog) => dialog.accept());
  await upload.setInputFiles("e2e/fixtures/any_file_name.json");
  await expect(page.getByTestId("explorer-table:budget")).toBeVisible();
  await expect(page.getByTestId("explorer-table:income_statement")).toBeHidden();
  await expect(page.locator(".topbar .title")).toHaveText("Budget");
  await expect(page.getByTestId("explorer-function:amortization_schedule")).toBeVisible();
  // the tab of a table that is gone closes, and the new definitions open on their first table
  await expect(page.getByTestId("tab-table:sources_and_uses")).toBeHidden();
  await expect(page.getByTestId("tab-table:budget")).toHaveClass(/active/);

  page.once("dialog", (dialog) => dialog.accept());
  await upload.setInputFiles("e2e/fixtures/schedules.py");
  await expect(page.getByTestId("explorer-function:twice")).toBeVisible();
  await expect(page.getByTestId("explorer-function:amortization_schedule")).toBeHidden();
  await expect(page.getByTestId("problems-pill")).toHaveText("0 errors · 0 warnings");

  // each upload is one step of the history, and undoing them leaves the model as it was
  for (const gone of ["explorer-function:twice", "explorer-table:budget", "explorer-file:inputs/budget.csv"]) {
    await page.getByTestId("undo").click();
    await expect(page.getByTestId(gone)).toBeHidden();
  }
  await expect(page.locator(".topbar .title")).toHaveText("Project Atlas LBO");
  await expect(page.getByTestId("explorer-table:income_statement")).toBeVisible();
  await expect(page.getByTestId("explorer-function:amortization_schedule")).toBeVisible();
  await expect(page.getByTestId("checks-pill")).toHaveText("4 checks passing");
  await expect(page.getByTestId("problems-pill")).toHaveText("0 errors · 0 warnings");
});

test("opens another model without restarting, and comes back to the first from Recent", async ({ page }) => {
  await openApp(page);
  await page.getByTestId("open-model").click();
  const dialog = page.getByTestId("open-dialog");
  await expect(dialog).toBeVisible();
  // it lists the folder the open model is in: the model beside it is there
  await expect(dialog.getByTestId("open-folder-lbo")).toBeVisible();

  // a path that is not a model says so, and the dialog stays open
  await dialog.getByTestId("open-path").fill("no/such/model.json");
  await dialog.getByTestId("open-submit").click();
  await expect(dialog.getByTestId("open-error")).toContainText("does not exist");

  await dialog.getByTestId("open-folder-budget").click();
  await expect(dialog).toBeHidden();
  await expect(page.locator(".topbar .title")).toHaveText("Budget");
  await expect(page.locator(".topbar .path")).toHaveText(/budget$/);
  await expect(page.getByTestId("tab-table:budget")).toHaveClass(/active/);
  await expect(page.getByTestId("tab-table:sources_and_uses")).toBeHidden();
  await expect(page.getByTestId("explorer-table:income_statement")).toBeHidden();
  await expect(page.getByTestId("undo")).toBeDisabled();

  // the model opened before is in Recent
  await page.getByTestId("open-model").click();
  await dialog.getByTestId("open-recent").getByText("Project Atlas LBO").click();
  await expect(page.locator(".topbar .title")).toHaveText("Project Atlas LBO");
  await expect(page.getByTestId("tab-table:sources_and_uses")).toHaveClass(/active/);
  await expect(page.getByTestId("checks-pill")).toHaveText("4 checks passing");
});
