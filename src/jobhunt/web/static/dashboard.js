const todayStr = () => new Date().toLocaleDateString("en-CA");  // YYYY-MM-DD in local (IST) time
const S = { tab: "jobs", data: { jobs: [], posts: [], referrals: [], notes: [] }, meta: {}, sort: { key: "Match Score", dir: -1 }, open: new Set() };
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => /^https?:\/\//i.test(u || "") ? esc(u) : "#";
const norm = (s) => String(s || "").toLowerCase().replace(/\b(pvt|private|ltd|limited|llp|inc|corp|corporation|india)\b\.?/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
const scoreCls = (n) => n >= 70 ? "s-high" : n >= 55 ? "s-mid" : "s-low";
const daysAgo = (d) => { const t = Date.parse(d); return isNaN(t) ? 9999 : (Date.now() - t) / 864e5; };

function toast(msg) { const t = $("#toast"); t.textContent = msg; t.style.opacity = 1; setTimeout(() => t.style.opacity = 0, 1600); }
async function copy(text) { await navigator.clipboard.writeText(text); toast("Copied to clipboard"); }

async function load(refresh = false) {
  const q = refresh ? "?refresh=1" : "";
  const [jobs, posts, referrals, notes] = await Promise.all(["jobs", "posts", "referrals", "notes"].map((k) => fetch(`/api/data/${k}${q}`).then((r) => r.json())));
  for (const [k, v] of Object.entries({ jobs, posts, referrals, notes })) {
    if (v.error) toast(`${k}: ${v.error}`);
    S.data[k] = Array.isArray(v) ? v : [];
  }
  S.refsByCompany = {};
  for (const r of S.data.referrals) (S.refsByCompany[norm(r.Company)] ||= []).push(r);
  for (const list of Object.values(S.refsByCompany)) list.sort((a, b) => (b["NITR Alum"] === "Yes") - (a["NITR Alum"] === "Yes"));
  render();
}

function refsFor(company) { return S.refsByCompany?.[norm(company)] || []; }

function filtered(list, fields) {
  const q = $("#q").value.trim().toLowerCase();
  const min = +$("#minscore").value || 0;
  const st = $("#status").value, days = +$("#days").value, src = $("#source").value, alum = $("#alumonly").checked;
  const hideDone = $("#hidedone").checked, tier = $("#tier").value;
  return list.filter((r) => {
    if (hideDone && isDone(r)) return false;
    if (tier && S.tab === "jobs" && !(tier === "*" ? r["Top Company"] : r["Top Company"] === tier)) return false;
    if (q && !fields.some((f) => String(r[f] || "").toLowerCase().includes(q))) return false;
    if (r["Match Score"] !== undefined && (+r["Match Score"] || 0) < min) return false;
    if (st && (r.Status || "New") !== st) return false;
    if (daysAgo(r["Date Found"]) > days) return false;
    if (src && S.tab === "jobs" && r.Source !== src) return false;
    if (alum && S.tab === "jobs" && !refsFor(r.Company).some((p) => p["NITR Alum"] === "Yes")) return false;
    if (alum && S.tab === "referrals" && r["NITR Alum"] !== "Yes") return false;
    return true;
  });
}

function statusSelect(kind, key, value) {
  const opts = S.meta.statuses.map((s) => `<option ${s === (value || "New") ? "selected" : ""}>${esc(s)}</option>`).join("");
  return `<select class="status" data-kind="${kind}" data-key="${esc(key)}">${opts}</select>`;
}

const isDone = (r) => String(r.Done).toUpperCase() === "TRUE";
function doneBox(kind, key, r) {
  return `<input type="checkbox" class="done-box" title="Mark done" data-kind="${kind}" data-key="${esc(key)}" ${isDone(r) ? "checked" : ""}>`;
}

function stats(items) {
  $("#stats").innerHTML = items.map(([v, l]) => `<div class="stat"><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("");
}

function personHtml(p, compact) {
  const alum = p["NITR Alum"] === "Yes";
  const pkey = `${p["Profile URL"]}||${p.Company}`;
  return `<div class="person ${isDone(p) ? "done" : ""}">
    ${doneBox("referrals", pkey, p)}
    <div class="who">
      <a href="${safeUrl(p["Profile URL"])}" target="_blank" rel="noopener">${esc(p.Name || "LinkedIn profile")}</a>
      ${alum ? '<span class="pill alum">★ NIT Rourkela</span>' : ""}${p.Type === "Recruiter" ? '<span class="pill">Recruiter</span>' : ""}
      <div class="sub">${esc(p.Headline)}</div>
      ${compact ? "" : `<div class="sub">For: ${esc(p["For Job"])} · Found ${esc(p["Date Found"])}</div>`}
    </div>
    <div class="row" style="justify-content:flex-end">
      ${p.Email ? `<a class="btn sm email" title="${esc(p["Email Confidence"])}" href="mailto:${encodeURIComponent(p.Email)}?subject=${encodeURIComponent(p["Email Subject"] || "")}&body=${encodeURIComponent(p["Email Body"] || "")}">✉ ${esc(p.Email)}</a>
        <span class="pill ${/^Likely/.test(p["Email Confidence"] || "") ? "likely" : ""}">${/^Likely/.test(p["Email Confidence"] || "") ? "likely" : "guess"}</span>` : ""}
      <button class="btn sm" data-copy="${esc(p.Message)}">Copy note</button>
    </div>
    ${compact ? "" : statusSelect("referrals", pkey, p.Status)}
  </div>`;
}

function renderJobs() {
  let list = filtered(S.data.jobs, ["Job Title", "Company", "Location", "Why Match", "Skill Gaps"]);
  const { key, dir } = S.sort;
  const tierRank = (r) => { const i = (S.meta.tiers || []).indexOf(r["Top Company"]); return i < 0 ? 99 : i; };
  list.sort((a, b) => {
    if ($("#tier").value === "*" && tierRank(a) !== tierRank(b)) return tierRank(a) - tierRank(b);
    const x = a[key], y = b[key];
    const nx = parseFloat(x), ny = parseFloat(y);
    return (!isNaN(nx) && !isNaN(ny) ? nx - ny : String(x).localeCompare(String(y))) * dir;
  });
  const high = list.filter((r) => +r["Match Score"] >= 70).length;
  const withAlum = list.filter((r) => refsFor(r.Company).some((p) => p["NITR Alum"] === "Yes")).length;
  const applied = list.filter((r) => r.Status === "Applied").length;
  const top = list.filter((r) => r["Top Company"]).length;
  stats([[list.length, "jobs shown"], [top, "at top companies"], [high, "high match (70+)"], [withAlum, "with NITR alum contact"], [applied, "applied"]]);
  if (!list.length) return `<div class="empty">No jobs match these filters. Try widening "Found" or lowering the min score, or hit "Run search now".</div>`;
  const cols = [["Match Score", "Score"], ["Job Title", "Role"], ["Location", "Location", "hide-m"], ["Experience", "Exp", "hide-m"], ["Posted Date", "Posted", "hide-m"], ["Date Found", "Found", "hide-m"], ["Source", "Source", "hide-m"], ["Status", "Status"]];
  const head = cols.map(([k, l, c]) => `<th class="${c || ""}" data-sort="${k}">${l}${S.sort.key === k ? (S.sort.dir < 0 ? " ↓" : " ↑") : ""}</th>`).join("") + "<th></th>";
  const headRow = `<th title="Done"></th>${head}`;
  const body = list.map((r) => {
    const id = r["Job ID"], refs = refsFor(r.Company), alums = refs.filter((p) => p["NITR Alum"] === "Yes").length;
    const open = S.open.has(id);
    const row = `<tr class="job ${isDone(r) ? "done" : ""}">
      <td>${doneBox("jobs", id, r)}</td>
      <td><span class="score ${scoreCls(+r["Match Score"])}">${esc(r["Match Score"])}</span></td>
      <td class="title"><a href="${safeUrl(r["Apply URL"])}" target="_blank" rel="noopener">${esc(r["Job Title"])}</a>
        <div class="sub">${esc(r.Company)}${r["Top Company"] ? ` <span class="pill top">★ ${esc(r["Top Company"])}</span>` : ""}${r.Applicants ? " · " + esc(r.Applicants) : ""}${alums ? ` · <span class="pill alum">★ ${alums} NITR</span>` : refs.length ? ` · <span class="pill">${refs.length} contacts</span>` : ""}</div></td>
      <td class="hide-m">${esc(r.Location)}</td>
      <td class="hide-m">${esc(r.Experience)}</td>
      <td class="hide-m">${esc(r["Posted Date"])}</td>
      <td class="hide-m">${esc(r["Date Found"])}</td>
      <td class="hide-m">${esc(r.Source)}</td>
      <td>${statusSelect("jobs", id, r.Status)}</td>
      <td style="white-space:nowrap">${sentFor(r)
          ? `<button class="btn sm bell-on" title="Emailed ${esc(sentFor(r)["Sent At"])} - click to send again" data-remind="${esc(id)}">✓ 🔔</button>`
          : `<button class="btn sm" title="Email this job to me now" data-remind="${esc(id)}">🔔</button>`}
        <button class="btn sm" data-toggle="${esc(id)}">${open ? "Less" : "More"}</button></td>
    </tr>`;
    if (!open) return row;
    return row + `<tr class="detail"><td colspan="10"><div class="detail-grid">
      <div>
        <h4>Why it matches</h4><div>${esc(r["Why Match"])}</div>
        ${r["Skill Gaps"] ? `<h4 style="margin-top:12px">Skill gaps</h4><div>${esc(r["Skill Gaps"])}</div>` : ""}
        <h4 style="margin-top:12px">Use</h4><div>${esc(r["Resume To Use"])}</div>
        ${r["CTC/Salary"] && r["CTC/Salary"] !== "Not disclosed" ? `<h4 style="margin-top:12px">Salary</h4><div>${esc(r["CTC/Salary"])}</div>` : ""}
      </div>
      <div><h4>Referral contacts at ${esc(r.Company)}</h4>
        ${refs.length ? refs.slice(0, 6).map((p) => personHtml(p, true)).join("") : `<div class="sub">None looked up yet. Referral contacts are fetched for jobs scoring ${esc(S.meta.min_score)}+ at the top companies each run.</div>`}
        <div style="margin-top:8px"><a class="btn sm" target="_blank" rel="noopener" href="https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent('"NIT Rourkela" ' + r.Company)}">Search NITR alumni on LinkedIn</a></div>
      </div></div></td></tr>`;
  }).join("");
  return `<table><thead><tr>${headRow}</tr></thead><tbody>${body}</tbody></table>`;
}

function renderPosts() {
  const GOOD = /^(Hiring manager|Founder|Employee|Company recruiter)/;
  const list = filtered(S.data.posts, ["Role", "Emails", "Author", "Post Text", "Matched Skills", "Poster Type", "Company"])
    .filter((r) => !($("#hideagency").checked && /^Agency/.test(r["Poster Type"] || "")))
    .sort((a, b) => (+b["Match Score"]) - (+a["Match Score"]));
  stats([[list.length, "hiring posts"], [list.filter((r) => GOOD.test(r["Poster Type"] || "")).length, "from people who hire"],
         [list.filter((r) => r.Status === "Emailed").length, "contacted"]]);
  if (!list.length) return `<div class="empty">No hiring posts yet for these filters.</div>`;
  return `<div class="cards">${list.map((r) => {
    const emails = String(r.Emails || "").split(/,\s*/).filter(Boolean);
    const mail = (e) => `mailto:${encodeURIComponent(e)}?subject=${encodeURIComponent(r["Email Subject"] || "")}&body=${encodeURIComponent(r["Email Body"] || "")}`;
    return `<div class="card ${isDone(r) ? "done" : ""}">
      <div class="row">${doneBox("posts", r["Post Key"], r)}<span class="score ${scoreCls(+r["Match Score"])}">${esc(r["Match Score"])}</span><h3>${esc(r.Role)}</h3></div>
      <div class="sub">${esc(r.Author)}${r["Author Headline"] ? " · " + esc(r["Author Headline"]) : ""} · Posted ${esc(r.Posted || "?")} · Found ${esc(r["Date Found"])} · Exp: ${esc(r.Experience)}</div>
      ${r["Poster Type"] ? `<div class="row"><span class="pill ${GOOD.test(r["Poster Type"]) ? "good" : /^Agency|personal email/.test(r["Poster Type"]) ? "bad" : ""}">${esc(r["Poster Type"])}</span>${r.Company ? `<span class="pill">${esc(r.Company)}</span>` : ""}</div>` : ""}
      <div class="row">${emails.length ? emails.map((e) => `<a class="btn sm email" href="${mail(e)}">✉ ${esc(e)}</a>`).join("")
        : /^Apply link: /.test(r.Contact || "") ? `<a class="btn sm" href="${safeUrl((r.Contact || "").slice(12))}" target="_blank" rel="noopener">Apply link</a>`
        : `<a class="btn sm" href="${safeUrl(r["Post URL"])}" target="_blank" rel="noopener">💬 DM the author</a>`}</div>
      <div class="text">${esc(r["Post Text"])}</div>
      <div class="row">
        <a class="btn sm" href="${safeUrl(r["Post URL"])}" target="_blank" rel="noopener">Open post</a>
        <button class="btn sm" data-expand>Show full text</button>
        ${emails.length ? `<button class="btn sm" data-copy="${esc(r["Email Body"])}">Copy email</button>`
          : `<button class="btn sm" data-copy="${esc(r["DM Body"])}">Copy DM</button>`}
        <span class="spacer"></span>${statusSelect("posts", r["Post Key"], r.Status)}
      </div>
      <div class="sub">Attach your ${esc(/python/i.test(r["Matched Skills"] || "") && !/java\b/i.test(r["Matched Skills"] || "") ? "Python resume" : "Java resume")} · ${esc(r["Matched Skills"])}</div>
    </div>`;
  }).join("")}</div>`;
}

function renderReferrals() {
  const list = filtered(S.data.referrals, ["Company", "Name", "Headline", "For Job", "Email"]);
  const groups = {};
  for (const r of list) (groups[r.Company] ||= []).push(r);
  const ordered = Object.entries(groups).sort((a, b) => b[1].filter((p) => p["NITR Alum"] === "Yes").length - a[1].filter((p) => p["NITR Alum"] === "Yes").length);
  stats([[list.length, "contacts"], [list.filter((r) => r["NITR Alum"] === "Yes").length, "NIT Rourkela alumni"], [list.filter((r) => r.Email).length, "with email"], [ordered.length, "companies"], [list.filter((r) => r.Status === "Referral Asked").length, "asked"]]);
  if (!ordered.length) return `<div class="empty">No referral contacts yet.</div>`;
  return ordered.map(([company, people]) => {
    people.sort((a, b) => (b["NITR Alum"] === "Yes") - (a["NITR Alum"] === "Yes"));
    return `<div class="company-block"><h3>${esc(company)}</h3>
      <div class="sub">For <a href="${safeUrl(people[0]["Job URL"])}" target="_blank" rel="noopener">${esc(people[0]["For Job"])}</a></div>
      ${people.map((p) => personHtml(p, false)).join("")}</div>`;
  }).join("");
}

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return r.json().catch(() => ({ error: `HTTP ${r.status}` }));
}

// Jobs already emailed with the bell (logged in the notes table), matched by job link.
const sentFor = (j) => S.data.notes.find((n) => n["Job Link"] === j["Apply URL"] && String(n.Reminder).startsWith("Sent"));

async function emailJob(jobId, btn) {
  const j = S.data.jobs.find((r) => r["Job ID"] === jobId);
  if (!j || btn.disabled) return;
  btn.disabled = true; btn.textContent = "Sending...";
  const res = await post("/api/remind", { company: j.Company, title: j["Job Title"], link: j["Apply URL"], found: j["Date Found"] })
    .catch(() => ({ error: "Could not reach the dashboard" }));
  if (res.ok) { S.data.notes.unshift(res.note); toast(`Emailed to ${res.to}`); }
  else toast(res.error || "Email failed");
  render();
}

function render() {
  for (const k of ["jobs", "posts", "referrals"]) $(`#c-${k}`).textContent = S.data[k].length || "";
  $("#srcwrap").style.display = $("#tierwrap").style.display = S.tab === "jobs" ? "" : "none";
  $("#agencywrap").style.display = S.tab === "posts" ? "" : "none";
  $("#view").innerHTML = S.tab === "jobs" ? renderJobs() : S.tab === "posts" ? renderPosts() : renderReferrals();
}

document.addEventListener("click", (e) => {
  const t = e.target.closest("button, th");
  if (!t) return;
  if (t.dataset.tab) { S.tab = t.dataset.tab; document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === t)); render(); }
  else if (t.dataset.toggle) { const id = t.dataset.toggle; S.open.has(id) ? S.open.delete(id) : S.open.add(id); render(); }
  else if (t.dataset.sort) { const k = t.dataset.sort; S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : -1 }; render(); }
  else if (t.dataset.copy !== undefined) copy(t.dataset.copy);
  else if (t.dataset.remind) emailJob(t.dataset.remind, t);
  else if (t.hasAttribute("data-expand")) { const el = t.closest(".card").querySelector(".text"); el.classList.toggle("open"); t.textContent = el.classList.contains("open") ? "Collapse" : "Show full text"; }
});

