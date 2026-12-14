---
name: artifact-import
description: Save a file from this computer — an HTML page or a Markdown note, such as an analysis in docs/strategie/ — as a new artifact in production's store, so the operator can open it in the terminal and the iPhone app. Runs scripts/artifact_push.py, which sends the file itself; the file's content never passes through the model. Use it when the operator asks to put a file into the artifacts ("zapisz jako artefakt", "wrzuć analizę do artefaktów", "zaimportuj plik do aplikacji", "pokaż to w telefonie", "import as artifact"). Not for writing a new artifact from scratch (save_artifact directly) and not for skills (skill_push.py).
---

# Artifact import

**Do not read the file.** Its size is the cost this skill exists to avoid: the script sends it, and you see only the
script's answer. Check the path exists with `ls`, nothing more.

```
uv run --script scripts/artifact_push.py <file> [--collection <name>] [--title "<title>"] [--summary "<one line>"] [--house]
```

- `<file>` is `.html`, `.htm` or `.md`; anything else is refused before anything is sent.
- `--collection`: lower-case letters, digits and hyphens. Without it the artifact goes to `import`. For an analysis made
  by a skill use the skill's name (`psv-us100` for `docs/strategie/analiza-us100-psv-*.html`).
- `--title`: only when the operator gives one. Otherwise the script takes `<title>` or the first `# ` heading.
- `--summary`: one line saying what the document is, when you know it from the conversation. The terminal and the
  iPhone app search the title and the summary, never the body.
- `--house`: the `.html` file is only the inside of `<body>` (no `<head>`, no style); the store wraps it in the house
  style, as it does for a run's page. The title comes from its `<h1>`.

The script needs the `tc-automations` registration `scripts/claude-mcp.sh install` wrote into `~/.claude.json`. When it
says "Dynamic Client Registration rejected" or its headers helper fails, the token is the problem: tell the operator to
run `scripts/mcp_token.py login` (`scripts/claude-mcp.sh` shows its arguments), not that the server is down.

## What to tell the operator

- **Saved:** the artifact's id, its title and the link `tradingcenter://artifacts/<id>` exactly as the script printed
  it. Tapped on the iPhone, it opens the preview.
- **Google Fonts removed:** the script lists each removed `<link>` or `@import` with its line. Say the page now uses
  its fallback fonts; nothing else in it was changed.
- **Refused:** every reason, with its line and column, as printed. No artifact was made. Do not edit the file to get
  past a refusal unless the operator asks — a `<script>` or an image loaded from the network is a decision about the
  page, not a formatting slip.
