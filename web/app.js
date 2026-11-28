const PHASES = ["Architect", "Coder", "Jury", "Vision", "Done"];

function phaseFrom(task, verdict) {
  if (!task || !task.task) return { name: "Idle", idx: 0, sub: "Awaiting task" };
  if (verdict && verdict.task === task.task) {
    if (verdict.verdict === "PASS") return { name: "Done", idx: 4, sub: "Jury PASS" };
    if (verdict.verdict === "FAIL") return { name: "FixLoop", idx: 2, sub: "Jury FAIL — fixing" };
  }
  if (task.goal) return { name: "Architect", idx: 0, sub: "Planning" };
  return { name: "Idle", idx: 0, sub: "No task" };
}

async function poll() {
  try {
    const r = await fetch("/api/state");
    const d = await r.json();
    document.getElementById("status").textContent = "ONLINE";
    document.getElementById("status").className = "status online";
    document.getElementById("vram-value").textContent = d.vram || "--";
    document.getElementById("vram-sub").textContent = d.vramSub || "";
    document.getElementById("model-value").textContent = d.model || "--";
    document.getElementById("model-sub").textContent = d.modelSub || "";
    const p = phaseFrom(d.task, d.verdict);
    document.getElementById("phase-value").textContent = p.name;
    document.getElementById("phase-sub").textContent = p.sub;
    document.getElementById("verdict-value").textContent = d.verdict ? d.verdict.verdict : "--";
    document.getElementById("verdict-sub").textContent = d.verdict ? d.verdict.task || "" : "";
    document.getElementById("state-out").textContent = JSON.stringify(d, null, 2);
  } catch (e) {
    document.getElementById("status").textContent = "OFFLINE";
    document.getElementById("status").className = "status";
  }
}

const PAGE_LABELS = ["Task basics", "Constraints", "Context files", "Execution", "Models & safety", "Skills", "Review"];
const pages = Array.from(document.querySelectorAll(".wizard-page"));
let page = 0;

function showPage(i) {
  page = Math.max(0, Math.min(pages.length - 1, i));
  pages.forEach((el, k) => { el.style.display = k === page ? "" : "none"; });
  document.getElementById("page-label").textContent = `${page + 1} of ${pages.length} · ${PAGE_LABELS[page]}`;
  document.getElementById("btn-back").disabled = page === 0;
  document.getElementById("btn-next").style.display = page === pages.length - 1 ? "none" : "";
  if (page === pages.length - 1) renderReview();
}
document.getElementById("btn-back").addEventListener("click", () => showPage(page - 1));
document.getElementById("btn-next").addEventListener("click", () => showPage(page + 1));
loadFlow();

function val(id) { return document.getElementById(id).value; }
function lines(id) { return val(id).split("\n").map(s => s.trim()).filter(Boolean); }
function checkedValues(containerId) {
  return Array.from(document.querySelectorAll(`#${containerId} input[type=checkbox]:checked`)).map(b => b.value);
}

// Where the app runs, and what the server does. The rules come from /api/wizard-flow (scripts/wizard_flow.py).
let FLOW = [];

async function loadFlow() {
  FLOW = await (await fetch("/api/wizard-flow")).json();
  const box = document.getElementById("f-flow");
  box.innerHTML = "";
  for (const q of FLOW) {
    const fs = document.createElement("fieldset");
    fs.id = "q-" + q.id;
    fs.className = "checklist";
    const legend = document.createElement("legend");
    legend.textContent = q.ask;
    fs.appendChild(legend);
    q.options.forEach((o, i) => {
      const lab = document.createElement("label");
      const inp = document.createElement("input");
      inp.type = q.type === "multi" ? "checkbox" : "radio";
      inp.name = q.id;
      inp.value = o.value;
      if (q.type === "choice" && (q.default ? o.value === q.default : i === 0)) inp.checked = true;
      lab.appendChild(inp);
      lab.append(" " + o.label);
      fs.appendChild(lab);
    });
    box.appendChild(fs);
  }
  box.addEventListener("change", refreshFlow);
  refreshFlow();
}

function answersNow() {
  const a = {};
  for (const q of FLOW) {
    const picked = Array.from(document.querySelectorAll(`#f-flow input[name="${q.id}"]:checked`)).map(i => i.value);
    a[q.id] = q.type === "multi" ? picked : (picked[0] ?? null);
  }
  return a;
}

function isShown(q, a) {
  const c = q.show_if;
  if (!c) return true;
  if (c.equals !== undefined) return a[c.id] === c.equals;
  return (a[c.id] || []).some(v => c.any.includes(v));
}

function presumed(q, a) {
  if (!q.default_when_any) return null;
  for (const [need, tier] of Object.entries(q.default_when_any)) {
    if ((a.server_needs || []).includes(need)) return tier;
  }
  return q.default;
}

// Show the questions that apply. Pre-select the presumed answer when the answers that presume it change,
// so a choice the person makes by hand is not overwritten by the next change.
function refreshFlow() {
  const a = answersNow();
  for (const q of FLOW) {
    const fs = document.getElementById("q-" + q.id);
    const on = isShown(q, a);
    fs.style.display = on ? "" : "none";
    const want = presumed(q, a);
    if (on && want && fs.dataset.presumed !== want) {
      const r = fs.querySelector(`input[value="${want}"]`);
      if (r) r.checked = true;
      fs.dataset.presumed = want;
    }
  }
}

