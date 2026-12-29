/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const state = {
  skills: [], targets: {}, sources: [], removed: [],
  use: {},                                // tools to import into; remembered in the browser
  selected: new Set(), open: new Set(), lastBlocked: new Set(),
  view: "list",
};

const BASE = '/api/skills', at = (...parts) => [BASE, ...parts.map(encodeURIComponent)].join('/');

function say(text, kind) { const el = $("msg"); el.textContent = text; el.className = kind || ""; }
const short = (p) => p.replace(/^(\/Users\/[^/]+|\/home\/[^/]+|\/root)(?=\/)/, "~");
const activeTargets = () => Object.keys(state.targets).filter((k) => state.use[k]);
const has = (key, id) => new Set((state.targets[key] || {}).installed || []).has(id);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

function renderDest() {
  const box = $("dest");
  box.replaceChildren();
  for (const [key, t] of Object.entries(state.targets)) {
    const label = el("label", state.use[key] ? "on" : "");
    const cb = document.createElement("input");
    cb.type = "checkbox"; cb.checked = state.use[key];
    cb.onchange = () => { state.use[key] = cb.checked; try { localStorage.setItem('skillTools', JSON.stringify(state.use)); } catch (e) {} renderAll(); };
    const txt = el("span");
    txt.append(el("span", "t-name", window.t("install_into", { tool: t.label })),
               el("span", "t-meta", window.t("present", { dir: short(t.dir), n: t.installed.length })));
    if (!t.found) txt.append(el("span", "t-meta", window.t("tool_missing")));
    label.append(cb, txt);
    box.append(label);
  }
}

function visible() {
  const q = $("search").value.trim().toLowerCase();
  const src = $("source").value, cat = $("category").value;
  const status = $("status").value, risk = $("risk").value;
  const rec = $("recOnly").checked;
  const act = activeTargets();
  return state.skills.filter((s) => {
    if (src && s.source !== src) return false;
    if (cat && s.category !== cat) return false;
    if (risk && s.risk !== risk) return false;
    if (rec && !s.recommended) return false;
    if (status !== "all" && act.length) {
      const all = act.every((k) => has(k, s.id));
      if (status === "installed" ? !all : all) return false;
    }
    return !q || (s.id + " " + s.description).toLowerCase().includes(q);
  });
}

function renderMap(items) {
  skillMap.draw({
    skills: items, total: state.skills.length,
    toolsOf: (id) => Object.keys(state.targets).filter((k) => has(k, id)).map((k) => state.targets[k].label),
    show: (id) => { $("search").value = id; state.open.add(id); setView("list"); $("pick-" + id)?.focus(); },
  }, !!$("search").value.trim());
}
function setView(view) {
  state.view = view;
  try { localStorage.setItem("skillView", view); } catch (e) {}
  renderList();
  if (view === "files") agentFiles.show();
}

