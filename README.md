# MCP Sprint Board — Interactive MCP App (SEP-1865) Starter

> Stop building text-only MCP servers that dump 200 lines of Markdown into chat. Ship a **live, interactive Kanban UI widget** directly inside AI chat & side panes using **MCP Apps (SEP-1865)**, **Python MCP v2 (`MCPServer`)**, and **`@modelcontextprotocol/ext-apps`**.

![Live MCP Sprint Board running inside an isolated SEP-1865 AI chat iframe](screenshots/live_mcp_app_in_chat.png)

**▶ Watch the 3-minute build & live E2E walkthrough on YouTube:** [Stop Building Text-Only MCP Servers — Build Your First MCP App (SEP-1865)](https://youtu.be/tSW6DfyV-_I)

---

## Architecture (SEP-1865)

1. **`ui://` Resource (`server.py`)** — Serves one self-contained HTML bundle (`dist/app.html`) with MIME type `text/html;profile=mcp-app` and zero external scripts (100% strict CSP compliant).
2. **Tool → UI Binding (`_meta.ui.resourceUri`)** — `open_sprint_board` returns concise text in `content` for the model AND rich JSON in `structuredContent` for the UI, with optional `aux_pane` + `global` entrypoints.
3. **App-Only Persistence Tools (`visibility: ["app"]`)** — `app_move_card` and `app_add_card` stay hidden from the LLM tool list while letting the live UI call back into the server via `app.callServerTool()`.
4. **Live Theme & Sandbox Safety (`ui-src/app.ts`)** — Uses official `@modelcontextprotocol/ext-apps` (`App`, `applyDocumentTheme`, `applyHostStyleVariables`) and avoids `<form>` submits (blocked by SEP-1865 strict `sandbox="allow-scripts"` CSP!).

---

## Verified E2E Test Output (`python test_mcp_app.py`)

```text
[PASS] 1. MCP Initialize -> mcp-sprint-board (protocol 2025-11-25)
[PASS] 2. tools/list -> SEP-1865 ui.resourceUri & visibility=['app'] verified
[PASS] 3. resources/read -> MIME=text/html;profile=mcp-app | 570.9 KB | 0 external scripts
[PASS] 4. tools/call open_sprint_board({}) -> Opened interactive Sprint Board (2/5 cards done).
[PASS] 5. app_add_card + app_move_card -> persisted 6 cards (3 done)
[PASS] 6. Playwright Live Iframe E2E -> 6 cards, 3/6 Done (50%), 0 JS errors
=== ALL 6 MCP APP (SEP-1865) E2E TESTS PASSED ===
```

---

## Quick Start

```bash
git clone https://github.com/dgh19981102-max/mcp-sprint-board.git
cd mcp-sprint-board
pip install mcp playwright
cd ui-src && npm install && node build_ui.mjs && cd ..
python test_mcp_app.py
```

### Install as an Antigravity / MCP Host Plugin

Copy this folder into `~/.gemini/config/plugins/mcp-sprint-board/` (`plugin.json` and `mcp_config.json` are already included!).

---

## Channel

- **YouTube**: [Petter AI Lab (@PetterAILab)](https://www.youtube.com/@PetterAILab)
- **Previous Open-Source Engine**: [yt-auto-studio](https://github.com/dgh19981102-max/yt-auto-studio)
