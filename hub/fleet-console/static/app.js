"use strict";
/* SDV Fleet Console. All server text is escaped by the html`` helper before it reaches the page. */

const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
const raw = s => new Safe(s);
const flat = v => Array.isArray(v) ? v.map(flat).join("") : v instanceof Safe ? v.s : v === false || v == null ? "" : esc(v);
const html = (parts, ...vals) => new Safe(parts.reduce((out, p, i) => out + p + (i < vals.length ? flat(vals[i]) : ""), ""));
const $ = (sel, el = document) => el.querySelector(sel);

const ui = { session: sessionStorage.getItem("sid"), data: null, page: "", tab: "app", sel: { name: "", version: "", file: "", vehicles: new Set() },
             drawer: null, search: "", sig: "", timer: null, busy: false };

async function api(method, path, body) {
  const res = await fetch("/api/" + path, { method, headers: { "Content-Type": "application/json", Authorization: "Bearer " + (ui.session || "") },
                                            body: method === "GET" ? undefined : JSON.stringify(body || {}) });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "login") { signOut(); }
  if (!res.ok) throw Object.assign(new Error(data.error || "Request failed"), { data });
  return data;
}

function toast(text, bad) {
  const el = document.createElement("div");
  el.className = "toast" + (bad ? " bad" : "");
  el.textContent = text;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), bad ? 7000 : 3500);
}

const ago = t => {
  if (!t) return "never";
  const s = Math.max(0, (Date.now() - t) / 1000);
  return s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : `${Math.floor(s / 86400)} d ago`;
};
const when = t => t ? new Date(t).toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—";
const size = b => b > 1e9 ? (b / 1e9).toFixed(2) + " GB" : (b / 1e6).toFixed(0) + " MB";

const STATUS_TONE = { recommended: "ok", available: "info", test: "violet", superseded: "" };
const ACTION = { finished: ["Installed", "ok"], error: ["Failed", "bad"], canceled: ["Withdrawn", ""], canceling: ["Withdrawing", "warn"],
                 running: ["In progress", "info"], pending: ["In progress", "info"], retrieved: ["Received", "info"],
                 downloaded: ["Downloaded", "info"], download: ["Downloading", "info"], warning: ["Warning", "warn"], wait_for_confirmation: ["Waiting", "warn"] };
const badge = (text, tone) => html`<span class="badge ${tone || ""}">${text}</span>`;
const actionBadge = a => { const [t, c] = ACTION[a.status] || [a.status, ""]; return badge(t, c); };
const appInfo = n => ui.data.apps.find(a => a.name === n);
const latestApp = n => appInfo(n)?.versions.find(v => v.status === "recommended")?.version;
const latestOs = () => ui.data.os.find(o => o.status === "recommended")?.version;
const outdated = v => Object.entries(v.apps).filter(([n, ver]) => latestApp(n) && latestApp(n) !== ver);

const ICON = {
  overview: "M3 13h8V3H3zM13 21h8V11h-8zM3 21h8v-6H3zM13 3v6h8V3z",
  registry: "M5 17h14M6 17v2M18 17v2M4 13l2-6h12l2 6v4H4zM7.500 14h.01M16.500 14h.01",
  software: "M12 3 3 8l9 5 9-5zM3 13l9 5 9-5M3 17.5l9 5 9-5",
  updates: "M12 16V4M7 9l5-5 5 5M5 20h14",
  activity: "M3 12h4l3-8 4 16 3-8h4",
  state: "M4 6h10M4 12h16M4 18h7M17 4v4M9 10v4M14 16v4",
  owners: "M16 20v-1.500a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4V20M9.500 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM21 20v-1.500a4 4 0 0 0-3-3.800M15.500 4.200a3.500 3.500 0 0 1 0 6.600",
};
const icon = n => raw(`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICON[n]}"/></svg>`);
const logo = raw(`<svg viewBox="0 0 40 40" aria-hidden="true"><defs><linearGradient id="lm" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#2f6bff"/><stop offset="1" stop-color="#12b5cb"/></linearGradient></defs><rect width="40" height="40" rx="11" fill="url(#lm)"/><path d="M9 25c3-9 7-12 11-12s8 3 11 12" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/><circle cx="12" cy="27" r="3" fill="#fff"/><circle cx="28" cy="27" r="3" fill="#fff"/><circle cx="20" cy="13" r="3" fill="#fff"/></svg>`);

function ring(done, total, color) {
  const d = total ? (done / total) * 163.4 : 0;
  return raw(`<svg class="ring" viewBox="0 0 62 62" style="--c:${color};--d:${d.toFixed(1)}" aria-hidden="true"><circle class="t" cx="31" cy="31" r="26"/>${d ? '<circle class="v" cx="31" cy="31" r="26"/>' : ""}</svg>`);
}

/* Software delivery path. Packets move along the links only while an update is under way. */
function flowGraphic() {
  const d = ui.data, active = d.vehicles.filter(v => v.active), publishing = d.jobs.some(j => j.status === "running");
  const online = d.vehicles.filter(v => v.online).length;
  const nodes = [
    [10, "Release store", `${d.os.length} OS · ${d.apps.length} apps`, "M12 3 3 8l9 5 9-5zM3 13l9 5 9-5"],
    [262, "Eclipse hawkBit", `${active.length} pending offer${active.length === 1 ? "" : "s"}`, "M12 16V4M7 9l5-5 5 5M5 20h14"],
    [514, "Driver consent", d.vehicles.some(v => ["offered", "waiting_conditions", "restart_required"].includes(v.ota.state)) ? "decision pending" : "no decision pending", "M20 6 9 17l-5-5"],
    [766, "Vehicle fleet", `${online} of ${d.vehicles.length} online`, "M5 17h14M4 13l2-6h12l2 6v4H4z"],
  ];
  const live = [publishing, active.length > 0, active.some(v => ["installing", "verifying", "downloading", "waiting_conditions"].includes(v.ota.state))];
  const links = live.map((on, i) => {
    const x = 200 + i * 252, p = `M${x} 50 H${x + 62}`;
    return `<path class="link ${on ? "live" : ""}" d="${p}"/>` + (on ? [0, .5].map(b => `<circle class="packet" r="4"><animateMotion dur="1s" begin="${b}s" repeatCount="indefinite" path="${p}"/></circle>`).join("") : "");
  }).join("");
  return raw(`<svg class="flow" viewBox="0 0 956 100" role="img" aria-label="Update path from release store through hawkBit and driver consent to the vehicle fleet"><defs><linearGradient id="lg" gradientUnits="userSpaceOnUse" x1="0" x2="956" y1="0" y2="0"><stop stop-color="#2f6bff"/><stop offset="1" stop-color="#12b5cb"/></linearGradient></defs>${links}${nodes.map(([x, t, s, path]) =>
    `<g class="node" transform="translate(${x} 14)"><rect width="188" height="72" rx="14"/><g transform="translate(14 24)"><path class="ic" d="${path}"/></g><text x="48" y="32">${esc(t)}</text><text class="s" x="48" y="51">${esc(s)}</text></g>`).join("")}</svg>`);
}

