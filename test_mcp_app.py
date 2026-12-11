import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
DIST_HTML = BASE_DIR / "dist" / "app.html"
SHOT_DIR = BASE_DIR / "screenshots"


async def test_mcp_protocol():
    with tempfile.TemporaryDirectory() as tmpdir:
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(BASE_DIR / "server.py"), "--data-dir", tmpdir],
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await session.initialize()
                print(f"[PASS] 1. MCP Initialize -> {init.server_info.name} (protocol {init.protocol_version})")

                # 2. Verify tools + SEP-1865 _meta
                tools_resp = await session.list_tools()
                tools_by_name = {t.name: t for t in tools_resp.tools}
                assert "open_sprint_board" in tools_by_name
                assert "app_move_card" in tools_by_name
                assert "app_add_card" in tools_by_name
                open_meta = tools_by_name["open_sprint_board"].meta or {}
                assert open_meta.get("ui", {}).get("resourceUri") == "ui://sprint-board/app.html"
                move_meta = tools_by_name["app_move_card"].meta or {}
                assert move_meta.get("ui", {}).get("visibility") == ["app"]
                print("[PASS] 2. tools/list -> SEP-1865 ui.resourceUri & visibility=['app'] verified")

                # 3. Verify ui:// resource + MIME text/html;profile=mcp-app + zero external scripts
                res = await session.read_resource("ui://sprint-board/app.html")
                item = res.contents[0]
                mime = getattr(item, "mime_type", None) or getattr(item, "mimeType", None)
                assert mime == "text/html;profile=mcp-app", f"Got {mime}"
                html_text = item.text
                assert len(html_text) > 5000 and len(html_text) < 10 * 1024 * 1024
                assert "<script src=" not in html_text
                print(f"[PASS] 3. resources/read -> MIME={mime} | {len(html_text)/1024:.1f} KB | 0 external scripts")

                # 4. Call open_sprint_board with {} (entrypoint contract)
                r1 = await session.call_tool("open_sprint_board", {})
                assert not getattr(r1, "is_error", False)
                sc1 = getattr(r1, "structured_content", None) or getattr(r1, "structuredContent", None)
                assert sc1 and len(sc1["cards"]) == 5
                print(f"[PASS] 4. tools/call open_sprint_board({{}}) -> {r1.content[0].text}")

                # 5. Call app_add_card + app_move_card and verify persistence
                r2 = await session.call_tool("app_add_card", {"title": "Ship Episode 03 Video", "priority": "P0"})
                sc2 = getattr(r2, "structured_content", None) or getattr(r2, "structuredContent", None)
                assert len(sc2["cards"]) == 6
                r3 = await session.call_tool("app_move_card", {"card_id": "SP-103", "status": "done"})
                sc3 = getattr(r3, "structured_content", None) or getattr(r3, "structuredContent", None)
                done_cnt = sum(1 for c in sc3["cards"] if c["status"] == "done")
                assert done_cnt == 3
                saved = json.loads((Path(tmpdir) / "board.json").read_text(encoding="utf-8"))
                assert len(saved["cards"]) == 6
                print(f"[PASS] 5. app_add_card + app_move_card -> persisted 6 cards ({done_cnt} done)")
                return sc1


def test_live_ui_in_host_iframe(initial_board: dict):
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    app_html_src = DIST_HTML.read_text(encoding="utf-8")

    # Real SEP-1865 JSON-RPC over postMessage host harness (simulates Antigravity / Gemini Enterprise iframe)
    host_html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8" />
