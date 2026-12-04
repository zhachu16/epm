import { expect, type APIRequestContext, type Page, test } from "@playwright/test";

// One in-memory service for the whole file; each test works on its own copy of the example.
test.describe.configure({ mode: "serial" });

const TAX = (value: number) => ({ op: "update", kind: "metric", name: "tax_rate", set: { value } });

async function copyExample(request: APIRequestContext, name: string): Promise<string> {
  const response = await request.post("/api/projects", { data: { name, from: "example-lbo" } });
  expect(response.ok()).toBe(true);
  return (await response.json()).id;
}

/** A project with tables opens on the first of them. */
async function openProject(page: Page, id: string) {
  await page.goto(`/p/${id}`);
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

test("lists the example and opens it read-only", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("project-example-lbo")).toBeVisible();
  await page.getByTestId("project-example-lbo").getByRole("link").click();
  await expect(page.getByTestId("table-editor")).toBeVisible();
  await expect(page.getByTestId("checks-pill")).toHaveText("4 checks passing");
  await expect(page.getByTestId("make-copy")).toBeVisible();
  await expect(page.getByTestId("explorer-new")).toBeHidden();

  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await page.getByTestId("metric-value").fill("0.3");
  await expect(page.getByTestId("save")).toBeDisabled();
  await page.getByTestId("preview").click(); // previews still work
  await expect(page.getByTestId("impact")).toContainText("equity_irr");
});

test("copies the example, edits an assumption, and undoes it", async ({ page }) => {
  await page.goto("/");
  page.once("dialog", (dialog) => dialog.accept("Atlas"));
  await page.getByTestId("copy-example-lbo").click();
  await expect(page).toHaveURL(/\/p\/p_/);
  await expect(page.getByTestId("project-name")).toHaveText("Atlas");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v1");

  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
  await page.getByTestId("metric-value").fill("0.3");
  await expect(page.getByTestId("save-status")).toHaveText("Unsaved edits · v1");
  await page.getByTestId("preview").click();
  await expect(page.getByTestId("impact")).toContainText("17.3%");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
  await expect(page.getByTestId("inspector-value")).toHaveText("30.0%");

  await page.getByTestId("bottom-versions").click();
  await expect(page.getByTestId("version-2")).toContainText("upsert metric 'tax_rate'");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v3");
  await expect(page.getByTestId("version-3")).toContainText("(from v1)");
});

test("shows an earlier version read-only and restores it", async ({ page, request }) => {
  const id = await copyExample(request, "Versions");
  await request.post(`/api/projects/${id}/batches`, { data: { ops: [TAX(0.3)] } });
  await openProject(page, id);
  await page.getByTestId("bottom-versions").click();
  await page.getByTestId("view-1").click();
  await expect(page.getByTestId("viewing-version")).toContainText("viewing v1");
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
  await expect(page.getByTestId("rename")).toBeHidden();

  await page.getByTestId("restore-1").click();
  await expect(page.getByTestId("viewing-version")).toBeHidden();
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v3");
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
});

test("picks up changes saved elsewhere, such as by an agent", async ({ page, request }) => {
  const id = await copyExample(request, "Shared");
  await openProject(page, id);
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await expect(page.getByTestId("inspector-value")).toHaveText("25.0%");
  const response = await request.post(`/api/projects/${id}/batches`, { data: { ops: [TAX(0.2)], label: "from an agent" } });
  expect(response.ok()).toBe(true);
  await expect(page.getByTestId("inspector-value")).toHaveText("20.0%", { timeout: 15_000 });
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
});

test("refuses a save that would overwrite a newer version", async ({ page, request }) => {
  const id = await copyExample(request, "Conflict");
  await openProject(page, id);
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await page.getByTestId("metric-value").fill("0.3"); // unsaved, so the newer version waits
  await request.post(`/api/projects/${id}/batches`, { data: { ops: [TAX(0.2)] } });
  await expect(page.getByTestId("outside-changes")).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("save").click();
  await expect(page.getByTestId("editor-errors")).toContainText("saved since version 1");
  await expect(page.getByTestId("save-status")).toContainText("changed elsewhere");
});