function chassis(online) {
  return raw(`<svg class="chassis ${online ? "" : "off"}" viewBox="0 0 320 120" aria-hidden="true"><defs><linearGradient id="deck" x1="0" x2="1"><stop stop-color="#2b3f70"/><stop offset="1" stop-color="#1d2c50"/></linearGradient></defs>
    <ellipse cx="160" cy="108" rx="140" ry="7" fill="#dfe6f4"/>${[52, 232].map(x => [14, 82].map(y => `<rect class="wheel" x="${x}" y="${y}" width="40" height="22" rx="9"/><rect class="hub" x="${x + 15}" y="${y + 8}" width="10" height="6" rx="3"/>`).join("")).join("")}
    <rect class="deck" x="28" y="32" width="264" height="54" rx="22"/><path class="bus" d="M60 59H132M188 59H262"/><rect x="132" y="44" width="56" height="30" rx="7" fill="#fff"/><text x="160" y="63" text-anchor="middle" font-size="11" font-weight="700" fill="#1d2c50">SDV</text></svg>`);
}

/* ---------- shared pieces ---------- */
const ROLLOUT = ["Published", "Download", "Consent", "Install", "Restart", "Verified"];
function rollout(v) {
  const a = v.active, o = v.ota, os = a?.kind === "os";
  const names = os ? ROLLOUT : ROLLOUT.filter(s => s !== "Restart");
  const mine = o.offer && String(o.offer.action_id) === String(a?.id);
  const at = !mine ? 0 : { downloading: 1, offered: 2, waiting_conditions: 2, installing: 3, restart_required: 4, verifying: os ? 5 : 4 }[o.state] ?? 0;
  const label = !mine ? (v.online ? "Waiting for the vehicle to collect the offer" : "Vehicle offline; the offer waits in hawkBit") : (o.blocked_reason ? `Waiting: ${o.blocked_reason}` : o.message || o.state);
  const btn = (action, text, primary) => html`<button class="btn sm ${primary ? "primary" : ""}" data-act="decide" data-vid="${v.vid}" data-v="${action}">${text}</button>`;
  return html`<div class="card">
    <div class="row between"><div><h3>${a.name === "leda-os" ? "OS update" : a.name} ${a.version}</h3><div class="muted small">${v.info.name || v.vid} · ${v.vid} · published ${ago(a.created)}</div></div>${badge(os ? "OS" : "App", os ? "violet" : "info")}</div>
    <div class="steps">${names.map((s, i) => html`<div class="step ${i < at ? "done" : i === at ? "now" : ""}"><s>${i < at ? "✓" : i + 1}</s>${s}</div>`)}</div>
    ${mine && o.state === "downloading" && html`<div class="row" style="margin-top:10px"><div class="bar grow"><i style="width:${Math.round((o.progress || 0) * 100)}%"></i></div><b class="mono">${Math.round((o.progress || 0) * 100)}%</b></div>`}
    <div class="row between" style="margin-top:12px"><span class="muted">${label}</span><div class="row">
      ${mine && o.state === "offered" && [btn("install_when_parked", "Approve: install when parked", true), btn("later", "Later"), btn("skip", "Skip")]}
      ${mine && o.state === "restart_required" && [btn("restart_now", "Approve restart", true), btn("restart_later", "Restart later")]}
      <button class="btn sm" data-act="log" data-vid="${v.vid}" data-id="${a.id}">Details</button>
      ${!["installing", "verifying", "restart_required"].includes(o.state) && html`<button class="btn sm danger" data-act="withdraw" data-vid="${v.vid}" data-id="${a.id}">Withdraw</button>`}
    </div></div></div>`;
}

const appChips = v => Object.keys(v.apps).length ? html`<div class="chips">${Object.entries(v.apps).map(([n, ver]) => html`<span class="chip ${latestApp(n) && latestApp(n) !== ver ? "old" : ""}" title="${latestApp(n) && latestApp(n) !== ver ? "Newer recommended: " + latestApp(n) : ""}"><b>${n}</b> ${ver}</span>`)}</div>` : html`<span class="muted">No software reported yet</span>`;
const presence = v => html`<span class="badge ${v.online ? "ok" : ""}"><span class="dot ${v.online ? "on" : ""}"></span>${v.online ? "Online" : v.provisioned ? "Offline" : "Not provisioned"}</span>`;

function historyTable(rows) {
  if (!rows.length) return html`<div class="empty">No updates have been published yet.</div>`;
  return html`<div class="scroll"><table><thead><tr><th>Published</th><th>Vehicle</th><th>Type</th><th>Software</th><th>Result</th></tr></thead><tbody>${rows.map(a =>
    html`<tr class="click" tabindex="0" data-act="log" data-vid="${a.vid}" data-id="${a.id}"><td>${when(a.created)}</td><td class="mono">${a.vid}</td><td>${badge(a.kind === "os" ? "OS" : "App", a.kind === "os" ? "violet" : "info")}</td><td><b>${a.name}</b> ${a.version}</td><td>${actionBadge(a)}</td></tr>`)}</tbody></table></div>`;
}