function renderList() {
  const list = $("list");
  const items = visible(), map = state.view === "map", files = state.view === "files";
  document.body.classList.toggle("show-files", files);
  list.hidden = map || files; $("map").hidden = !map; $("files").hidden = $("filesHint").hidden = !files;
  $("viewList").setAttribute("aria-pressed", !map && !files); $("viewMap").setAttribute("aria-pressed", map); $("viewFiles").setAttribute("aria-pressed", files);
  if (map) renderMap(items);
  $("count").textContent = t("shown_of", { shown: items.length, total: state.skills.length });
  list.replaceChildren();
  if (!state.skills.length) {
    const box = el("div", "state");
    box.append(el("h2", null, t("no_skills")), el("p", null, t("no_skills_text")));
    list.append(box);
  } else if (!items.length) list.append(el("div", "state", t("no_skill_match")));
  for (const s of items) {
    const sel = state.selected.has(s.id);
    const card = el("div", "ds-card skill" + (sel ? " selected" : "") + (state.open.has(s.id) ? " open" : ""));
    const head = el("div", "head");
    const cb = document.createElement("input");
    cb.type = "checkbox"; cb.checked = sel; cb.id = "pick-" + s.id;
    cb.onchange = () => { cb.checked ? state.selected.add(s.id) : state.selected.delete(s.id); card.classList.toggle("selected", cb.checked); updateBar(); };
    const grow = el("div", "grow");
    const name = el("label", "id", s.id);
    name.htmlFor = cb.id;
    grow.append(name);
    if (s.recommended) {
      const star = el("span", "pill star", t("recommended"));
      star.title = s.recommended;
      grow.append(star);
    }
    grow.append(...[...new Set([s.source, s.category])].map((text) => el("span", "pill", text)));
    grow.append(el("span", "pill " + (s.risk ? (s.risk === "clean" ? "ok" : s.risk) : "pending"),
      t({ clean: "scan_clean", warn: "scan_warn", block: "scan_block" }[s.risk] || "scanning")));
    for (const [key, t] of Object.entries(state.targets)) {
      if (has(key, s.id)) grow.append(el("span", "pill ok", window.t("tool_installed", { tool: t.label })));
    }
    const view = el("button", "ds-btn ds-btn--ghost ds-btn--sm", t(state.open.has(s.id) ? "hide_details" : "view_details"));
    view.onclick = () => { state.open.has(s.id) ? state.open.delete(s.id) : state.open.add(s.id); renderList(); };
    head.append(cb, grow, view);
    card.append(head, el("div", "desc", s.description || t("no_description")));
    if (s.recommended) card.append(el("div", "why", t("why", { text: s.recommended })));

    if (state.open.has(s.id)) {
      const box = el("div");
      card.append(box);
      const pre = el("pre", "preview", t("loading"));
      Promise.all([server.get(at(s.id)), server.get(at(s.id, "scan"))])
        .then(([d, scan]) => {
          box.append(findingsEl(scan));
          pre.textContent = d.content + `\n\n--- ${t("files")} ---\n` + d.files.join("\n");
          box.append(pre);
          const act = el("div", "actions");
          const button = (icon, text, title, act_) => {
            const b = el("button", "ds-btn ds-btn--outline ds-btn--sm");
            b.type = "button"; b.innerHTML = ui.icon(icon, "ico--16") + `<span>${ui.esc(text)}</span>`;
            b.setAttribute("aria-label", title); b.onclick = act_;
            act.append(b);
          };
          if (s.editable) button("edit", t("edit"), t("skill_edit", { id: s.id }), () => editSkill(d));
          button("trash", t("remove_from_catalog"), t("remove_title", { id: s.id }), () => removeSkill(s.id));
          box.prepend(act);
        })
        .catch((e) => { pre.textContent = t("could_not_load", { error: e.message }); box.append(pre); });
    }
    list.append(card);
  }
  updateBar();
}

function findingsEl(report) {
  const wrap = el("div", "findings");
  if (!report.findings.length) {
    wrap.append(el("div", "okmsg", t("found_none", { n: report.files_scanned })));
    return wrap;
  }
  const note = [t("found_counts", report.counts)];
  if (report.verdict === "block") note.push(t("found_block"));
  if (report.verdict === "warn") note.push(t("found_warn"));
  if (report.truncated) note.push(t("found_truncated"));
  wrap.append(el("div", "note", note.join(" ")));
  for (const f of report.findings) {
    const row = el("div", "f");
    const hard = f.severity === "critical" || f.severity === "high";
    row.append(el("span", "pill " + (hard ? "block" : f.severity === "medium" ? "warn" : ""), t("sev_" + f.severity)),
               el("span", "where", ` ${f.file}${f.line ? ":" + f.line : ""} `),
               document.createTextNode(f.message));
    if (f.snippet) row.append(el("code", null, f.snippet));
    wrap.append(row);
  }
  return wrap;
}

function updateBar() {
  const n = state.selected.size;
  const act = activeTargets();
  const names = act.map((k) => state.targets[k].label).join(" + ");
  $("import").disabled = n === 0 || act.length === 0;
  $("uninstall").disabled = ![...state.selected].some((id) => act.some((k) => has(k, id)));
  $("import").textContent = !act.length ? t("pick_destination") : n ? t("import_n", { n, tools: names }) : t("import");
}

function renderAll() { renderDest(); renderList(); }