test("saves analysis results and its chart as outputs", async ({ page, request }) => {
  const id = await copyExample(request, "Outputs");
  await openProject(page, id);
  await openFromExplorer(page, "analysis:entry_exit_irr");
  await page.getByTestId("save-results").click();
  await expect(page.getByTestId("chart")).toBeVisible();
  await expect(page.getByTestId("outputs")).toContainText("entry_exit_irr.png");
  await expect(page.getByTestId("outputs")).toContainText("entry_exit_irr.csv");
  const download = page.waitForEvent("download");
  await page.getByTestId("output-entry_exit_irr.csv").click();
  expect((await download).suggestedFilename()).toBe("entry_exit_irr.csv");
});

test("uploads an input file and exports and imports projects", async ({ page, request }) => {
  const id = await copyExample(request, "Files");
  await openProject(page, id);
  await page.getByTestId("bottom-files").click();
  await page.getByTestId("upload-input").setInputFiles("e2e/fixtures/budget.csv");
  await expect(page.getByTestId("files")).toContainText("inputs/budget.csv");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");

  const exported = await request.get(`/api/projects/${id}/export`);
  await page.goto("/");
  await page.getByTestId("import-input").setInputFiles({ name: "files-copy.epm", mimeType: "application/zip", buffer: await exported.body() });
  await expect(page).toHaveURL(/\/p\/p_/);
  await expect(page.getByTestId("project-name")).toHaveText("files-copy");
  await page.getByTestId("bottom-files").click();
  await expect(page.getByTestId("files")).toContainText("inputs/budget.csv");
});

test("searches, renames and deletes projects", async ({ page, request }) => {
  const id = await copyExample(request, "Searchable");
  await page.goto("/");
  await page.getByTestId("project-search").fill("searchable");
  await expect(page.getByTestId(`project-${id}`)).toBeVisible();
  await expect(page.getByTestId("project-example-lbo")).toBeHidden();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByTestId(`delete-${id}`).click();
  await expect(page.getByTestId(`project-${id}`)).toBeHidden();
});

test("shows the docs", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByTestId("docs")).toContainText("Getting started");
  await page.getByRole("link", { name: "agent guide" }).first().click();
  await expect(page).toHaveURL(/\/docs\/agent-guide$/);
  await expect(page.getByTestId("docs")).toContainText("Ground rules");
  await page.goto("/docs/agent-guide#diagnostics");
  await expect(page.locator("#diagnostics")).toBeVisible();
});

test("saves a new analysis built in the form", async ({ page, request }) => {
  const id = await copyExample(request, "New analysis");
  await openProject(page, id);
  page.once("dialog", (dialog) => dialog.accept("tax_check"));
  await page.getByTestId("explorer-new").selectOption("analysis");
  const editor = page.getByTestId("analysis-editor");
  await editor.getByRole("button", { name: "Add input" }).click();
  await editor.locator("select").filter({ hasText: "metric…" }).selectOption("tax_rate");
  await editor.getByPlaceholder("0.04, 0.06, 0.08").fill("0.2, 0.3");
  await editor.locator("select").filter({ hasText: "add output…" }).selectOption("equity_irr");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
  await expect(page.getByTestId("editor-errors")).toBeHidden();
  await page.keyboard.press("ControlOrMeta+Enter"); // the Run shortcut
  await expect(page.locator('[data-testid="analysis-results"] tbody tr')).toHaveCount(2);
});

test("the inspector follows the active tab", async ({ page, request }) => {
  const id = await copyExample(request, "Tabs");
  await openProject(page, id);
  const heading = page.locator('[data-testid="inspector"] h2');
  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await openFromExplorer(page, "table:income_statement", "income_statement");
  await expect(heading).toHaveText("income_statement");
  await page.getByTestId("tab-metric:tax_rate").click();
  await expect(heading).toHaveText("tax_rate");
});