/* ---------- pages ---------- */
const PAGES = {
  overview: { title: "Fleet overview", sub: "Registry and software state across the fleet", render() {
    const d = ui.data, vs = d.vehicles, n = vs.length;
    const onOs = vs.filter(v => v.os && v.os === latestOs()).length;
    const apps = vs.reduce((s, v) => s + Object.keys(v.apps).filter(a => latestApp(a)).length, 0);
    const old = vs.reduce((s, v) => s + outdated(v).length, 0);
    const pending = vs.filter(v => v.active);
    const kpi = (label, value, hint, color, graphic) => html`<div class="card kpi" style="--c:${color}"><i></i><div class="row between"><div><div class="muted">${label}</div><b data-count="${value}">${value}</b><div class="muted small">${hint}</div></div>${graphic}</div></div>`;
    return [
      html`<div class="grid g4">${kpi("Registered vehicles", n, `${vs.filter(v => v.online).length} online now`, "#2f6bff", ring(vs.filter(v => v.online).length, n, "#2f6bff"))}
        ${kpi("On recommended OS", onOs, `of ${n} · ${latestOs() || "none marked"}`, "#12a66a", ring(onOs, n, "#12a66a"))}
        ${kpi("Apps up to date", apps - old, `of ${apps} installed apps`, "#12b5cb", ring(apps - old, apps, "#12b5cb"))}
        ${kpi("Pending updates", pending.length, pending.length ? "follow them under Updates" : "nothing waiting", "#7c5cff", ring(pending.length, n, "#7c5cff"))}</div>`,
      html`<div class="card"><div class="row between" style="margin-bottom:6px"><h2>Software delivery path</h2><span class="muted small">moves while an update is under way</span></div><div class="scroll"><div style="min-width:720px">${flowGraphic()}</div></div></div>`,
      pending.length ? html`<div class="stack">${pending.map(rollout)}</div>` : "",
      html`<div class="grid auto">${vs.map(vehicleCard)}</div>`,
      html`<div class="card"><h2 style="margin-bottom:8px">Recent updates</h2>${historyTable(d.updates.slice(0, 6))}</div>`,
    ];
  } },

  registry: { title: "Vehicle registry", sub: "What each vehicle is and which software it carries", actions: () => html`<button class="btn primary" data-act="add-vehicle">Register vehicle</button>`, render() {
    const q = ui.search.toLowerCase();
    const rows = ui.data.vehicles.filter(v => !q || JSON.stringify([v.vid, v.info, v.os]).toLowerCase().includes(q));
    return [
      html`<input type="search" id="search" placeholder="Search by ID, name, model, owner or OS version" value="${ui.search}" aria-label="Search vehicles">`,
      html`<div class="card scroll"><table><thead><tr><th>Vehicle</th><th>Model</th><th>Fleet</th><th>OS</th><th>Applications</th><th>Lifecycle</th><th>Link</th></tr></thead><tbody>${rows.map(v =>
        html`<tr class="click" tabindex="0" data-act="open" data-vid="${v.vid}"><td><b>${v.info.name || "Unnamed vehicle"}</b><div class="mono muted">${v.vid}</div></td><td>${v.info.model || "—"}</td><td>${v.info.fleet || "—"}</td><td>${v.os ? badge(v.os, v.os === latestOs() ? "ok" : "warn") : "—"}</td><td>${Object.keys(v.apps).length} apps${outdated(v).length ? html` ${badge(outdated(v).length + " outdated", "warn")}` : ""}</td><td>${badge(v.registered ? v.info.lifecycle || "active" : "unregistered", v.info.lifecycle === "retired" ? "bad" : v.info.lifecycle === "maintenance" ? "warn" : "")}</td><td>${presence(v)}</td></tr>`)}</tbody></table>${!rows.length && html`<div class="empty">No vehicle matches.</div>`}</div>`,
    ];
  } },

  software: { title: "Software catalog", sub: "Applications, containers and operating system releases", render() {
    const d = ui.data, tab = ["app", "os", "containers"].includes(ui.softTab) ? ui.softTab : "app";
    const tabs = html`<div><div class="tabs">${[["app", "Applications"], ["os", "OS releases"], ["containers", "Platform containers"]].map(([k, t]) => html`<button class="${tab === k ? "on" : ""}" data-act="soft-tab" data-v="${k}">${t}</button>`)}</div></div>`;
    const installed = (name, ver) => d.vehicles.filter(v => v.apps[name] === ver).length;
    if (tab === "app") return [tabs, html`<div class="grid g2">${d.apps.map(a => html`<div class="card"><div class="row between"><h3>${a.title} <span class="mono muted">${a.name}</span></h3><div class="row">${a.eclipse && badge("Eclipse " + a.eclipse, "violet")}${badge(a.group)}</div></div>
      <p class="muted" style="margin:8px 0">${a.description}</p><div class="row between"><span class="mono muted">${a.image}</span><button class="btn sm" data-act="edit-app" data-v="${a.name}">Edit description</button></div>
      <div class="scroll" style="margin-top:8px"><table><thead><tr><th>Version</th><th>Release notes</th><th>Fleet</th><th></th></tr></thead><tbody>${a.versions.map(r => html`<tr><td><b>${r.version}</b><div>${badge(r.status, STATUS_TONE[r.status])}</div></td><td>${r.notes || "—"}${(!r.image || !r.manifest) && html`<div class="small" style="color:var(--warn)">${!r.image ? "image missing in registry" : "no release file"}</div>`}</td><td>${installed(a.name, r.version)}</td><td style="white-space:nowrap"><button class="btn sm" data-act="edit-release" data-kind="app" data-name="${a.name}" data-v="${r.version}">Edit</button> <button class="btn sm primary" ${raw(r.image && r.manifest ? "" : "disabled")} data-act="go-push" data-kind="app" data-name="${a.name}" data-v="${r.version}">Push</button></td></tr>`)}</tbody></table></div></div>`)}</div>`];
    if (tab === "os") return [tabs, html`<div class="card scroll"><table><thead><tr><th>Version</th><th>Release notes</th><th>Bundle</th><th>Built</th><th>Fleet</th><th></th></tr></thead><tbody>${d.os.map(o => html`<tr><td><b>${o.version}</b><div>${badge(o.status, STATUS_TONE[o.status])}</div></td><td>${o.notes || "—"}</td><td><div>${badge(o.flavour)} ${size(o.size)}</div><div class="mono muted">${o.file}</div></td><td>${when(o.built)}</td><td>${d.vehicles.filter(v => v.os === o.version).length}</td><td style="white-space:nowrap"><button class="btn sm" data-act="edit-release" data-kind="os" data-name="" data-v="${o.version}">Edit</button> <button class="btn sm primary" data-act="go-push" data-kind="os" data-v="${o.version}" data-file="${o.file}">Push</button></td></tr>`)}</tbody></table>${!d.os.length && html`<div class="empty">No signed bundles in ~/sdv-releases.</div>`}</div>`];
    return [tabs, html`<div class="note info">These containers ship with the Eclipse Leda platform image and change with OS updates.</div>`, html`<div class="card scroll"><table><thead><tr><th>Container</th><th>Version</th><th>Image</th><th>Running on</th></tr></thead><tbody>${Object.entries(d.containers).map(([n, c]) => html`<tr><td><b>${c.title}</b> ${badge("Eclipse " + c.eclipse, "violet")}<div class="muted small">${c.description}</div></td><td>${c.version}</td><td class="mono muted">${c.image}</td><td>${d.vehicles.filter(v => /running/i.test(v.inventory?.containers?.[n] || "")).length} vehicle(s)</td></tr>`)}</tbody></table></div>`];
  } },

  updates: { title: "Over-the-air updates", sub: "Publish application and operating system updates separately", render() {
    const d = ui.data, s = ui.sel, os = ui.tab === "os";
    const app = appInfo(s.name);
    const ready = s.vehicles.size && (os ? s.file : s.name && s.version);
    const pickRow = (name, value, checked, body) => html`<label class="pick"><input type="${name === "veh" ? "checkbox" : "radio"}" name="${name}" value="${value}" ${raw(checked ? "checked" : "")}><div class="grow">${body}</div></label>`;
    const step = (n, title) => html`<div class="row" style="margin-bottom:12px"><span class="num">${n}</span><h2>${title}</h2></div>`;
    const choose = os
      ? html`<div class="card">${step(1, "Choose the OS release")}<div class="stack" style="gap:8px">${d.os.map(o => pickRow("os", o.file, s.file === o.file, html`<div class="row between"><b>OS ${o.version}</b>${badge(o.status, STATUS_TONE[o.status])}</div><div class="muted small">${o.flavour} bundle · ${size(o.size)} · ${o.notes}</div>`))}</div></div>`
      : html`<div class="card">${step(1, "Choose the application")}<div class="stack" style="gap:8px">${d.apps.map(a => pickRow("app", a.name, s.name === a.name, html`<b>${a.title}</b><div class="muted small">${a.description}</div>`))}</div>
        ${app && html`<label class="f" style="margin-top:14px">Version<select id="version"><option value="">Select a version</option>${app.versions.map(r => html`<option value="${r.version}" ${raw(s.version === r.version ? "selected" : "")} ${raw(r.image && r.manifest ? "" : "disabled")}>${r.version} — ${r.status}</option>`)}</select></label>`}</div>`;
    const targets = html`<div class="stack"><div class="card">${step(2, "Choose vehicles")}<div class="stack" style="gap:8px">${d.vehicles.map(v => pickRow("veh", v.vid, s.vehicles.has(v.vid), html`<div class="row between"><b>${v.info.name || v.vid}</b>${presence(v)}</div><div class="muted small mono">${v.vid} · ${os ? "OS " + (v.os || "unknown") : s.name ? s.name + " " + (v.apps[s.name] || "not installed") : "OS " + (v.os || "unknown")}</div>`))}</div></div>
      <div class="card">${step(3, "Publish")}<p class="muted">${os ? "The vehicle downloads in the background, asks the driver, installs to the inactive slot and restarts on approval. A failed health check rolls back. Installing needs CAN data, Neutral, standstill and enough battery." : "The vehicle downloads, asks the driver, replaces the container without restarting and restores the old version if the new one does not run."}</p>
      <div class="row between" style="margin-top:14px"><span class="small muted">${ready ? `${os ? "OS " + (d.os.find(o => o.file === s.file)?.version || "") : s.name + " " + s.version} → ${[...s.vehicles].join(", ")}` : "Complete steps 1 and 2"}</span><button class="btn primary" data-act="review" ${raw(ready && !d.jobs.some(j => j.status === "running") ? "" : "disabled")}>Review and publish</button></div></div></div>`;
    const job = d.jobs[0], pending = d.vehicles.filter(v => v.active);
    return [
      html`<div><div class="tabs"><button class="${!os ? "on" : ""}" data-act="tab" data-v="app">Application update</button><button class="${os ? "on" : ""}" data-act="tab" data-v="os">OS update</button></div></div>`,
      os && d.symphony.length ? html`<div class="note">Eclipse Symphony holds ${d.symphony.length} desired-state instance(s). Restart the symphony container before an OS update so it cannot replace the offer.</div>` : "",
      html`<div class="grid g2" style="align-items:start">${choose}${targets}</div>`,
      job ? html`<div class="card"><div class="row between"><h3>Last publish: ${job.name} ${job.version}</h3>${badge(job.status === "running" ? "Uploading" : job.status === "sent" ? "Sent to hawkBit" : "Failed", job.status === "sent" ? "ok" : job.status === "failed" ? "bad" : "info")}</div>${job.status === "running" && html`<div class="bar" style="margin-top:10px"><i style="width:100%"></i></div>`}<pre class="log">${job.log.join("\n")}</pre></div>` : "",
      pending.length ? html`<div class="stack"><h2>In flight</h2>${pending.map(rollout)}</div>` : "",
    ];
  } },

  state: { title: "Desired state", sub: "Eclipse Symphony keeps each vehicle on the app versions you declare. The driver still approves every install.",
    actions: () => html`<button class="btn primary" ${raw(ui.data.symphony_up ? "" : "disabled")} data-act="add-desired">Declare a version</button>`, render() {
    const d = ui.data;
    const STATE = { "in-sync": ["In sync", "ok"], offered: ["Offered to vehicle", "info"], waiting: ["Waiting for another update", "warn"], differs: ["Differs", "warn"], missing: ["Not in Symphony", "bad"] };
    return [
      !d.symphony_up ? html`<div class="note bad">Eclipse Symphony is not reachable. Start its container on the Jetson.</div>` : "",
      html`<div class="card scroll"><table><thead><tr><th>Vehicle</th><th>Application</th><th>Declared</th><th>Reported</th><th>State</th><th></th></tr></thead><tbody>${d.desired.map(x => html`<tr><td><b>${vehicleName(x.vid)}</b><div class="mono muted">${x.vid}</div></td><td><b>${x.app}</b></td><td>${badge(x.version, "info")}</td><td>${x.reported || "—"}</td><td>${badge(...STATE[x.status])}</td><td style="white-space:nowrap;text-align:right">${x.status === "missing" && html`<button class="btn sm primary" data-act="restore-desired" data-vid="${x.vid}" data-app="${x.app}" data-v="${x.version}">Send again</button> `}<button class="btn sm danger" data-act="remove-desired" data-vid="${x.vid}" data-app="${x.app}">Remove</button></td></tr>`)}</tbody></table>${!d.desired.length && html`<div class="empty">Nothing declared yet.</div>`}</div>`,
      html`<div class="note info">Symphony offers one update per vehicle at a time and does not interrupt an OS update. A declined or failed version is not offered again until you publish it from Updates.</div>`,
    ];
  } },

  owners: { title: "Vehicle owners", sub: "Mobile app accounts. Each owner sees only the vehicles assigned here.",
    actions: () => !ui.data.owners_note && ui.data.mail && html`<button class="btn primary" data-act="add-owner">Invite owner</button>`, render() {
    const d = ui.data;
    if (d.owners_note) return [html`<div class="note info">${d.owners_note}</div>`];
    return [
      d.mail === null ? html`<div class="note">Restart the hub with the new version to send invitation codes.</div>` : d.mail === false ? html`<div class="note">Email is not set up. On the Jetson run <span class="mono">./scripts/setup-email.sh</span>, then restart the hub API.</div>` : "",
      html`<div class="card scroll"><table><thead><tr><th>Owner</th><th>Can see</th><th></th></tr></thead><tbody>${d.owners.map(o => html`<tr><td><b>${o.email}</b>${o.invited ? html`<div>${badge("code sent, not used yet", "info")}</div>` : ""}</td><td>${o.vehicles.length ? html`<div class="chips">${o.vehicles.map(id => html`<span class="chip"><b>${vehicleName(id)}</b> <span class="mono">${id}</span></span>`)}</div>` : badge("no vehicle", "warn")}</td><td style="white-space:nowrap;text-align:right"><button class="btn sm" data-act="send-code" data-v="${o.email}" ${raw(d.mail ? "" : "disabled")}>Email new code</button> <button class="btn sm" data-act="edit-owner" data-v="${o.email}">Vehicles</button> <button class="btn sm danger" data-act="remove-owner" data-v="${o.email}">Remove</button></td></tr>`)}</tbody></table>${!d.owners.length && html`<div class="empty">No owner accounts yet.</div>`}</div>`,
      html`<div class="note info">Owners can view their vehicle, its faults and history, and approve its updates. They cannot see other vehicles, publish updates or open this console. Hub accounts are refused from the internet.</div>`,
    ];
  } },

  activity: { title: "Update history", sub: "Every offer sent through Eclipse hawkBit. Select a row for the vehicle's reports.", render: () => [html`<div class="card">${historyTable(ui.data.updates)}</div>`] },
};