<style>
  body {{ margin:0; background:#050811; color:#e2e8f0; font-family:'Segoe UI',system-ui,sans-serif; padding:26px 34px; }}
  .chat-head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; }}
  .badge {{ background:rgba(56,189,248,0.16); border:1px solid #38bdf8; color:#38bdf8; padding:5px 14px; border-radius:999px; font-size:13px; font-weight:700; }}
  .msg-user {{ background:#111827; border:1px solid #1e293b; border-radius:14px; padding:12px 18px; margin-bottom:14px; font-size:15px; }}
  .tool-pill {{ font-family:Consolas,monospace; font-size:13px; color:#34d399; margin-bottom:10px; }}
  iframe {{ width:100%; height:560px; border:1.5px solid #1e293b; border-radius:16px; background:#090d16; }}
</style>
</head>
<body>
  <div class="chat-head">
    <div style="font-weight:800;font-size:18px">AI Workspace · MCP App Host (SEP-1865)</div>
    <div class="badge">ui://sprint-board/app.html · Sandboxed Iframe</div>
  </div>
  <div class="msg-user"><strong>You:</strong> Open my sprint board and let me triage today's tasks visually.</div>
  <div class="tool-pill">✓ Called MCP tool <code>open_sprint_board({{}})</code> → rendered live UI widget</div>
  <iframe id="mcp-frame" sandbox="allow-scripts"></iframe>
<script>
let board = {json.dumps(initial_board)};
const frame = document.getElementById("mcp-frame");
frame.srcdoc = {json.dumps(app_html_src).replace("</", "<\\/")};

window.addEventListener("message", (ev) => {{
  const msg = ev.data;
  if (!msg || msg.jsonrpc !== "2.0") return;
  if (msg.method === "ui/initialize") {{
    frame.contentWindow.postMessage({{
      jsonrpc: "2.0",
      id: msg.id,
      result: {{
        protocolVersion: msg.params?.protocolVersion || "2026-01-26",
        hostInfo: {{ name: "Antigravity Host Harness", version: "1.0.0" }},
        hostCapabilities: {{ serverTools: {{}}, message: {{}}, updateModelContext: {{}} }},
        hostContext: {{
          theme: "dark",
          styles: {{ variables: {{ "--color-background-primary": "#090d16", "--color-text-primary": "#f1f5f9" }} }}
        }}
      }}
    }}, "*");
  }} else if (msg.method === "ui/notifications/initialized") {{
    frame.contentWindow.postMessage({{
      jsonrpc: "2.0",
      method: "ui/notifications/tool-result",
      params: {{
        content: [{{ type: "text", text: "Opened interactive Sprint Board" }}],
        structuredContent: board
      }}
    }}, "*");
  }} else if (msg.method === "tools/call") {{
    const {{ name, arguments: a }} = msg.params;
    if (name === "app_move_card") {{
      board.cards = board.cards.map(c => c.id === a.card_id ? {{ ...c, status: a.status }} : c);
    }} else if (name === "app_add_card") {{
      board.cards.push({{ id: "SP-" + (101 + board.cards.length), title: a.title, status: "backlog", priority: a.priority || "P1", owner: "agent" }});
    }}
    frame.contentWindow.postMessage({{
      jsonrpc: "2.0",
      id: msg.id,
      result: {{
        content: [{{ type: "text", text: "Updated" }}],
        structuredContent: board
      }}
    }}, "*");
  }}
}});
</script>
</body>
</html>"""

    host_file = SHOT_DIR / "_host_harness.html"
    host_file.write_text(host_html, encoding="utf-8")
    errors = []

    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        page = b.new_page(viewport={"width": 1280, "height": 740}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + str(host_file).replace("\\", "/"))
        page.wait_for_timeout(600)

        frame = page.frame_locator("#mcp-frame")
        assert frame.locator(".card").count() == 5, "Expected 5 initial cards in live MCP App UI"

        # Click "Mark Done ✓" on SP-103 via real postMessage JSON-RPC roundtrip!
        frame.locator('button.btn-advance[data-id="SP-103"]').click()
        page.wait_for_timeout(250)

        # Add a new card interactively via the UI form!
        frame.locator("#new-title").fill("Record SEP-1865 Demo & Push Repo")
        frame.locator("button.btn-primary").click()
        page.wait_for_timeout(300)

        assert frame.locator(".card").count() == 6, "Expected 6 cards after live UI add"
        pill_text = frame.locator(".pill").inner_text()
        assert "3/6" in pill_text, f"Expected 3/6 done, got {pill_text}"
        assert len(errors) == 0, f"Console page errors: {errors}"

        out_shot = SHOT_DIR / "live_mcp_app_in_chat.png"
        page.screenshot(path=str(out_shot))
        b.close()

    host_file.unlink(missing_ok=True)
    print(f"[PASS] 6. Playwright Live Iframe E2E -> 6 cards, {pill_text}, 0 JS errors -> {out_shot}")


if __name__ == "__main__":
    board = asyncio.run(test_mcp_protocol())
    test_live_ui_in_host_iframe(board)
    print("=== ALL 6 MCP APP (SEP-1865) E2E TESTS PASSED ===")