function flowAnswers() {
  const a = answersNow();
  const out = {};
  for (const q of FLOW) if (isShown(q, a)) out[q.id] = a[q.id];
  return out;
}

function buildBody() {
  return {
    app_name: val("f-appname"),
    ...flowAnswers(),  // the features question (addons) and the provider questions come from the flow
    task: val("f-slug"),
    goal: val("f-goal"),
    feature_logic: val("f-feature-logic"),
    boilerplate: val("f-boilerplate"),
    constraints: lines("f-constraints"),
    acceptance_criteria: lines("f-criteria"),
    context_files: lines("f-context"),
    build: val("f-build"),
    lint: val("f-lint"),
    test: val("f-test"),
    max_fix_attempts: parseInt(val("f-attempts")) || 3,
    gate_tries: parseInt(val("f-tries")) || 3,
    offtrack_secs: parseInt(val("f-offtrack")) || 5,
    gates: checkedValues("f-gates"),
    architect_model: val("f-architect"),
    coder_model: val("f-coder"),
    context_size: parseInt(val("f-context-size")) || 24576,
    cloud_escalation: val("f-cloud") !== "no",
    vision_audit: val("f-vision") !== "no",
    overnight_autonomy: val("f-autonomy") !== "no",
    target_branch: val("f-branch") || "main",
    skills: checkedValues("f-skills"),
    boilerplate_providers: providerChoices(),
    self_document: document.getElementById("f-selfdoc").checked,
    harness_fallback: document.getElementById("f-fallback").checked,
    decision_log: document.getElementById("f-decisionlog").checked,
    search_fallback_starter: document.getElementById("f-search-fallback").checked,
  };
}

function renderReview() {
  document.getElementById("review-out").textContent = JSON.stringify(buildBody(), null, 2);
}

let STARTER_MAP = {};
let PROVIDER_EXCLUDES = [];

function fillStarters(starters, excludes) {
  PROVIDER_EXCLUDES = excludes || [];
  const sel = document.getElementById("f-boilerplate");
  sel.innerHTML = "";
  starters.forEach(s => {
    STARTER_MAP[s.id] = s;
    const o = document.createElement("option");
    o.value = s.id;
    o.textContent = s.label;
    o.selected = s.id === "expo-default";
    sel.appendChild(o);
  });
  sel.addEventListener("change", renderProviders);
  renderProviders();
}

// A pair in PROVIDER_EXCLUDES is [[group, option], [group, option]]; the two cannot be used together.
function conflicts(a, b) {
  return PROVIDER_EXCLUDES.some(([x, y]) =>
    (x[0] === a[0] && x[1] === a[1] && y[0] === b[0] && y[1] === b[1]) ||
    (x[0] === b[0] && x[1] === b[1] && y[0] === a[0] && y[1] === a[1]));
}

// Options for one group that do not conflict with any provider chosen in another group.
function compatibleOptions(group, options, chosen) {
  return options.filter(opt =>
    !Object.entries(chosen).some(([g2, o2]) => g2 !== group && conflicts([group, opt], [g2, o2])));
}

function renderProviders() {
  const box = document.getElementById("f-providers");
  const previous = providerChoices();
  box.innerHTML = "";
  const s = STARTER_MAP[val("f-boilerplate")];
  if (!s) return;
  const selects = [];
  Object.entries(s.providers).forEach(([group, options]) => {
    const label = document.createElement("label");
    label.textContent = group + " provider ";
    const sel = document.createElement("select");
    sel.dataset.group = group;
    sel.dataset.options = JSON.stringify(options);
    label.appendChild(sel);
    box.appendChild(label);
    selects.push(sel);
  });
  // Fill each select in order, showing only the options that fit the choices made so far.
  const chosen = {};
  selects.forEach(sel => {
    const group = sel.dataset.group;
    const allowed = compatibleOptions(group, JSON.parse(sel.dataset.options), chosen);
    allowed.forEach(o => {
      const op = document.createElement("option");
      op.value = o;
      op.textContent = o;
      sel.appendChild(op);
    });
    const keep = previous[group];
    if (keep && allowed.includes(keep)) sel.value = keep;
    chosen[group] = sel.value;
  });
  box.addEventListener("change", renderProviders, { once: true });
}

function providerChoices() {
  const out = {};
  document.querySelectorAll("#f-providers select").forEach(s => { out[s.dataset.group] = s.value; });
  return out;
}

function fillChecklist(containerId, options, selected) {
  const box = document.getElementById(containerId);
  box.innerHTML = "";
  options.forEach(opt => {
    const label = document.createElement("label");
    const box1 = document.createElement("input");
    box1.type = "checkbox";
    box1.value = opt;
    box1.checked = selected.includes(opt);
    label.appendChild(box1);
    label.appendChild(document.createTextNode(" " + opt));
    box.appendChild(label);
  });
}

async function loadOptions() {
  const r = await fetch("/api/skills", { cache: "no-store" });
  const d = await r.json();
  fillStarters(d.starters, d.excludes);
  fillChecklist("f-gates", d.gates, d.gates);
  fillChecklist("f-skills", d.skills, d.defaults);
}

document.getElementById("btn-generate").addEventListener("click", async () => {
  const r = await fetch("/api/task", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(buildBody()) });
  const d = await r.json();
  document.getElementById("task-out").textContent = JSON.stringify(d.ok === false ? { error: d.error } : d.task, null, 2);
  poll();
});

showPage(0);
loadOptions().catch(err => { document.getElementById("task-out").textContent = "could not load options: " + err; });
setInterval(poll, 3000);
poll();
