import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

interface Card {
  id: string;
  title: string;
  status: "backlog" | "in_progress" | "done";
  priority: "P0" | "P1" | "P2";
  owner: string;
}

interface BoardState {
  sprint: string;
  cards: Card[];
}

const COLUMNS: Array<{ key: Card["status"]; label: string; color: string }> = [
  { key: "backlog", label: "BACKLOG", color: "#94a3b8" },
  { key: "in_progress", label: "IN PROGRESS", color: "#38bdf8" },
  { key: "done", label: "DONE", color: "#34d399" },
];

const app = new App({ name: "Sprint Board", version: "1.0.0" }, {});
let state: BoardState = { sprint: "Sprint 12 · SEP-1865", cards: [] };
let statusText = "Connecting to MCP host...";

function render() {
  const root = document.getElementById("root");
  if (!root) return;

  const total = state.cards.length;
  const doneCount = state.cards.filter((c) => c.status === "done").length;
  const pct = total ? Math.round((doneCount / total) * 100) : 0;
  const caps = app.getHostCapabilities();
  const canMsg = Boolean(caps && (caps as Record<string, unknown>).message);

  root.innerHTML = `
    <div class="shell">
      <header class="topbar">
        <div>
          <div class="kicker">MCP APP · SEP-1865 LIVE UI</div>
          <h1>${escapeHtml(state.sprint)}</h1>
        </div>
        <div class="metrics">
          <div class="pill"><strong>${doneCount}/${total}</strong> Done (${pct}%)</div>
          <div class="status-dot">${escapeHtml(statusText)}</div>
        </div>
      </header>

      <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>

      <div class="add-bar">
        <input id="new-title" type="text" placeholder="Add a sprint task (persists via app-only MCP tool)..." />
        <select id="new-priority">
          <option value="P0">P0 · Critical</option>
          <option value="P1" selected>P1 · High</option>
          <option value="P2">P2 · Normal</option>
        </select>
        <button id="btn-add" type="button" class="btn-primary">+ Add Card</button>
      </div>

      <div class="board">
        ${COLUMNS.map((col) => {
          const items = state.cards.filter((c) => c.status === col.key);
          return `
            <section class="col" data-col="${col.key}">
              <div class="col-head">
                <span class="col-title" style="color:${col.color}">${col.label}</span>
                <span class="col-count">${items.length}</span>
              </div>
              <div class="col-body">
                ${items
                  .map(
                    (c) => `
                  <article class="card" data-id="${escapeHtml(c.id)}">
                    <div class="card-top">
                      <span class="prio prio-${c.priority.toLowerCase()}">${c.priority}</span>
                      <span class="owner">${escapeHtml(c.owner)}</span>
                    </div>
                    <div class="card-title">${escapeHtml(c.title)}</div>
                    <div class="card-actions">
                      ${
                        col.key !== "done"
                          ? `<button class="btn-mini btn-advance" data-id="${escapeHtml(c.id)}" data-next="${col.key === "backlog" ? "in_progress" : "done"}">${col.key === "backlog" ? "Start →" : "Mark Done ✓"}</button>`
                          : `<button class="btn-mini btn-reopen" data-id="${escapeHtml(c.id)}" data-next="in_progress">Reopen</button>`
                      }
                      ${
                        canMsg
                          ? `<button class="btn-mini btn-ask" data-id="${escapeHtml(c.id)}">Ask Agent</button>`
                          : ""
                      }
                    </div>
                  </article>
                `
                  )
                  .join("")}
              </div>
            </section>
          `;
        }).join("")}
      </div>
    </div>
  `;

  const addAction = async () => {
    const input = document.getElementById("new-title") as HTMLInputElement;
    const prio = document.getElementById("new-priority") as HTMLSelectElement;
    const title = input.value.trim();
    if (!title) return;
    statusText = "Calling app_add_card...";
    render();
    try {
      const res = await app.callServerTool({
        name: "app_add_card",
        arguments: { title, priority: prio.value },
      });
      applyResult(res);
      statusText = "Saved via MCP server";
    } catch (err) {
      statusText = `Error: ${String(err)}`;
    }
    render();
  };
  document.getElementById("btn-add")?.addEventListener("click", addAction);
  document.getElementById("new-title")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") addAction();
  });

  root.querySelectorAll<HTMLButtonElement>(".btn-advance, .btn-reopen").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const cardId = btn.dataset.id!;
      const nextStatus = btn.dataset.next!;
      statusText = `Moving ${cardId} → ${nextStatus}...`;
      render();
      try {
        const res = await app.callServerTool({
          name: "app_move_card",
          arguments: { card_id: cardId, status: nextStatus },
        });
        applyResult(res);
        statusText = `Synced ${cardId} → ${nextStatus}`;
      } catch (err) {
        statusText = `Error: ${String(err)}`;
      }
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>(".btn-ask").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const card = state.cards.find((c) => c.id === btn.dataset.id);
      if (!card) return;
      await app.sendMessage({
        role: "user",
        content: [
          {
            type: "text",
            text: `Help me implement sprint card ${card.id}: "${card.title}" (${card.priority}).`,
          },
        ],
      });
    });
  });
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function applyResult(res: unknown) {
  const r = res as { structuredContent?: BoardState; content?: Array<{ type: string; text?: string }> };
  if (r?.structuredContent?.cards) {
    state = r.structuredContent;
    return;
  }
  const text = r?.content?.find((c) => c.type === "text")?.text;
  if (text) {
    try {
      const parsed = JSON.parse(text);
      if (parsed.cards) state = parsed;
    } catch {
      // ignore non-JSON fallback text
    }
  }
}

// Register handlers BEFORE connect() per SEP-1865 spec
app.ontoolinput = () => {
  statusText = "Loading sprint board...";
  render();
};

app.ontoolresult = (result) => {
  applyResult(result);
  statusText = "Live · Connected";
  render();
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function boot() {
  render();
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  statusText = "Connected · Ready";
  render();
}

boot().catch((e) => {
  statusText = `Standalone preview (${String(e).slice(0, 32)})`;
  render();
});