test("edits a definition as JSON and saves it with the keyboard", async ({ page, request, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const id = await copyExample(request, "JSON");
  await openProject(page, id);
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
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
  await expect(page.getByTestId("inspector-value")).toHaveText("30.0%");
  await page.getByTestId("view-form").click();
  await expect(page.getByTestId("metric-value")).toHaveValue("0.3");
});

test("drags graph nodes, and resets the layout", async ({ page, request }) => {
  const id = await copyExample(request, "Graph");
  await openProject(page, id);
  await openGraph(page);
  await expect(page.locator(".react-flow__minimap")).toHaveCount(0);
  const node = page.locator('[data-testid="graph"] .react-flow__node').first();
  const laidOut = await node.evaluate((el) => (el as HTMLElement).style.transform);
  const before = (await node.boundingBox())!;
  await page.mouse.move(before.x + before.width / 2, before.y + before.height / 2);
  await page.mouse.down();
  await page.mouse.move(before.x + before.width / 2 + 120, before.y + before.height / 2 + 90, { steps: 8 });
  await page.mouse.up();
  expect((await node.boundingBox())!.x - before.x).toBeGreaterThan(60);
  await page.getByTestId("reset-layout").click();
  await expect.poll(() => node.evaluate((el) => (el as HTMLElement).style.transform)).toBe(laidOut);
});

test("renaming a project saves a version, and editing carries on without a conflict", async ({ page, request }) => {
  const id = await copyExample(request, "Before");
  await openProject(page, id);
  page.once("dialog", (dialog) => dialog.accept("After"));
  await page.getByTestId("project-name").click();
  await expect(page.getByTestId("project-name")).toHaveText("After");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
  await page.getByTestId("bottom-versions").click();
  await expect(page.getByTestId("version-2")).toContainText("rename to After");

  await openFromExplorer(page, "metric:tax_rate", "tax_rate");
  await page.getByTestId("metric-value").fill("0.3");
  await page.getByTestId("save").click();
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v3");
  await expect(page.getByTestId("editor-errors")).toBeHidden();
});

test("renaming the model in its settings renames the project", async ({ page, request, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const id = await copyExample(request, "Settings");
  await openProject(page, id);
  await openFromExplorer(page, "file:settings", "settings");
  await expect(page.getByTestId("definition-json")).toContainText('"name": "Settings"');
  await page.locator('[data-testid="definition-json"] .monaco-editor').click();
  await page.keyboard.press("ControlOrMeta+A");
  const json = '{"name": "Renamed in settings", "currency": "USD", "default_axis": "fy", "key_outputs": ["equity_irr", "moic", "equity_irr_3y"]}';
  await page.evaluate((text) => navigator.clipboard.writeText(text), json);
  await page.keyboard.press("ControlOrMeta+V");
  await expect(page.getByTestId("action-status")).toHaveText("Unsaved changes");
  await page.keyboard.press("ControlOrMeta+S");
  await expect(page.getByTestId("project-name")).toHaveText("Renamed in settings");
  const project = await (await request.get(`/api/projects/${id}`)).json();
  expect(project.name).toBe("Renamed in settings");
});

test("opens on the first table, with what is read most at the top of the explorer", async ({ page }) => {
  await openProject(page, "example-lbo");
  await expect(page.getByTestId("tab-table:sources_and_uses")).toHaveClass(/active/);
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
  await page.getByTestId("explorer-section-inputs").click();
  await expect(page.getByTestId("explorer-metric:tax_rate")).toBeVisible();

  // the graph is still one tab over, and the table stays open beside it
  await openGraph(page);
  await expect(page.getByTestId("tab-graph")).toHaveClass(/active/);
  await expect(page.getByTestId("tab-table:sources_and_uses")).toBeVisible();
});

test("links a calculated metric to what it is calculated from and to what uses it", async ({ page }) => {
  await openProject(page, "example-lbo");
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
  await openProject(page, "example-lbo");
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
  await openProject(page, "example-lbo");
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

test("exports the tables to Excel, or the whole project as an archive", async ({ page, request }) => {
  const id = await copyExample(request, "Workbook");
  await request.post(`/api/projects/${id}/batches`, { data: { ops: [TAX(0.3)] } });
  await openProject(page, id);

  await page.getByTestId("export").click();
  let download = page.waitForEvent("download");
  await page.getByTestId("export-xlsx").click();
  expect((await download).suggestedFilename()).toBe("workbook.xlsx");
  await expect(page.getByTestId("export-xlsx")).toBeHidden(); // the menu closes

  await page.getByTestId("export").click();
  download = page.waitForEvent("download");
  await page.getByTestId("export-epm").click();
  expect((await download).suggestedFilename()).toBe("workbook.epm");

  // one table on its own
  await expect(page.getByTestId("export-table")).toHaveAttribute("href", /format=xlsx&table=sources_and_uses/);
  download = page.waitForEvent("download");
  await page.getByTestId("export-table").click();
  expect((await download).suggestedFilename()).toBe("workbook.xlsx");

  // an earlier version, from the list of versions
  await page.getByTestId("bottom-versions").click();
  download = page.waitForEvent("download");
  await page.getByTestId("xlsx-1").click();
  expect((await download).suggestedFilename()).toBe("workbook-v1.xlsx");

  // a model without tables has nothing to put in a workbook
  const empty = await (await request.post("/api/projects", { data: { name: "Empty" } })).json();
  await page.goto(`/p/${empty.id}`);
  await page.getByTestId("export").click();
  await expect(page.getByTestId("export-xlsx")).toContainText("Add a table first");
  await expect(page.getByTestId("export-xlsx")).not.toHaveAttribute("href", /.*/);
});

test("imports a model's JSON file, whatever it is called", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("import-input").setInputFiles("e2e/fixtures/any_file_name.json");
  await expect(page).toHaveURL(/\/p\/p_/);
  await expect(page.getByTestId("project-name")).toHaveText("any_file_name");
  await expect(page.getByTestId("tab-table:budget")).toHaveClass(/active/);
  await expect(page.getByTestId("table-editor")).toContainText("profit");
  await expect(page.getByTestId("checks-pill")).toHaveText("1 check passing");
  await expect(page.getByTestId("problems-pill")).toHaveText("0 errors · 0 warnings");

  // a JSON file that is not a model is refused, and nothing is created
  await page.goto("/");
  await page.getByTestId("import-input").setInputFiles("e2e/fixtures/not_a_model.json");
  await expect(page.locator(".message.error")).toContainText("not a valid model");
  await expect(page).toHaveURL(/\/$/);
});

test("adds a data file, a model's JSON and a functions script to an open project", async ({ page, request }) => {
  const id = await copyExample(request, "Uploads");
  await openProject(page, id);
  const upload = page.getByTestId("upload-any");

  await upload.setInputFiles("e2e/fixtures/budget.csv");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v2");
  await expect(page.getByTestId("explorer-file:inputs/budget.csv")).toBeVisible();

  // a model's JSON replaces the definitions, name included; files and functions stay
  page.once("dialog", (dialog) => dialog.accept());
  await upload.setInputFiles("e2e/fixtures/any_file_name.json");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v3");
  await expect(page.getByTestId("project-name")).toHaveText("Budget");
  await expect(page.getByTestId("explorer-table:budget")).toBeVisible();
  await expect(page.getByTestId("explorer-table:income_statement")).toBeHidden();
  // the tab of a table that is gone closes, and the new definitions open on their first table
  await expect(page.getByTestId("tab-table:sources_and_uses")).toBeHidden();
  await expect(page.getByTestId("tab-table:budget")).toHaveClass(/active/);
  await expect(page.getByTestId("explorer-function:amortization_schedule")).toBeVisible();

  page.once("dialog", (dialog) => dialog.accept());
  await upload.setInputFiles("e2e/fixtures/schedules.py");
  await expect(page.getByTestId("save-status")).toHaveText("Saved · v4");
  await expect(page.getByTestId("explorer-function:twice")).toBeVisible();
  await expect(page.getByTestId("explorer-function:amortization_schedule")).toBeHidden();
  await expect(page.getByTestId("problems-pill")).toHaveText("0 errors · 0 warnings");

  // the new file sits beside what the project already held
  const files = (await (await request.get(`/api/projects/${id}/files`)).json()) as { name: string }[];
  expect(files.map((f) => f.name)).toEqual(["inputs/budget.csv", "inputs/historicals.xlsx"]);
});