function vehicleCard(v) {
  return html`<article class="card lift" tabindex="0" data-act="open" data-vid="${v.vid}"><div class="row between"><div><h3>${v.info.name || "Unnamed vehicle"}</h3><div class="mono muted">${v.vid}</div></div>${presence(v)}</div>
    <div style="max-width:300px;margin:8px auto">${chassis(v.online)}</div>
    <div class="row between" style="margin-bottom:10px"><span>OS ${v.os ? badge(v.os, v.os === latestOs() ? "ok" : "warn") : badge("not reported")}</span><span class="muted small">last contact ${ago(v.last_contact)}</span></div>${appChips(v)}</article>`;
}

const vehicleName = id => ui.data.vehicles.find(v => v.vid === id)?.info.name || "Unnamed vehicle";
function ownerDialog(email, preset) {
  const o = ui.data.owners.find(x => x.email === email), chosen = o ? o.vehicles : preset ? [preset] : [];
  dialog(html`<form id="oform" data-edit="${o ? "1" : ""}" class="stack"><h2>${o ? "Vehicles of this owner" : "Invite a vehicle owner"}</h2>
    <label class="f">Email<input type="email" name="email" required value="${email || ""}" ${raw(o ? "readonly" : "")} autocomplete="off"></label>
    ${!o && html`<p class="muted small">A one-time code is emailed to this address. The owner chooses their own password in the app.</p>`}
    <div class="f"><b class="small">Vehicles this owner can see</b>${ui.data.vehicles.map(v => html`<label class="pick"><input type="checkbox" name="vehicle" value="${v.vid}" ${raw(chosen.includes(v.vid) ? "checked" : "")}><div><b>${v.info.name || "Unnamed vehicle"}</b><div class="mono muted">${v.vid}</div></div></label>`)}</div>
    <div class="row between"><button type="button" class="btn" data-act="close-modal">Cancel</button><button class="btn primary">${o ? "Save" : "Email invitation"}</button></div></form>`);
}