async function loadTargets() {
  state.targets = await server.get(BASE + "/targets");
  let chosen = {};
  try { chosen = JSON.parse(localStorage.getItem('skillTools')) || {}; } catch (e) {}
  // The other tools also read the folders of these three, so they start unticked.
  for (const [key, tool] of Object.entries(state.targets)) state.use[key] = chosen[key] ?? (tool.found && ['claude', 'codex', 'hermes'].includes(key));
}
async function loadSkills() {
  state.skills = (await server.get(BASE)).skills;
  const rec = state.skills.some((s) => s.recommended);
  $("recRow").hidden = $("selectRec").hidden = !rec;
}

async function pollScan() {
  try {
    const st = await server.get(BASE + "/scan/status");
    const v = st.verdicts;
    $("scanbar").textContent = st.done
      ? (st.total ? t("scan_done", v) : "")
      : t("scan_running", { done: st.scanned, total: st.total });
    await loadSkills();
    renderList();
    if (!st.done) setTimeout(pollScan, 2500);
  } catch (e) { $("scanbar").textContent = t("scan_unavailable", { error: e.message }); }
}

async function removeSkill(id) {
  if (!(await ui.confirm({ title: t("remove_title", { id }), body: t("remove_body"), action: t("remove"), danger: true }))) return;
  try {
    await server.remove(at(id));
    state.selected.delete(id); state.open.delete(id);
    await Promise.all([loadSkills(), loadFilters()]);
    renderList();
    say(t("removed", { id }), "ok");
  } catch (e) { say(t("remove_failed", { error: e.message }), "err"); }
}

function describe(r, labels) {
  const parts = Object.entries(r.targets).map(([k, r]) => {
    const name = labels[k];
    if (r.status === "installed") return `${name}: ${t(r.backup ? "st_backup" : "st_installed")}`;
    if (r.status === "exists") return `${name}: ${t("st_exists")}`;
    return `${name}: ${r.detail || r.status}`;
  });
  return `${r.id}${r.overridden ? ` (${t("scan_block")})` : r.verdict === "warn" ? ` (${t("scan_warn")})` : ""}: ${parts.join("; ")}`;
}

async function doImport() {
  const ids = [...state.selected];
  const targets = activeTargets();
  if (!ids.length || !targets.length) return;
  const replace = $("replace").checked;
  const labels = Object.fromEntries(Object.entries(state.targets).map(([k, t]) => [k, t.label]));
  const byId = Object.fromEntries(state.skills.map((s) => [s.id, s]));
  let allow = [];
  if ($("allowBlocked").checked) {
    allow = ids.filter((i) => (byId[i] || {}).risk === "block" || state.lastBlocked.has(i));
    if (allow.length && !(await ui.confirm({ title: t("override_title"), body: allow.join("\n") + "\n\n" + t("override_body"), action: t("install_anyway"), danger: true }))) return;
  }
  if (replace) {
    const clash = ids.filter((i) => targets.some((k) => has(k, i))).length;
    if (clash && !(await ui.confirm({ title: t("replace_title", { n: clash }), body: t("replace_body"), action: t("replace") }))) return;
  }
  $("import").disabled = true;
  say(t("importing"));
  try {
    const out = await server.post(BASE + "/import", { ids, targets, replace, allow_blocked: allow });
    const lines = [];
    state.lastBlocked = new Set();
    let installed = 0, bad = false;
    for (const r of out.results) {
      if (r.status === "ok") {
        const sts = Object.values(r.targets).map((t) => t.status);
        installed += sts.filter((s) => s === "installed").length;
        if (sts.some((s) => s === "error" || s === "name-conflict")) bad = true;
        lines.push(describe(r, labels));
        if (sts.every((s) => s === "installed" || s === "exists")) state.selected.delete(r.id);
        if (r.verdict === "warn") state.open.add(r.id);
      } else if (r.status === "blocked") {
        bad = true; state.lastBlocked.add(r.id); state.open.add(r.id);
        lines.push(`${r.id}: ${t("blocked_line")}`);
        $("override").classList.add("show");
      } else {
        bad = true;
        lines.push(`${r.id}: ${r.detail || r.status}`);
      }
    }
    say(t("installs_done", { n: installed }) + "\n" + lines.join("\n"), bad ? "err" : "ok");
    $("allowBlocked").checked = false;
    await loadTargets();
    renderAll();
  } catch (e) {
    say(t("import_failed", { error: e.message }), "err");
    updateBar();
  }
}

