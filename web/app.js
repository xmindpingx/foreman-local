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

document.getElementById("btn-generate").addEventListener("click", async () => {
  const body = {
    task: document.getElementById("f-slug").value,
    goal: document.getElementById("f-goal").value,
    constraints: document.getElementById("f-constraints").value.split("\n").map(s => s.trim()).filter(Boolean),
    acceptance_criteria: document.getElementById("f-criteria").value.split("\n").map(s => s.trim()).filter(Boolean),
    context_files: document.getElementById("f-context").value.split("\n").map(s => s.trim()).filter(Boolean),
    build: document.getElementById("f-build").value,
    lint: document.getElementById("f-lint").value,
    test: document.getElementById("f-test").value,
    max_fix_attempts: parseInt(document.getElementById("f-attempts").value) || 3,
    cloud_escalation: document.getElementById("f-cloud").value.trim().toLowerCase() !== "no",
    vision_audit: document.getElementById("f-vision").value.trim().toLowerCase() !== "no",
    overnight_autonomy: document.getElementById("f-autonomy").value.trim().toLowerCase() !== "no",
    target_branch: document.getElementById("f-branch").value || "main",
  };
  const r = await fetch("/api/task", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  document.getElementById("task-out").textContent = JSON.stringify(d.task, null, 2);
  poll();
});

setInterval(poll, 3000);
poll();
