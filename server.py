import argparse
import json
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent

APP_URI = "ui://sprint-board/app.html"
BASE_DIR = Path(__file__).resolve().parent
DIST_HTML = BASE_DIR / "dist" / "app.html"

DEFAULT_BOARD = {
    "sprint": "Sprint 12 · SEP-1865 MCP Apps",
    "cards": [
        {"id": "SP-101", "title": "Implement ui:// resource with profile=mcp-app", "status": "done", "priority": "P0", "owner": "gemini"},
        {"id": "SP-102", "title": "Bundle @modelcontextprotocol/ext-apps singlefile", "status": "done", "priority": "P0", "owner": "claude"},
        {"id": "SP-103", "title": "Add app-only visibility=['app'] persistence tools", "status": "in_progress", "priority": "P1", "owner": "gemini"},
        {"id": "SP-104", "title": "Wire live theme sync via applyHostStyleVariables", "status": "in_progress", "priority": "P1", "owner": "grok"},
        {"id": "SP-105", "title": "Ship automated stdio + Playwright E2E test suite", "status": "backlog", "priority": "P2", "owner": "petter"},
    ],
}

DATA_FILE = BASE_DIR / "data" / "board.json"


def _load_board() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(DEFAULT_BOARD, indent=2), encoding="utf-8")
    return json.loads(json.dumps(DEFAULT_BOARD))


def _save_board(board: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(board, indent=2), encoding="utf-8")


def _board_result(board: dict, summary: str) -> CallToolResult:
    done = sum(1 for c in board["cards"] if c["status"] == "done")
    total = len(board["cards"])
    return CallToolResult(
        content=[TextContent(type="text", text=f"{summary} ({done}/{total} cards done).")],
        structuredContent=board,
    )


mcp = MCPServer("mcp-sprint-board")

# Model-visible entrypoint: renders inline in chat AND opens in side pane / sidebar
BOARD_META = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Sprint Board"},
            {"type": "global", "title": "Sprint Board"},
        ]
    },
}

# App-only tools: hidden from the LLM context, callable only by the UI via app.callServerTool()
APP_ONLY_META = {"ui": {"visibility": ["app"]}}


@mcp.resource(
    APP_URI,
    name="Sprint Board MCP App",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def sprint_board_html() -> str:
    html_override = os.environ.get("SPRINT_BOARD_HTML")
    html_path = Path(html_override) if html_override else DIST_HTML
    return html_path.read_text(encoding="utf-8")


@mcp.tool(
    name="open_sprint_board",
    title="Sprint Board",
    description="Open the interactive Kanban Sprint Board MCP App inside chat or side pane.",
    meta=BOARD_META,
)
def open_sprint_board(filter_status: str = "") -> CallToolResult:
    board = _load_board()
    if filter_status in ("backlog", "in_progress", "done"):
        filtered = {**board, "cards": [c for c in board["cards"] if c["status"] == filter_status]}
        return _board_result(filtered, f"Opened Sprint Board filtered by '{filter_status}'")
    return _board_result(board, "Opened interactive Sprint Board")


@mcp.tool(
    name="app_move_card",
    title="Move Card (App Only)",
    description="Move a sprint card between backlog, in_progress, and done.",
    meta=APP_ONLY_META,
)
def app_move_card(card_id: str, status: str) -> CallToolResult:
    board = _load_board()
    if status not in ("backlog", "in_progress", "done"):
        return CallToolResult(content=[TextContent(type="text", text=f"Invalid status: {status}")], isError=True)
    for card in board["cards"]:
        if card["id"] == card_id:
            card["status"] = status
            break
    _save_board(board)
    return _board_result(board, f"Moved {card_id} -> {status}")


@mcp.tool(
    name="app_add_card",
    title="Add Card (App Only)",
    description="Create a new sprint card on the board.",
    meta=APP_ONLY_META,
)
def app_add_card(title: str, priority: str = "P1", owner: str = "agent") -> CallToolResult:
    board = _load_board()
    next_num = 101 + len(board["cards"])
    new_card = {
        "id": f"SP-{next_num}",
        "title": title.strip()[:120],
        "status": "backlog",
        "priority": priority if priority in ("P0", "P1", "P2") else "P1",
        "owner": owner,
    }
    board["cards"].append(new_card)
    _save_board(board)
    return _board_result(board, f"Added {new_card['id']}: {new_card['title']}")


def main() -> None:
    global DATA_FILE
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(BASE_DIR / "data"))
    args = parser.parse_args()
    DATA_FILE = Path(args.data_dir) / "board.json"
    mcp.run()


if __name__ == "__main__":
    main()