async function doUninstall() {
  const targets = activeTargets(), ids = [...state.selected].filter((id) => targets.some((k) => has(k, id)));
  if (!(await ui.confirm({ title: t("uninstall_title", { n: ids.length }), body: ids.join("\n") + "\n\n" + t("uninstall_body"), action: t("uninstall"), danger: true }))) return;
  $("uninstall").disabled = true;
  try {
    const { results } = await server.post(BASE + "/uninstall", { ids, targets });
    const text = { uninstalled: t("st_uninstalled"), link: t("st_link") };
    const lines = results.map((r) => `${r.id}: ` + Object.entries(r.targets).filter(([, r]) => r.status !== "missing")
      .map(([k, r]) => `${state.targets[k].label}: ${text[r.status] || r.detail || r.status}`).join("; "));
    const all = results.flatMap((r) => Object.values(r.targets).map((x) => x.status));
    await loadTargets();
    for (const id of ids) if (!targets.some((k) => has(k, id))) state.selected.delete(id);
    renderAll();
    say(t("uninstalls_done", { n: all.filter((s) => s === "uninstalled").length }) + "\n" + lines.join("\n"),
      all.every((s) => ["uninstalled", "missing"].includes(s)) ? "ok" : "err");
  } catch (e) { say(t("uninstall_failed", { error: e.message }), "err"); updateBar(); }
}

/* What the server found in one skill of one tool, as a line of text. */
const SYNC = {
  new: "sync_take", edited: "sync_take", outdated: "sync_give", own_changes: "sync_keep", differs: "sync_differs",
  collected: "sync_taken", updated: "sync_given", blocked: "blocked_line", invalid: "sync_invalid",
};
async function doSync() {
  const targets = activeTargets();
  if (!targets.length) { say(t("pick_destination"), "err"); return; }
  const lines = (items, key) => items.filter((i) => SYNC[i[key]] || SYNC[i.state]).map((i) => `${i.id} (${state.targets[i.tool].label}): ${t(SYNC[i[key]] || SYNC[i.state])}`);
  $("sync").disabled = true;
  try {
    const { items } = await server.get(BASE + "/sync", { targets: targets.join(",") });
    if (!items.some((i) => ["new", "edited", "outdated"].includes(i.state))) {
      say([t("sync_nothing"), ...lines(items, "state")].join("\n"), "ok");
    } else if (await ui.confirm({ title: t("sync"), body: t("sync_body") + "\n\n" + lines(items, "state").join("\n"), action: t("sync_do") })) {
      say(t("loading"));
      const done = (await server.post(BASE + "/sync", { targets })).items;
      await reload();
      const bad = done.some((i) => !["collected", "updated", "same", "left"].includes(i.result));
      const changed = done.filter((i) => i.result !== "same");
      say([t("sync_done", { n: done.filter((i) => ["collected", "updated"].includes(i.result)).length }), ...lines(changed, "result")].join("\n"), bad ? "err" : "ok");
    }
  } catch (e) { say(t("sync_failed", { error: e.message }), "err"); } finally { $("sync").disabled = false; }
}