function desiredDialog() {
  const d = ui.data;
  dialog(html`<form id="dform" class="stack"><h2>Declare an application version</h2>
    <label class="f">Vehicle<select name="vid">${d.vehicles.filter(v => v.provisioned).map(v => html`<option value="${v.vid}">${v.info.name || v.vid} (${v.vid})</option>`)}</select></label>
    <label class="f">Application and version<select name="release">${d.apps.filter(a => !a.caution).flatMap(a => a.versions.filter(r => r.image && r.manifest).map(r => html`<option value="${a.name}@${r.version}">${a.title} ${r.version} — ${r.status}</option>`))}</select></label>
    <p class="muted small">If the vehicle does not have this version, it receives an offer within about a minute.</p>
    <div class="row between"><button type="button" class="btn" data-act="close-modal">Cancel</button><button class="btn primary">Declare</button></div></form>`);
}

/* ---------- vehicle drawer ---------- */
const FIELDS = [["name", "Display name"], ["fleet", "Fleet or group"], ["model", "Model"], ["serial", "Chassis / serial number"], ["owner", "Owner"], ["location", "Location"],
                ["compute", "Vehicle computer"], ["can", "CAN interface"], ["interface", "Interface specification"], ["commissioned", "Commissioned on"]];
function openDrawer(vid) { ui.drawer = { vid, edit: false }; drawDrawer(); }
function closeDrawer() { ui.drawer = null; $("#drawer").innerHTML = ""; }
function drawDrawer() {
  if (!ui.drawer) return;
  const v = ui.data.vehicles.find(x => x.vid === ui.drawer.vid);
  if (!v) return closeDrawer();
  const inv = v.inventory, i = v.info, edit = ui.drawer.edit;
  const fresh = !$("#drawer .panel");
  const form = html`<form id="vform" class="card"><div class="grid g2">${FIELDS.map(([k, t]) => html`<label class="f">${t}<input type="${k === "commissioned" ? "date" : "text"}" name="${k}" value="${i[k]}"></label>`)}
    <label class="f">Lifecycle<select name="lifecycle">${["active", "maintenance", "retired"].map(o => html`<option ${raw((i.lifecycle || "active") === o ? "selected" : "")}>${o}</option>`)}</select></label></div>
    <label class="f" style="margin-top:14px">Notes<textarea name="notes">${i.notes}</textarea></label><div class="row" style="margin-top:14px"><button class="btn primary">Save</button><button type="button" class="btn" data-act="cancel-edit">Cancel</button></div></form>`;
  const details = html`<div class="card"><div class="row between"><h2>Identity and hardware</h2><button class="btn sm" data-act="edit-vehicle">Edit</button></div><table><tbody>${[...FIELDS, ["lifecycle", "Lifecycle"], ["notes", "Notes"]].map(([k, t]) => html`<tr><td class="muted" style="width:40%">${t}</td><td>${i[k] || "—"}</td></tr>`)}</tbody></table></div>`;
  const containers = inv ? Object.entries(inv.containers).sort(([a], [b]) => (appInfo(b) ? 1 : 0) - (appInfo(a) ? 1 : 0) || a.localeCompare(b)) : [];
  const software = html`<div class="card"><div class="row between"><h2>Software inventory</h2><button class="btn sm" data-act="sync" data-vid="${v.vid}" ${raw(v.online ? "" : "disabled")}>Sync from vehicle</button></div>
    <p class="muted small" style="margin:4px 0 12px">${inv ? "Containers and slots as reported " + when(inv.t) : "Not collected yet. It syncs while the vehicle is online."}</p>
    <div class="row" style="margin-bottom:12px"><b>Operating system</b> ${v.os ? badge("Eclipse Leda · platform " + v.os, v.os === latestOs() ? "ok" : "warn") : badge("not reported")}</div>
    ${inv?.slots?.length ? html`<div class="slots">${inv.slots.map(s => html`<div class="slot ${s.state === "booted" ? "booted" : ""}"><b>Slot ${s.bootname}</b><div class="muted small">${s.state === "booted" ? "running" : "standby"} · ${s.boot_status || "unknown"}</div></div>`)}</div>` : ""}
    ${containers.length ? html`<div class="scroll" style="margin-top:12px"><table><thead><tr><th>Container</th><th>Version</th><th>State at sync</th></tr></thead><tbody>${containers.map(([n, st]) => { const a = appInfo(n), c = ui.data.containers[n], ver = v.apps[n] || c?.version;
      return html`<tr><td><b>${a?.title || c?.title || n}</b><div class="muted small">${a?.description || c?.description || ""}</div></td><td>${ver || "—"}${a && latestApp(n) && ver !== latestApp(n) ? html`<div>${badge("update " + latestApp(n), "warn")}</div>` : ""}</td><td>${badge(st, /running/i.test(st) ? "ok" : "bad")}</td></tr>`; })}</tbody></table></div>` : html`<div style="margin-top:12px">${appChips(v)}</div>`}</div>`;
  $("#drawer").innerHTML = flat(html`<div class="veil" data-act="close-drawer"></div><div class="panel" role="dialog" aria-label="Vehicle ${v.vid}" ${raw(fresh ? "" : 'style="animation:none"')}><div class="stack">
    <div class="row between"><div><h1>${i.name || "Unnamed vehicle"}</h1><div class="row"><span class="mono muted">${v.vid}</span>${presence(v)}</div></div><button class="btn" data-act="close-drawer">Close</button></div>
    <div class="card" style="padding:10px 40px">${chassis(v.online)}</div>
    ${!v.provisioned && html`<div class="note">Not provisioned. On the Jetson run <span class="mono">./scripts/add-vehicle.sh ${v.vid}</span> and copy the generated file to the vehicle.</div>`}
    ${v.active && rollout(v)}${edit ? form : details}
    ${!ui.data.owners_note && html`<div class="card"><div class="row between"><h2>Owners</h2><button class="btn sm" data-act="add-owner" data-vid="${v.vid}">Add owner</button></div><div class="chips" style="margin-top:10px">${ui.data.owners.filter(o => o.vehicles.includes(v.vid)).map(o => html`<span class="chip">${o.email}</span>`)}</div>${!ui.data.owners.some(o => o.vehicles.includes(v.vid)) && html`<p class="muted small">No owner can see this vehicle yet.</p>`}</div>`}
    ${software}
    <div class="card"><h2 style="margin-bottom:6px">Update history</h2>${historyTable(ui.data.updates.filter(a => a.vid === v.vid).slice(0, 10))}</div>
    <div class="row">${v.registered && html`<button class="btn sm danger" data-act="remove-vehicle" data-vid="${v.vid}">Remove from registry</button>`}</div></div></div>`);
}

