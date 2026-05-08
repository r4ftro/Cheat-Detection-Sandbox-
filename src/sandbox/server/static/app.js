const $ = (sel) => document.querySelector(sel);

const state = {
  scenarios: [],
  detectors: [],
  lastReport: null,
};

async function loadScenarios() {
  const [scenarios, detectors] = await Promise.all([
    fetch("/api/scenarios").then((r) => r.json()),
    fetch("/api/detectors").then((r) => r.json()),
  ]);
  state.scenarios = scenarios;
  state.detectors = detectors;

  const select = $("#scenario");
  select.innerHTML = "";
  for (const s of scenarios) {
    const opt = document.createElement("option");
    opt.value = s.name;
    opt.textContent = s.name;
    select.appendChild(opt);
  }
  select.addEventListener("change", () => updateScenarioSummary());
  updateScenarioSummary();

  const dWrap = $("#detectors");
  dWrap.innerHTML = "";
  for (const d of detectors) {
    const card = document.createElement("div");
    card.className = "detector-card";
    card.innerHTML = `
      <h4>${d.name}</h4>
      <p>${escapeHtml(d.summary)}</p>
    `;
    dWrap.appendChild(card);
  }
}

function updateScenarioSummary() {
  const name = $("#scenario").value;
  const sc = state.scenarios.find((s) => s.name === name);
  $("#scenario-summary").textContent = sc ? sc.summary : "";
}

async function runScenario() {
  const btn = $("#run");
  btn.disabled = true;
  btn.textContent = "Running…";
  try {
    const body = {
      scenario: $("#scenario").value,
      seed: parseInt($("#seed").value, 10) || 1337,
    };
    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const detail = await res.text();
      throw new Error(detail);
    }
    state.lastReport = await res.json();
    renderReport(state.lastReport);
  } catch (err) {
    alert("Run failed: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run";
  }
}

function renderReport(report) {
  const wrap = $("#players");
  wrap.innerHTML = "";
  $("#results-panel").hidden = false;
  $("#timeline-panel").hidden = false;

  for (const player of report.players) {
    const card = document.createElement("div");
    card.className = "player";
    const declared = player.declared_cheats.length
      ? player.declared_cheats.map((c) => `<code>${escapeHtml(c)}</code>`).join(", ")
      : "(none)";
    card.innerHTML = `
      <div class="player-head">
        <h3>${escapeHtml(player.display_name)}</h3>
        <span class="pid">${escapeHtml(player.player_id)}</span>
        <span class="verdict ${player.overall_verdict}">${player.overall_verdict}</span>
        <span class="risk">risk = ${player.risk_score.toFixed(2)}</span>
      </div>
      <p class="declared">Declared cheats: ${declared}</p>
    `;
    for (const dr of player.detector_results) {
      if (dr.verdict === "clean" && dr.signals.length === 0) continue;
      const det = document.createElement("div");
      det.className = "detector";
      det.innerHTML = `
        <div class="detector-head">
          <span class="name">${dr.detector}</span>
          <span class="verdict ${dr.verdict}">${dr.verdict}</span>
          <span class="conf">confidence ${dr.confidence.toFixed(2)}</span>
        </div>
      `;
      for (const sig of dr.signals) {
        const node = document.createElement("div");
        node.className = "signal";
        node.innerHTML = `
          <div class="summary">${escapeHtml(sig.summary)}</div>
          <p class="explain">${escapeHtml(sig.explanation)}</p>
          ${sig.evidence ? `<div class="evidence">${escapeHtml(JSON.stringify(sig.evidence, null, 2))}</div>` : ""}
        `;
        det.appendChild(node);
      }
      card.appendChild(det);
    }
    wrap.appendChild(card);
  }

  const playerSel = $("#timeline-player");
  playerSel.innerHTML = "";
  for (const p of report.players) {
    const opt = document.createElement("option");
    opt.value = p.player_id;
    opt.textContent = `${p.display_name} (${p.player_id})`;
    playerSel.appendChild(opt);
  }
  playerSel.addEventListener("change", renderTimeline);
  $("#timeline-filter").addEventListener("change", renderTimeline);
  renderTimeline();
}

function renderTimeline() {
  const report = state.lastReport;
  if (!report) return;
  const pid = $("#timeline-player").value;
  const filter = $("#timeline-filter").value;
  const events = (report.timeline || {})[pid] || [];
  const tl = $("#timeline");
  tl.innerHTML = "";
  let shown = 0;
  for (const ev of events) {
    if (filter !== "all" && ev.type !== filter) continue;
    const row = document.createElement("div");
    row.className = `row ${ev.type}`;
    row.textContent =
      `t=${ev.t.toFixed(3).padStart(7)}  tick=${String(ev.tick).padStart(4)}  ` +
      `${ev.type.padEnd(9)}  ${JSON.stringify(ev.payload)}`;
    tl.appendChild(row);
    shown += 1;
    if (shown >= 400) break;
  }
  if (shown === 0) {
    tl.textContent = "(no events match the current filter)";
  }
}

function escapeHtml(value) {
  if (value == null) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

document.addEventListener("DOMContentLoaded", () => {
  $("#run").addEventListener("click", runScenario);
  loadScenarios();
});