function fillFilter(select, options) {
  const chosen = select.value;
  select.length = 1; // keep "all"
  for (const [value, text] of options) select.add(new Option(text, value));
  select.value = chosen;
  if (select.selectedIndex < 0) select.selectedIndex = 0;
}
function renderSources() {
  $("refresh").hidden = !state.sources.some((s) => s.kind === "git");
  $("sources").replaceChildren(...state.sources.map((s) => {
    const b = el("button", "ds-btn ds-btn--outline ds-btn--sm");
    b.type = "button";
    b.innerHTML = ui.icon("trash", "ico--16") + `<span>${ui.esc(s.label)} (${s.skills})</span>`;
    b.setAttribute("aria-label", t("forget_source", { label: s.label }));
    b.onclick = () => forget(s);
    return b;
  }));
}
function renderRemoved() {
  $("removedBox").hidden = !state.removed.length;
  $("removed").replaceChildren(...state.removed.map((id) => {
    const b = el("button", "ds-btn ds-btn--outline ds-btn--sm");
    b.type = "button";
    b.innerHTML = ui.icon("refresh", "ico--16") + `<span>${ui.esc(id)}</span>`;
    b.setAttribute("aria-label", t("bring_back", { id }));
    b.onclick = async () => {
      try { await server.post(`${BASE}/removed/${encodeURIComponent(id)}/restore`); } catch (e) { addMsg(t("add_failed", { error: e.message }), true); return; }
      addMsg("");
      await reload();
    };
    return b;
  }));
}
async function forget(source) {
  if (!(await ui.confirm({ title: t("forget_source", { label: source.label }), body: t("forget_body"), action: t("remove"), danger: true }))) return;
  try { await server.remove(at("sources", source.id)); } catch (e) { addMsg(t("remove_failed", { error: e.message }), true); return; }
  await reload();
}
function addMsg(text, bad) { const m = $("addMsg"); m.hidden = !text; m.textContent = text; m.className = "add-msg" + (bad ? " ds-error" : ""); }
async function reload() {
  await Promise.all([loadSkills(), loadFilters(), loadTargets()]);
  state.selected = new Set(state.skills.filter((s) => state.selected.has(s.id)).map((s) => s.id));
  renderAll();
  pollScan();
}
/* Filters left on would hide what was just added. */
function showAll() {
  for (const id of ["search", "source", "category", "risk"]) $(id).value = "";
  $("status").value = "all"; $("recOnly").checked = false;
}
async function add(path, body) {
  $("linkBtn").disabled = $("skillFile").disabled = $("ownBtn").disabled = true;
  addMsg(t("loading"));
  try {
    const item = await body();
    const done = await server.post(BASE + path, item).catch(async (e) => {
      if (e.status !== 409 || !item.filename) throw e;
      if (!(await ui.confirm({ title: t("replace_upload", { name: item.filename }), body: t("replace_upload_body"), action: t("replace") }))) return null;
      return server.post(BASE + path, { ...item, replace: true });
    });
    if (!done) { $("linkForm").reset(); addMsg(""); return; }
    $("linkForm").reset();
    showAll();
    await reload();
    addMsg(t("added_n", { n: done.skills }));
  } catch (e) { addMsg(t("add_failed", { error: e.message }), true); } finally { $("linkBtn").disabled = $("skillFile").disabled = $("ownBtn").disabled = false; }
}
async function loadFilters() {
  const [cats, srcs, removed] = await Promise.all([server.get(BASE + "/categories"), server.get(BASE + "/sources"), server.get(BASE + "/removed")]);
  state.sources = srcs;
  state.removed = Object.keys(removed).filter((id) => srcs.some((s) => s.id === removed[id].source)).sort();
  renderRemoved();
  fillFilter($("source"), srcs.filter((s) => s.skills).map((s) => [s.id, `${s.label} (${s.skills})`]));
  renderSources();
  fillFilter($("category"), Object.keys(cats).sort().map((c) => [c, `${c} (${cats[c]})`]));
}

async function init() {
  try { const last = localStorage.getItem("skillView"); if (["map", "files"].includes(last)) state.view = last; } catch (e) {}
  try {
    await Promise.all([loadSkills(), loadFilters(), loadTargets()]);
    $("addBox").open = !state.skills.length;
    renderAll();
    if (state.view === "files") agentFiles.show();
    pollScan();
  } catch (e) {
    $("list").replaceChildren(el("div", "state", t("skills_failed", { error: e.message })));
  }
}

