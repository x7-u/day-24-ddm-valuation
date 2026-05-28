// Day 24. DDM front-end.
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const STORAGE_KEY = "day24.lastResult.v1";

function getCsrf() {
  const m = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

function ccy(n, c = "GBP") {
  if (n === null || n === undefined || !isFinite(n)) return `${c} n/a`;
  return c + " " + Number(n).toLocaleString("en-GB",
    { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}
function pct(n) {
  if (n === null || n === undefined || !isFinite(n)) return "n/a";
  return (n * 100).toFixed(2) + "%";
}

let currentRunId = null;

function setRunStatus(msg, ok = true) {
  const el = $("#run-status");
  if (!el) return;
  el.hidden = !msg;
  el.textContent = msg || "";
  el.style.borderLeftColor = ok ? "var(--teal)" : "var(--red)";
}

function addHistRow(values = {}) {
  const tbody = $("#history-table tbody");
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td><input data-k="year" type="number" step="1" value="${values.year ?? ''}"></td>
    <td><input data-k="dividend_per_share" type="number" step="any" value="${values.dividend_per_share ?? ''}"></td>
    <td><button class="rm-btn" type="button">X</button></td>
  `;
  tr.querySelector(".rm-btn").addEventListener("click", () => tr.remove());
  tbody.appendChild(tr);
}

function clearHist() { $("#history-table tbody").innerHTML = ""; }

function readForm() {
  const out = {
    company_name: $("#f-company").value,
    ticker: $("#f-ticker").value,
    base_currency: $("#f-currency").value,
    shares_in_issue_millions: parseFloat($("#f-shares").value) || 0,
    current_dividend_per_share: parseFloat($("#f-d0").value) || 0,
    current_market_price: parseFloat($("#f-mkt").value) || 0,
    eps_current: parseFloat($("#f-eps").value) || 0,
    payout_ratio_history_avg: $("#f-payout").value ? parseFloat($("#f-payout").value) : null,
    high_growth_rate: parseFloat($("#f-g1").value) || 0,
    high_growth_years: parseInt($("#f-n1").value) || 0,
    transition_years: parseInt($("#f-n2").value) || 0,
    terminal_growth_rate: parseFloat($("#f-gterm").value) || 0,
    cost_of_equity: parseFloat($("#f-ke").value) || 0,
    history: [],
  };
  $$("#history-table tbody tr").forEach(tr => {
    const h = {};
    $$("input", tr).forEach(el => { h[el.dataset.k] = el.value; });
    if (h.year && h.dividend_per_share) {
      out.history.push({
        year: parseInt(h.year),
        dividend_per_share: parseFloat(h.dividend_per_share),
      });
    }
  });
  return out;
}

function applyForm(values) {
  $("#f-company").value = values.company_name || "";
  $("#f-ticker").value = values.ticker || "";
  $("#f-currency").value = values.base_currency || "GBP";
  $("#f-shares").value = values.shares_in_issue_millions ?? "";
  $("#f-d0").value = values.current_dividend_per_share ?? "";
  $("#f-mkt").value = values.current_market_price ?? "";
  $("#f-eps").value = values.eps_current ?? "";
  $("#f-payout").value = values.payout_ratio_history_avg ?? "";
  $("#f-g1").value = values.high_growth_rate ?? "";
  $("#f-n1").value = values.high_growth_years ?? "";
  $("#f-n2").value = values.transition_years ?? "";
  $("#f-gterm").value = values.terminal_growth_rate ?? "";
  $("#f-ke").value = values.cost_of_equity ?? "";
  clearHist();
  (values.history || []).forEach(h => addHistRow(h));
}

async function loadSample(sid) {
  setRunStatus("Loading sample...");
  try {
    const r = await fetch(`/api/samples/${encodeURIComponent(sid)}`);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = await r.json();
    applyForm(data);
    setRunStatus(`Sample loaded: ${sid}. Press RUN VALUATION.`);
  } catch (e) {
    setRunStatus("Sample load failed: " + e.message, false);
  }
}

function renderStamp(payload) {
  const r = payload.result;
  const intrinsic = r.intrinsic_value_per_share;
  const market = r.current_market_price;
  const upside = r.upside_pct;
  const upsideCls = upside === null || upside === undefined ? "" :
    (upside >= 0 ? "pos" : "neg");
  const upsideStr = upside === null || upside === undefined ? "n/a" :
    ((upside >= 0 ? "+" : "") + (upside * 100).toFixed(1) + "%");
  $("#valuation-stamp").innerHTML = `
    <div class="intrinsic">
      <div class="lab">INTRINSIC VALUE PER SHARE</div>
      <div class="val">${ccy(intrinsic, r.base_currency)}</div>
      <div class="sub">Three-stage DDM, Ke ${pct(r.cost_of_equity)}, g_term ${pct(r.terminal_growth_rate)}</div>
    </div>
    <div class="market">
      <div class="lab">CURRENT MARKET PRICE</div>
      <div class="val">${ccy(market, r.base_currency)}</div>
      <div class="sub">Upside vs market <span class="upside ${upsideCls}">${upsideStr}</span></div>
    </div>
  `;
}

function renderProjection(payload) {
  const r = payload.result;
  const rows = r.stages.map(s => `
    <tr class="${s.stage}">
      <td>${s.year}</td>
      <td>${s.stage}</td>
      <td class="num">${pct(s.growth_rate)}</td>
      <td class="num">${ccy(s.dividend, r.base_currency)}</td>
      <td class="num">${s.discount_factor.toFixed(4)}</td>
      <td class="num">${ccy(s.present_value, r.base_currency)}</td>
    </tr>
  `).join("");
  const tv = r.terminal_value;
  const pvtv = r.pv_terminal_value;
  $("#tab-projection").innerHTML = `
    <table class="fin-table">
      <thead><tr>
        <th>YEAR</th><th>STAGE</th>
        <th class="num">GROWTH</th>
        <th class="num">DIVIDEND</th>
        <th class="num">DF</th>
        <th class="num">PRESENT VALUE</th>
      </tr></thead>
      <tbody>
        ${rows}
        <tr class="terminal">
          <td>Term</td>
          <td>terminal (Gordon)</td>
          <td class="num">${pct(r.terminal_growth_rate)}</td>
          <td class="num">${ccy(tv, r.base_currency)}</td>
          <td class="num">-</td>
          <td class="num">${ccy(pvtv, r.base_currency)}</td>
        </tr>
      </tbody>
    </table>
    <p style="font-family:var(--sans);font-size:11px;color:var(--ink-mute);margin-top:14px;letter-spacing:0.06em;">
      INTRINSIC VALUE  =  SUM OF PV (DIVIDENDS)  +  PV OF TERMINAL VALUE  =
      ${ccy(r.intrinsic_value_per_share, r.base_currency)}
    </p>
  `;
}

function renderCommentary(c, r) {
  if (!c) {
    $("#tab-commentary").innerHTML = `<div class="empty">No commentary drafted.</div>`;
    return;
  }
  const review = c.assumption_review || {};
  const sections = [
    ["High growth", review.high_growth],
    ["Transition", review.transition],
    ["Terminal growth", review.terminal_growth],
    ["Cost of equity", review.cost_of_equity],
    ["Payout sustainability", review.payout_sustainability],
  ];
  $("#tab-commentary").innerHTML = `
    <div class="commentary">
      <div class="headline">${c.headline || ""}</div>
      ${sections.map(([h, body]) => body ? `<h3>${h}</h3><p>${body}</p>` : "").join("")}
      <h3>Valuation view</h3>
      <p>${c.valuation_view || ""}</p>
      <h3>Risks to thesis</h3>
      <ul class="risk-list">
        ${(c.risks_to_thesis || []).map(x => `<li>${x}</li>`).join("")}
      </ul>
      <div class="footer">
        Drafted by ${c.provider === "deepseek" ? "DeepSeek V4" : "deterministic fallback"}.
        Cost USD ${(c.stats?.cost_usd || 0).toFixed(5)}.
        ${(c.warnings || []).length ? "<br>Warnings: " + c.warnings.join(" / ") : ""}
      </div>
    </div>
  `;
}

function renderSensitivity(payload) {
  const s = payload.sensitivity;
  if (!s) {
    $("#tab-sensitivity").innerHTML = `<div class="empty">No sensitivity grid.</div>`;
    return;
  }
  const kes = s.kes || [];
  const gts = s.gts || [];
  const grid = s.intrinsic || [];
  const baseKe = payload.result.cost_of_equity;
  const baseGt = payload.result.terminal_growth_rate;
  const headerRow = `<tr><th>g_term \\\\ Ke</th>${kes.map(k => `<th>${pct(k)}</th>`).join("")}</tr>`;
  const bodyRows = gts.map((gt, i) => {
    const cells = (grid[i] || []).map((v, j) => {
      const isCentre = Math.abs(kes[j] - baseKe) < 0.0001 && Math.abs(gt - baseGt) < 0.0001;
      const cls = (v === null || v === undefined || !isFinite(v))
        ? "infinite"
        : (isCentre ? "centre" : "");
      const val = (v === null || v === undefined || !isFinite(v))
        ? "DIV"
        : payload.result.base_currency + " " + v.toFixed(2);
      return `<td class="${cls}">${val}</td>`;
    }).join("");
    return `<tr><th>${pct(gt)}</th>${cells}</tr>`;
  }).join("");
  $("#tab-sensitivity").innerHTML = `
    <table class="sens-grid">
      <thead>${headerRow}</thead>
      <tbody>${bodyRows}</tbody>
    </table>
    <p style="font-family:var(--sans);font-size:11px;color:var(--ink-mute);margin-top:14px;letter-spacing:0.06em;">
      INTRINSIC VALUE OVER COST-OF-EQUITY (KE) x TERMINAL GROWTH (G_TERM) GRID.
      GOLD CELL  =  BASE CASE.  RED CELL  =  KE BELOW G_TERM (DIVERGES).
    </p>
  `;
}

function renderCharts(rid) {
  $("#ch-proj").src = `/api/charts/${rid}/projection.png?t=${Date.now()}`;
  $("#ch-break").src = `/api/charts/${rid}/breakdown.png?t=${Date.now()}`;
  $("#ch-sens").src = `/api/charts/${rid}/sensitivity.png?t=${Date.now()}`;
}

function renderResult(payload) {
  currentRunId = payload.run_id;
  $("#empty").hidden = true;
  $("#result").hidden = false;
  renderStamp(payload);
  renderProjection(payload);
  renderCommentary(payload.commentary, payload.result);
  renderSensitivity(payload);
  renderCharts(payload.run_id);
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(payload)); } catch (e) {}
}

function activateTab(name) {
  $$(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === name));
  ["projection", "commentary", "sensitivity", "charts"].forEach(n => {
    const p = $(`#tab-${n}`);
    if (p) p.hidden = (n !== name);
  });
}

async function runCompute(e) {
  if (e) e.preventDefault();
  const form = readForm();
  const skipAi = $("#f-skip-ai").checked;
  const btn = $("#run-btn");
  btn.disabled = true;
  setRunStatus("Running valuation...");
  try {
    const r = await fetch("/api/analyse", {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-CSRF-Token": getCsrf()},
      body: JSON.stringify({ddm: form, skip_ai: skipAi}),
    });
    if (!r.ok) {
      const err = await r.json().catch(() => ({error: r.statusText}));
      throw new Error(err.error || `HTTP ${r.status}`);
    }
    const payload = await r.json();
    renderResult(payload);
    setRunStatus(`OK. Run ${payload.run_id}. ${payload.elapsed_ms} ms.`);
  } catch (err) {
    setRunStatus("Failed: " + err.message, false);
  } finally {
    btn.disabled = false;
  }
}

async function runExport(e) {
  e.preventDefault();
  if (!currentRunId) { setRunStatus("Run a valuation first.", false); return; }
  setRunStatus("Building exports...");
  try {
    const fd = new FormData(); fd.append("run_id", currentRunId);
    const r = await fetch("/api/export", {
      method: "POST", credentials: "same-origin",
      headers: {"X-CSRF-Token": getCsrf()}, body: fd,
    });
    if (!r.ok) {
      const err = await r.json().catch(() => ({error: r.statusText}));
      throw new Error(err.error || `HTTP ${r.status}`);
    }
    const data = await r.json();
    const map = {
      "dl-xlsx": data.xlsx, "dl-stages": data.stages_csv,
      "dl-sens": data.sensitivity_csv, "dl-com": data.commentary_csv,
    };
    const fname = map[e.currentTarget.id];
    if (!fname) { setRunStatus("Export complete (file missing)."); return; }
    window.location.href = `/api/download/${encodeURIComponent(fname)}`;
    setRunStatus(`Downloaded ${fname}.`);
  } catch (err) {
    setRunStatus("Export failed: " + err.message, false);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  $("#ddm-form").addEventListener("submit", runCompute);
  $$(".chip[data-sample]").forEach(c =>
    c.addEventListener("click", () => loadSample(c.dataset.sample)));
  $$(".tab").forEach(t =>
    t.addEventListener("click", () => activateTab(t.dataset.tab)));
  $("#add-hist-btn").addEventListener("click", () => addHistRow());
  ["dl-xlsx", "dl-stages", "dl-sens", "dl-com"].forEach(id => {
    const b = $(`#${id}`); if (b) b.addEventListener("click", runExport);
  });
  try {
    const cached = localStorage.getItem(STORAGE_KEY);
    if (cached) {
      const payload = JSON.parse(cached);
      if (payload?.result) {
        applyForm(payload.inputs || {});
        renderResult(payload);
        setRunStatus(`Restored cached run ${payload.run_id}.`);
      }
    }
  } catch (e) {}
});