/* ---------- dialogs ---------- */
function dialog(content) { $("#modal").innerHTML = flat(html`<div class="veil" data-act="close-modal"></div><div class="dialog" role="dialog" aria-modal="true">${content}</div>`); }
const closeModal = () => { $("#modal").innerHTML = ""; ui.confirm = null; };
function ask(title, text, label, run) {
  ui.confirm = run;
  dialog(html`<h2>${title}</h2><p class="muted" style="margin:10px 0 18px">${text}</p><div class="row between"><button class="btn" data-act="close-modal">Cancel</button><button class="btn primary" data-act="confirm">${label}</button></div>`);
}

async function review() {
  const s = ui.sel, os = ui.tab === "os", o = ui.data.os.find(x => x.file === s.file);
  const body = os ? { kind: "os", version: o.version, file: o.file, vehicles: [...s.vehicles] } : { kind: "app", name: s.name, version: s.version, vehicles: [...s.vehicles] };
  const { confirm } = await api("POST", "publish", { ...body, dry: true });
  ui.confirm = async () => { await api("POST", "publish", { ...body, accepted: confirm }); toast("Publishing started"); };
  dialog(html`<h2>Publish ${os ? "OS " + body.version : body.name + " " + body.version}?</h2><p class="muted" style="margin:8px 0 12px">Sent as an offer to ${body.vehicles.join(", ")}. The driver decides when to install.</p>
    <div class="stack" style="gap:8px">${confirm.map(c => html`<div class="note">${c}</div>`)}</div>
    ${confirm.length ? html`<label class="row" style="margin-top:14px"><input type="checkbox" id="agree"> I have read the warnings</label>` : ""}
    <div class="row between" style="margin-top:18px"><button class="btn" data-act="close-modal">Cancel</button><button class="btn primary" id="go" data-act="confirm" ${raw(confirm.length ? "disabled" : "")}>Publish update</button></div>`);
}

