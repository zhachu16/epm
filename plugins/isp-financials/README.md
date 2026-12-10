# ISP Financials

Fills in ISP financial reporting models in EPM Alpha from a company's published accounts.

## Install with your AI

Copy one of the prompts below and paste it into Claude or ChatGPT. The AI does the setup and
asks you for anything it needs.

You also need your **epm connector URL**. It looks like `https://<host>/mcp/<token>`; ask
whoever runs your epm service. The token in it is the only credential, so keep the URL
private: paste it only into your own AI chat or settings, never into a shared file or this
repository.

### Claude (claude.ai, Claude desktop, Claude Code)

```text
Install the ISP Financials plugin from GitHub:
https://github.com/zhachu16/epm/tree/main/plugins/isp-financials

1. Get the plugin folder: .claude-plugin/plugin.json, .mcp.json, README.md and
   skills/isp-financials/ (SKILL.md and reference.md).
2. Install it as a plugin. If plugins aren't available here, install
   skills/isp-financials as a skill instead (zip that folder for upload if needed).
3. Make sure I have an MCP connector named "epm" connected. If I don't, ask me for my epm
   connector URL (https://<host>/mcp/<token>) and add it as a connector named "epm"
   (streamable HTTP). In Claude Code, set it as the EPM_MCP_URL environment variable, which
   the plugin's .mcp.json reads. Keep the URL private: don't write it into any file I might
   share.
4. Test it: with the epm tools, run get_project for project p_uswi41bhb0 and tell me its
   name and current version.
5. Tell me in one or two lines what's installed and how to use it.
```

### ChatGPT

```text
Set up ISP Financials for me from GitHub:
https://github.com/zhachu16/epm/tree/main/plugins/isp-financials

1. Read skills/isp-financials/SKILL.md and skills/isp-financials/reference.md. Install
   them as a skill if this ChatGPT supports skills; otherwise tell me exactly where to
   save them as standing instructions (a project or custom GPT) so they apply whenever I
   ask for ISP financials.
2. Help me connect the epm MCP server as a connector named "epm" (streamable HTTP). Ask me
   for my epm connector URL (https://<host>/mcp/<token>) and walk me through adding it as
   a custom connector. Keep the URL private.
3. Test it: with the epm tools, run get_project for project p_uswi41bhb0 and tell me its
   name and current version.
4. Tell me in one or two lines what's set up and how to use it.
```

## What's inside

- **isp-financials skill** – copies the ISP master template (`p_uswi41bhb0`) and populates it.
  - *Pretraining*: give it last year's financials, the latest financials and last year's
    ISP result (Excel or screenshot). It fills last year, fixes the copy until every row
    matches the result to the nearest integer, records each fix as a `CONVENTION:` line,
    then fills the latest year the same way.
  - *Back-up*: with no previous result, it fills the copy from the template's metric
    descriptions only.
  - Every populated metric gets one source line per year: report title; page; line label;
    Excel formula.
  - Each year's input is entered as that Excel formula of source amounts, e.g.
    `=1234.5+67.8-12.0`, so the web app shows it as typed and the Excel export writes it
    as a formula.
- **reference.md** – the epm tools, operations, formulas and diagnostics.
- **.mcp.json** – the `epm` connector. Its address comes from the `EPM_MCP_URL`
  environment variable, so no token is stored here.

## Using it

Ask for ISP financials and attach the accounts, for example:

```text
ISP financials for Acme Ltd: last year's accounts, this year's accounts and last year's
ISP result are attached.
```

The template `p_uswi41bhb0` must be visible to your epm account. `p_ir5a6xgj8l` is legacy
and is not used.