for (const id of ["search"]) $(id).oninput = renderList;
for (const id of ["source", "category", "status", "risk", "recOnly"]) $(id).onchange = renderList;
$("import").onclick = doImport;
$("uninstall").onclick = doUninstall;
$("sync").onclick = doSync;
$("viewList").onclick = () => setView("list");
$("viewMap").onclick = () => setView("map");
$("viewFiles").onclick = () => setView("files");
$("selectVisible").onclick = () => { for (const s of visible()) state.selected.add(s.id); renderList(); };
$("selectRec").onclick = () => {
  const act = activeTargets();
  let n = 0;
  for (const s of state.skills) {
    if (s.recommended && s.risk !== "block" && !act.every((k) => has(k, s.id))) { state.selected.add(s.id); n++; }
  }
  say(n ? t("rec_selected", { n }) : t("rec_none"), "ok");
  renderList();
};
$("clearSel").onclick = () => { state.selected.clear(); renderList(); };
$("linkForm").onsubmit = (e) => { e.preventDefault(); add("/sources", async () => ({ url: $("link").value.trim() })); };
$("skillFile").onchange = (e) => {
  const file = e.target.files[0];
  if (file) add("/upload", async () => ({ filename: file.name, data: await ui.base64(file) }));
};
/* The description goes into the header as a block, so no character in it needs care. */
const skillText = (name, about, steps) => `---\nname: ${name}\ndescription: >-\n  ${about.replace(/\s+/g, " ")}\n---\n\n${steps}\n`;
async function writeSkill() {
  let done, name;
  const ok = await ui.form({
    title: t("skill_new"), action: t("skill_add"),
    body: `<label class="ds-field"><span class="ds-label">${ui.esc(t("skill_name"))}</span><input class="ds-input" name="skill" placeholder="weekly-report" pattern="[a-z][a-z0-9]*(-[a-z0-9]+)*" maxlength="60" title="${ui.esc(t("skill_name_rule"))}" autocomplete="off" autocapitalize="none" spellcheck="false" required autofocus><span class="ds-hint">${ui.esc(t("skill_name_rule"))}</span></label>
      <label class="ds-field"><span class="ds-label">${ui.esc(t("skill_when"))}</span><textarea class="ds-textarea" name="about" rows="2" maxlength="1000" required></textarea></label>
      <label class="ds-field"><span class="ds-label">${ui.esc(t("skill_steps"))}</span><textarea class="ds-textarea skill-text" name="steps" required></textarea></label>`,
    async submit(form) {
      name = form.skill.value;
      if (!form.about.value.trim() || !form.steps.value.trim()) return t("err_text_empty");
      const text = skillText(name, form.about.value.trim(), form.steps.value.trim());
      done = await server.post(BASE + "/upload", { filename: "SKILL.md", data: await ui.base64(new Blob([text])) });
    },
  });
  if (!ok) return;
  showAll();
  await reload();
  for (const s of state.skills) if (s.source === done.id) state.selected.add(s.id);
  setView("list");
  say(t("skill_added", { name }), "ok");
}
async function editSkill(skill) {
  const id = skill.id;
  const ok = await ui.form({
    title: t("skill_edit", { id }), action: t("save"),
    body: `<label class="ds-field"><span class="ds-label">SKILL.md</span><textarea class="ds-textarea skill-text skill-text--tall" name="text" spellcheck="false" required autofocus></textarea><span class="ds-hint">${ui.esc(t("skill_edit_hint"))}</span></label>`,
    ready: (form) => { form.text.value = skill.content; form.text.setSelectionRange(0, 0); form.closest("dialog").classList.add("ds-dialog--wide"); },
    submit: async (form) => { await server.put(at(id), { text: form.text.value, version: skill.version }); },
  });
  if (!ok) return;
  await reload();
  const used = Object.keys(state.targets).some((k) => has(k, id));
  say(t(used ? "skill_saved_sync" : "skill_saved", { id }), "ok");
}
$("newSkill").onclick = writeSkill;
$("ownBtn").onclick = () => add("/own", async () => ({}));
$("refresh").onclick = async () => {
  say(t("updating"));
  try {
    const r = await server.post(BASE + "/refresh");
    await Promise.all([loadSkills(), loadFilters(), loadTargets()]);
    renderAll();
    pollScan();
    const failed = r.sources.filter((s) => !s.ok).map((s) => `${s.id}: ${s.detail}`);
    say(t("in_catalog", { n: r.skills }) + (failed.length ? "\n" + t("failed_list", { list: failed.join("; ") }) : ""), failed.length ? "err" : "ok");
  } catch (e) { say(t("update_failed", { error: e.message }), "err"); }
};
document.addEventListener("keydown", (e) => {
  if (e.key === "/" && !["INPUT", "SELECT"].includes(document.activeElement.tagName)) { e.preventDefault(); $("search").focus(); }
});
i18n.ready.then(init);