async function showLog(vid, id) {
  const rows = await api("GET", `vehicles/${vid}/actions/${id}/log`);
  const a = ui.data.updates.find(x => x.vid === vid && String(x.id) === String(id));
  dialog(html`<div class="row between"><div><h2>${a ? a.name + " " + a.version : "Update"}</h2><div class="muted small mono">${vid} · action ${id}</div></div>${a && actionBadge(a)}</div>
    <div class="scroll" style="margin:14px 0"><table><tbody>${rows.map(r => html`<tr><td class="small muted" style="white-space:nowrap">${when(r.t)}</td><td>${badge(r.type)}</td><td style="overflow-wrap:anywhere">${r.messages.join(" · ")}</td></tr>`)}</tbody></table>${!rows.length && html`<div class="empty">No reports yet.</div>`}</div><button class="btn" data-act="close-modal">Close</button>`);
}

function editRelease(kind, name, version) {
  const r = kind === "os" ? ui.data.os.find(o => o.version === version) : appInfo(name).versions.find(v => v.version === version);
  dialog(html`<form id="rform" data-kind="${kind}" data-name="${name}" data-version="${version}" class="stack"><h2>${kind === "os" ? "OS" : name} ${version}</h2>
    <label class="f">Status<select name="status">${["recommended", "available", "test", "superseded"].map(o => html`<option ${raw(r.status === o ? "selected" : "")}>${o}</option>`)}</select></label>
    <label class="f">Release notes<textarea name="notes">${r.notes}</textarea></label><div class="row between"><button type="button" class="btn" data-act="close-modal">Cancel</button><button class="btn primary">Save</button></div></form>`);
}

/* ---------- shell and refresh ---------- */
function render(entering) {
  if (!ui.session) return drawLogin();
  if (!ui.data) { $("#root").innerHTML = flat(html`<div class="empty">Loading the fleet…</div>`); return; }
  const key = location.hash.slice(2) in PAGES ? location.hash.slice(2) : "overview";
  const p = PAGES[key], d = ui.data, y = window.scrollY;
  const logs = [...document.querySelectorAll("pre.log")].map(e => e.scrollTop);
  const pending = d.vehicles.filter(v => v.active).length;
  $("#root").innerHTML = flat(html`<div class="shell"><aside><div class="logo">${logo}<div>SDV Fleet<small>KLE Tech × industry partner</small></div></div>
    <nav>${[["overview", "Overview"], ["registry", "Registry"], ["software", "Software"], ["updates", "Updates"], ["state", "Desired state"], ["owners", "Owners"], ["activity", "History"]].map(([k, t]) => html`<a href="#/${k}" class="${k === key ? "on" : ""}">${icon(k)}${t}${k === "updates" && pending ? html`<span class="count">${pending}</span>` : ""}</a>`)}</nav>
    <div class="side-foot">${d.user.email}<br><button class="btn sm" style="margin-top:8px;color:#0f1b2d" data-act="signout">Sign out</button></div></aside>
    <main><header class="top"><div><h1>${p.title}</h1><p class="muted">${p.sub}</p></div><div class="row">${d.demo && badge("Demo data — nothing is sent", "violet")}${p.actions && p.actions()}</div></header>
    <div class="stack ${entering ? "enter" : ""}">${d.warnings.map(w => html`<div class="note bad">${w}</div>`)}${p.render()}</div></main></div>`);
  window.scrollTo(0, entering ? 0 : y);
  document.querySelectorAll("pre.log").forEach((e, i) => e.scrollTop = entering ? e.scrollHeight : Math.max(logs[i] || 0, e.scrollHeight - e.clientHeight));
  if (entering && !matchMedia("(prefers-reduced-motion: reduce)").matches) countUp();
}