const keyOf = { jobs: (r) => r["Job ID"], posts: (r) => r["Post Key"], referrals: (r) => `${r["Profile URL"]}||${r.Company}` };

document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.classList.contains("done-box")) {
    const { kind, key } = el.dataset, done = el.checked;
    const row = S.data[kind].find((r) => keyOf[kind](r) === key);
    if (row) row.Done = done ? "TRUE" : "FALSE";
    render();  // colour the row immediately, then save
    const res = await fetch("/api/done", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind, key, done }) }).then((r) => r.json()).catch(() => ({}));
    if (res.ok) toast(done ? "Marked done" : "Unmarked");
    else { if (row) row.Done = done ? "FALSE" : "TRUE"; render(); toast("Could not save - check the dashboard is running"); }
    return;
  }
  if (el.classList.contains("status")) {
    const { kind, key } = el.dataset;
    const res = await fetch("/api/status", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind, key, status: el.value }) }).then((r) => r.json());
    if (res.ok) {
      const row = S.data[kind].find((r) => keyOf[kind](r) === key);
      if (row) row.Status = el.value;
      toast(`Saved: ${el.value}`);
    } else toast("Could not save status");
    return;
  }
  render();
});
["#q", "#minscore"].forEach((s) => $(s).addEventListener("input", render));

