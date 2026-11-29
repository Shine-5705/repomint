const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function md(src) {
  const out = []; let inCode = false, code = [], list = false;
  const inline = t => esc(t).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/\*([^*]+)\*/g, "<i>$1</i>");
  for (const line of src.split("\n")) {
    if (line.startsWith("```")) { if (inCode) { out.push(`<pre><code>${esc(code.join("\n"))}</code></pre>`); code = []; } inCode = !inCode; continue; }
    if (inCode) { code.push(line); continue; }
    if (/^\s*- /.test(line)) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(line.replace(/^\s*- /, ""))}</li>`); continue; }
    if (list && !/^\s{2,}/.test(line)) { out.push("</ul>"); list = false; }
    if (line.startsWith("## ")) out.push(`<h2>${inline(line.slice(3))}</h2>`);
    else if (line.startsWith("> ") || line === ">") out.push(`<blockquote>${inline(line.slice(2))}</blockquote>`);
    else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  return out.join("\n");
}
const diffHtml = p => `<pre class="diff">${p.split("\n").map(l => {
  const c = l.startsWith("+") && !l.startsWith("+++") ? "add" : l.startsWith("-") && !l.startsWith("---") ? "del" : l.startsWith("@@") ? "hunk" : "";
  return `<span class="${c}">${esc(l)}</span>`; }).join("\n")}</pre>`;
function bars(title, obj) {
  const entries = Object.entries(obj).sort((a, b) => b[1] - a[1]); const max = Math.max(1, ...entries.map(e => e[1]));
  return `<div class="card dist"><h4>${esc(title)}</h4>${entries.map(([k, v]) => `<div class="bar"><span class="lab" title="${esc(k)}">${esc(k)}</span><span class="track"><span class="fill" style="width:${100 * v / max}%"></span></span><span class="n">${v}</span></div>`).join("")}</div>`;
}
Promise.all([fetch("data/summary.json").then(r => r.json()), fetch("data/tasks.json").then(r => r.json())]).then(([S, T]) => {
  const m = S.metrics, run = S.run, sc = S.selfcheck;
  const gen = run.targets.reduce((a, t) => a + Object.entries(t.gates.generated).filter(([k]) => k.endsWith("_validated_attempts")).reduce((x, [, v]) => x + v, 0), 0);
  $("#stats").innerHTML = [
    [m.n_tasks, "validated tasks"], [run.targets.length, "repositories"], [gen, "candidates put through the gates"],
    [sc ? `${sc.reference_resolved}/${sc.n}` : "–", "reference solutions resolve"], [sc ? `${sc.null_resolved}/${sc.n}` : "–", "no-op patches resolve (must be 0)"]
  ].map(([b, s]) => `<div class="stat"><b>${b}</b><span>${s}</span></div>`).join("");
  $("#fingerprint").textContent = `seed ${run.seed} · fingerprint ${run.fingerprint.slice(0, 16)} · ${run.wall_seconds}s wall time${S.reproducibility ? ` · same-seed re-mint: ${S.reproducibility.identical}/${S.reproducibility.compared} tasks identical (${S.reproducibility.targets.join(", ")})` : ""}`;
  $("#funnel").innerHTML = `<table><thead><tr><th>Repository</th><th>Base commit</th><th class="num">Stable tests</th><th class="num">Candidates tried</th><th class="num">Accepted</th><th>Rejected because</th></tr></thead><tbody>${run.targets.map(t => {
    const g = t.gates; const tried = Object.entries(g.generated).filter(([k]) => k.endsWith("_validated_attempts")).reduce((x, [, v]) => x + v, 0);
    const acc = Object.values(g.accepted).reduce((a, b) => a + b, 0);
    const why = Object.entries(g.rejected).map(([k, v]) => `${esc(k)}: ${v}`).join("<br>") || "–";
    return `<tr><td><b>${esc(t.target)}</b><br><span class="reasons">${esc(t.repo)}</span></td><td><code>${esc(t.base_commit.slice(0, 10))}</code></td><td class="num">${t.stable_passing_tests}${t.flaky_tests.length ? `<br><span class="reasons">${t.flaky_tests.length} flaky dropped</span>` : ""}</td><td class="num">${tried}</td><td class="num">${acc}</td><td class="reasons">${why}</td></tr>`; }).join("")}</tbody></table>`;
  if (sc) $("#selfcheck").innerHTML = `<b>Grader self-check.</b> Applying each task's reference solution with the bundled grader resolved <b>${sc.reference_resolved} of ${sc.n}</b> tasks; submitting an empty patch resolved <b>${sc.null_resolved}</b>. A task only counts as valid when the first number is all of them and the second is zero.`;
  $("#dists").innerHTML = bars("Repository", m.by_repo) + bars("Strategy", m.by_kind) + bars("Heuristic tier", m.by_tier) + bars("Location hint", m.by_hint_level) + (Object.keys(m.mutation_operators).length ? bars("Defect operator", m.mutation_operators) : "");
  $("#varmetrics").innerHTML = [["unique functions/commits", m.unique_symbols], ["unique files", m.unique_files], ["strategy entropy", m.entropy_bits.kind + " bits"], ["mean issue-text Jaccard", m.statement_jaccard_mean], ["median solution size", m.patch_lines_median + " lines"], ["median fail-to-pass tests", m.fail_to_pass_median]].map(([k, v]) => `<div>${esc(k)}: <b>${esc(v)}</b></div>`).join("");
  const repoSel = $("#f-repo"); Object.keys(m.by_repo).sort().forEach(r => repoSel.insertAdjacentHTML("beforeend", `<option>${esc(r)}</option>`));
  const render = () => {
    const R = $("#f-repo").value, K = $("#f-kind").value, D = $("#f-tier").value, Q = $("#f-q").value.toLowerCase();
    const rows = T.filter(t => (!R || t.repo_name === R) && (!K || t.kind === K) && (!D || t.difficulty.tier === D) && (!Q || (t.symbol + t.problem_statement).toLowerCase().includes(Q)));
    $("#list").innerHTML = rows.map(t => `<li data-id="${esc(t.instance_id)}"><div class="t">${esc(t.problem_statement.split("\n")[0].replace(/^## /, ""))}</div><div class="m"><span class="pill">${esc(t.repo_name)}</span><span class="pill">${esc(t.kind)}</span><span class="pill ${esc(t.difficulty.tier)}">${esc(t.difficulty.tier)}</span></div></li>`).join("") || `<li class="muted">No tasks match.</li>`;
    $("#list").querySelectorAll("li[data-id]").forEach(li => li.onclick = () => show(li.dataset.id));
  };
  const show = id => {
    const t = T.find(x => x.instance_id === id); $("#list").querySelectorAll("li").forEach(li => li.classList.toggle("on", li.dataset.id === id));
    const res = v => v === true ? '<span class="ok">resolved</span>' : v === false ? '<span class="no">not resolved</span>' : "–";
    $("#detail").innerHTML = `<p class="muted" style="margin:0;font-family:var(--mono);font-size:12px">${esc(t.instance_id)}</p>
      <div class="meta"><div>Strategy<b>${esc(t.kind)}${t.operator ? " · " + esc(t.operator) : ""}</b></div><div>Target<b>${esc(t.symbol)}</b></div><div>Fail→pass / pass→pass<b>${t.FAIL_TO_PASS.length} / ${t.n_pass_to_pass}</b></div><div>Reference / no-op<b>${res(t.reference_resolved)} / ${res(t.null_resolved)}</b></div></div>
      <div class="tabs"><button class="on" data-tab="issue">Issue</button><button data-tab="sol">Reference solution</button><button data-tab="brk">How the task is set up</button><button data-tab="tests">Hidden tests</button></div>
      <div id="tab"></div>`;
    const tabs = { issue: `<div class="md">${md(t.problem_statement)}</div>`, sol: diffHtml(t.patch), brk: diffHtml(t.broken_patch),
      tests: `<pre>${esc(t.FAIL_TO_PASS.join("\n"))}</pre><p class="muted">Plus ${t.n_pass_to_pass} pass-to-pass tests that must not regress. Repo: ${esc(t.repo)} @ <code>${esc(t.base_commit.slice(0, 10))}</code> · license ${esc(t.license)}</p>` };
    $("#tab").innerHTML = tabs.issue;
    $("#detail").querySelectorAll(".tabs button").forEach(b => b.onclick = () => { $("#detail").querySelectorAll(".tabs button").forEach(x => x.classList.toggle("on", x === b)); $("#tab").innerHTML = tabs[b.dataset.tab]; });
  };
  ["#f-repo", "#f-kind", "#f-tier", "#f-q"].forEach(s => $(s).addEventListener("input", render));
  render(); if (T.length) show(T[0].instance_id);
});