function countUp() {
  for (const el of document.querySelectorAll("[data-count]")) {
    const end = +el.dataset.count, start = performance.now();
    const tick = t => { const k = Math.min(1, (t - start) / 700); el.textContent = Math.round(end * (1 - (1 - k) ** 3)); if (k < 1 && el.isConnected) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
}

/* Re-draw only when something visible changed, so animations are not restarted on every poll. */
const signature = d => JSON.stringify({ ...d, t: 0, vehicles: d.vehicles.map(v => ({ ...v, last_contact: Math.floor((v.last_contact || 0) / 60000), inventory: v.inventory && { ...v.inventory } })) });
async function refresh(force) {
  if (!ui.session || ui.busy) return;
  ui.busy = true;
  try {
    const data = await api("GET", "state");
    const first = !ui.data;
    ui.data = data;
    const sig = signature(data);
    if (force || sig !== ui.sig) {
      ui.sig = sig;
      if (!/^(search|version)$/.test(document.activeElement?.id || "") || force) render(first);
      if (ui.drawer && !ui.drawer.edit) { const top = $("#drawer .panel")?.scrollTop || 0; drawDrawer(); $("#drawer .panel")?.scrollTo(0, top); }
    }
  } catch (e) { if (ui.session) toast(e.message, true); }
  finally { ui.busy = false; }
}
function schedule() {
  clearTimeout(ui.timer);
  if (!ui.session) return;
  const moving = ui.data && (ui.data.jobs.some(j => j.status === "running") || ui.data.vehicles.some(v => v.active));
  ui.timer = setTimeout(async () => { if (!document.hidden) await refresh(); schedule(); }, moving ? 2000 : 6000);
}

function drawLogin(error) {
  $("#root").innerHTML = flat(html`<div class="login"><div class="orbit" style="width:620px;height:620px"></div><div class="orbit" style="width:900px;height:900px;animation-duration:70s;animation-direction:reverse"></div>
    <form id="login"><div class="row">${raw(logo.s.replace("<svg", '<svg width="44" height="44"'))}<div><h2>SDV Fleet Console</h2><div class="muted small">Registry and over-the-air updates</div></div></div>
    ${error && html`<div class="note bad">${error}</div>`}<label class="f">Hub email<input type="email" name="email" required autocomplete="username"></label><label class="f">Password<input type="password" name="password" required autocomplete="current-password"></label><button class="btn primary">Sign in</button></form></div>`);
}
function signOut() { ui.session = null; ui.data = null; sessionStorage.removeItem("sid"); closeDrawer(); closeModal(); clearTimeout(ui.timer); drawLogin(); }

/* ---------- events ---------- */
const ACTS = {
  open: el => openDrawer(el.dataset.vid), "close-drawer": closeDrawer, "close-modal": closeModal,
  "edit-vehicle": () => { ui.drawer.edit = true; drawDrawer(); }, "cancel-edit": () => { ui.drawer.edit = false; drawDrawer(); },
  "soft-tab": el => { ui.softTab = el.dataset.v; render(true); },
  tab: el => { ui.tab = el.dataset.v; ui.sel.name = ui.sel.version = ui.sel.file = ""; render(true); },
  "go-push": el => { ui.tab = el.dataset.kind; Object.assign(ui.sel, { name: el.dataset.name || "", version: el.dataset.v, file: el.dataset.file || "" }); location.hash = "#/updates"; },
  review, log: el => showLog(el.dataset.vid, el.dataset.id),
  confirm: async el => { const run = ui.confirm; el.disabled = true; try { await run(); } finally { closeModal(); await refresh(true); schedule(); } },
  decide: async el => { el.disabled = true; await api("POST", `vehicles/${el.dataset.vid}/decision`, { action: el.dataset.v }); toast("Decision sent to the vehicle"); setTimeout(() => refresh(true), 900); },
  withdraw: el => ask("Withdraw this update?", `The pending offer for ${el.dataset.vid} is cancelled.`, "Withdraw", async () => { await api("POST", `vehicles/${el.dataset.vid}/actions/${el.dataset.id}/withdraw`); toast("Update withdrawn"); }),
  sync: async el => { el.disabled = true; el.textContent = "Syncing…"; try { await api("POST", `vehicles/${el.dataset.vid}/sync`); toast("Inventory updated"); } finally { await refresh(true); drawDrawer(); } },
  "remove-vehicle": el => ask("Remove from the registry?", `The stored details of ${el.dataset.vid} are deleted. A provisioned vehicle stays in hawkBit and reappears as unregistered.`, "Remove", async () => { await api("DELETE", `vehicles/${el.dataset.vid}`); closeDrawer(); toast("Removed from the registry"); }),
  "add-vehicle": () => dialog(html`<form id="nform" class="stack"><h2>Register a vehicle</h2><label class="f">Vehicle ID<input type="text" name="vid" required pattern="[A-Za-z0-9][A-Za-z0-9._\-]*" placeholder="APM-DBW-02"></label><label class="f">Display name<input type="text" name="name" required></label><label class="f">Model<input type="text" name="model"></label><label class="f">Fleet or group<input type="text" name="fleet"></label>
    <p class="muted small">This adds the registry record. Connection credentials are created separately on the Jetson with scripts/add-vehicle.sh.</p><div class="row between"><button type="button" class="btn" data-act="close-modal">Cancel</button><button class="btn primary">Register</button></div></form>`),
  "edit-release": el => editRelease(el.dataset.kind, el.dataset.name, el.dataset.v),
  "edit-app": el => { const a = appInfo(el.dataset.v); dialog(html`<form id="aform" data-name="${a.name}" class="stack"><h2>${a.title}</h2><label class="f">Description<textarea name="description">${a.description}</textarea></label><div class="row between"><button type="button" class="btn" data-act="close-modal">Cancel</button><button class="btn primary">Save</button></div></form>`); },
  "add-desired": desiredDialog,
  "restore-desired": async el => { el.disabled = true; await api("POST", "desired", { vid: el.dataset.vid, app: el.dataset.app, version: el.dataset.v }); toast("Sent to Symphony"); await refresh(true); },
  "remove-desired": el => ask("Remove this declaration?", `Symphony stops managing ${el.dataset.app} on ${el.dataset.vid}. A pending offer is not withdrawn.`, "Remove", async () => { await api("DELETE", "desired", { vid: el.dataset.vid, app: el.dataset.app }); toast("Removed"); }),
  "send-code": el => ask("Email a new code?", `${el.dataset.v} receives a one-time code to choose a new password. Any earlier code stops working.`, "Send code", async () => { await api("POST", "owners", { email: el.dataset.v }); toast("Code emailed"); }),
  "add-owner": el => ownerDialog("", el.dataset.vid),
  "edit-owner": el => ownerDialog(el.dataset.v),
  "remove-owner": el => ask("Remove this owner?", `${el.dataset.v} is signed out and can no longer see any vehicle.`, "Remove", async () => { await api("DELETE", "owners", { email: el.dataset.v }); toast("Owner removed"); }),
  signout: async () => { await api("POST", "logout").catch(() => {}); signOut(); },
};
document.addEventListener("click", async e => {
  const el = e.target.closest("[data-act]");
  if (!el || el.disabled) return;
  try { await ACTS[el.dataset.act]?.(el); } catch (err) { toast(err.message, true); }
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") { if ($("#modal").innerHTML) closeModal(); else closeDrawer(); }
  if (e.key === "Enter" && e.target.matches("tr[data-act],article[data-act]")) e.target.click();
});
document.addEventListener("change", e => {
  const t = e.target, s = ui.sel;
  if (t.id === "agree") { $("#go").disabled = !t.checked; return; }
  if (t.name === "app" && t.type === "radio") { s.name = t.value; s.version = latestApp(t.value) || ""; }
  else if (t.name === "os") s.file = t.value;
  else if (t.name === "veh") t.checked ? s.vehicles.add(t.value) : s.vehicles.delete(t.value);
  else if (t.id === "version") { s.version = t.value; t.blur(); }
  else return;
  render(false);
});
document.addEventListener("input", e => {
  if (e.target.id !== "search") return;
  ui.search = e.target.value;
  const at = e.target.selectionStart;
  render(false);
  const box = $("#search"); box.focus(); box.setSelectionRange(at, at);
});
document.addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, body = Object.fromEntries(new FormData(f));
  try {
    if (f.id === "login") {
      const res = await api("POST", "login", body);
      ui.session = res.session; sessionStorage.setItem("sid", res.session);
      render(); await refresh(true); render(true); schedule(); return;
    }
    if (f.id === "vform") { await api("PUT", `vehicles/${ui.drawer.vid}`, body); ui.drawer.edit = false; }
    if (f.id === "nform") await api("POST", "vehicles", body);
    if (f.id === "dform") { const [app, version] = body.release.split("@"); await api("POST", "desired", { vid: body.vid, app, version }); }
    if (f.id === "oform") await api(f.dataset.edit ? "PUT" : "POST", "owners", { email: body.email, vehicles: new FormData(f).getAll("vehicle") });
    if (f.id === "rform") await api("PUT", "release", { ...body, kind: f.dataset.kind, name: f.dataset.name, version: f.dataset.version });
    if (f.id === "aform") await api("PUT", "release", { ...body, kind: "app-info", name: f.dataset.name });
    closeModal(); toast("Saved"); await refresh(true); drawDrawer();
  } catch (err) { if (f.id === "login") drawLogin(err.message); else toast(err.message, true); }
});
window.addEventListener("hashchange", () => { closeDrawer(); closeModal(); render(true); });

if (ui.session) { render(); refresh(true).then(() => { render(true); schedule(); }); } else drawLogin();