$("#refresh").onclick = () => load(true).then(() => toast("Refreshed"));

async function pollRun() {
  const st = await fetch("/api/run").then((r) => r.json());
  const box = $("#runlog");
  box.style.display = "block";
  box.textContent = st.log.join("\n") || "Starting...";
  box.scrollTop = box.scrollHeight;
  $("#runbtn").disabled = st.running;
  $("#runbtn").textContent = st.running ? "Running..." : "Run search now";
  if (st.running) return setTimeout(pollRun, 2500);
  if (st.error) toast("Run failed: " + st.error);
  else if (st.summary) { toast(`Done: ${JSON.stringify(st.summary)}`); load(true); }
  setTimeout(() => (box.style.display = "none"), 8000);
}
$("#runbtn").onclick = async () => {
  const r = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ what: ["jobs", "posts"] }) });
  if (r.status === 409) toast("A run is already in progress");
  pollRun();
};

(async () => {
  S.meta = await fetch("/api/meta").then((r) => r.json());
  $("#minscore").value = S.meta.min_score;
  $("#tier").innerHTML += (S.meta.tiers || []).map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
  $("#status").innerHTML += S.meta.statuses.map((s) => `<option>${esc(s)}</option>`).join("");
  const st = await fetch("/api/run").then((r) => r.json());
  if (st.running) pollRun();
  load();
})();
