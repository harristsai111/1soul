import { songForm } from "./spotify.js";

const $ = selector => document.querySelector(selector);
const esc = text => String(text).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const icon = name => `<svg class="icon" aria-hidden="true"><use href="/icons.svg#${name}"/></svg>`;
const portrait = person => `<img class="portrait" src="/people/${person.id}.webp" alt="">`;
const state = { viewer: "maya", mode: "mine", people: [], list: [], index: 0, replays: {}, busy: false };
const current = () => state.list[state.index];

async function api(path, body) {
  const response = await fetch(`/api/${path}`, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error("Couldn't update the matchmaker.");
  return response.json();
}

function toast(text) {
  $("#toast").textContent = text;
  $("#toast").classList.add("visible");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("#toast").classList.remove("visible"), 2400);
}

function sheet(title, html) {
  $("#sheet-title").textContent = title;
  $("#sheet-body").innerHTML = html;
  $("#sheet").showModal();
  $("#sheet").scrollTop = 0;
}

function chooseProfile() {
  sheet("Viewing as", `<p>Switch sides to try another fictional member's sharing choices.</p>
    <div class="profiles">${state.people.map(p => `<button data-person="${p.id}" aria-pressed="${p.id === state.viewer}">
      ${portrait(p)} <span><b>${esc(p.name)}</b><small>${esc(p.city)}</small></span>
      ${p.id === state.viewer ? icon("check") : ""}
    </button>`).join("")}</div>`);
}

function explain() {
  sheet("How 1soul works", `
    <div class="steps">
      <section>${icon("lock")}<div><h3>Share a moment, not an account</h3>
        <p>These eight fictional profiles have already made some choices. Change any switch, or add one real song from a Spotify export. No app login is needed.</p></div></section>
      <section>${icon("spark")}<div><h3>See why two people fit</h3>
        <p>The agent checks only selected items on both sides. It looks for specific overlaps, skips known mainstream hits and gives independent connections extra weight. For trading it compares chart shapes, never amounts.</p></div></section>
      <section>${icon("message")}<div><h3>You get the last word</h3>
        <p>See the sources, try a different angle, then edit and copy the draft. Nothing is sent to another person.</p></div></section>
    </div>
    <p class="fine">This is a local demo. All pairs and profile switches are visible in this browser. Demo choices last for the browser session. Added tracks last only until the page reloads.</p>`);
}

function addSong() {
  sheet(`Add a song for ${state.me.name}`, "");
  songForm($("#sheet-body"), state.me, song => {
    $("#sheet").close();
    state.replays[state.viewer] = song;
    refresh();
  });
}

function plot(series) {
  const line = values => values.map((v, i) =>
    `${i ? "L" : "M"}${4 + 552 * i / (values.length - 1)},${56 - 50 * v}`).join("");
  return `<svg class="plot" viewBox="0 0 560 112" role="img" aria-label="Weekly chart shapes, scaled independently. No amounts.">
    <path d="M4 56h552" stroke="#dad2c9" stroke-dasharray="4 4"/>
    ${series.map((s, i) => `<path class="line line-${i}" d="${line(s)}"/>`).join("")}
  </svg>`;
}

function chart(intro, connection) {
  const pair = [intro.a, intro.b];
  return `<figure>${plot(pair.map(p => connection.shared[p.id].shape))}
    <figcaption>${pair.map((p, i) => `<span class="line-${i}">${esc(p.name)}</span>`).join("")}Shape only</figcaption>
  </figure>`;
}

function signalDetails(s) {
  switch (s.kind) {
    case "replay":
      return [s.track, s.label, `${s.plays} plays${s.b_side ? " · B-side" : ""}`];
    case "saved":
      return s.video ? [s.label, s.venue, `Saved clip · audience of ${s.audience}`]
        : [s.label, `${s.count} videos saved`, s.tried ? "Already tried" : "Never tried"];
    case "highlight":
      return [s.book, s.author, "1 highlight"];
    case "pnl":
      return [s.label, "Chart shape only", "Amounts hidden"];
  }
}

function signalRow(s) {
  const [title, sub, detail] = signalDetails(s);
  const cover = {
    "maya-sp-1": "kettle", "ada-sp-1": "kettle", "noor-sp-1": "harbour",
    "maya-sp-2": "summer", "priya-sp-1": "summer",
  }[s.id] || (s.kind === "highlight" ? "book" : null);
  const checked = s.id === "added" || state.me.shared.includes(s.id);
  const thumb = cover ? `<img src="/art/${cover}.webp" alt="">` : icon(s.kind === "replay" ? "music" : s.app);
  return `<label class="signal">
    <span class="thumb ${s.kind}">${thumb}</span>
    <span class="signal-text"><b>${esc(title)}</b><span>${esc(sub)}</span><small>${esc(detail)}</small></span>
    <input type="checkbox" role="switch" data-signal="${s.id}" ${checked ? "checked" : ""} aria-label="Share ${esc(title)}">
    ${s.favourite ? `<span class="excerpt">Favourite: ${esc(s.favourite)}</span>` : ""}
    ${s.shape ? plot([s.shape]) : ""}
  </label>${s.kind === "highlight" ? `<div class="excerpt">
    “${esc(s.label)}”
    <label class="note-choice">
      <input type="checkbox" data-signal="${s.id}-note" ${checked ? "" : "disabled"}
        ${state.me.shared.includes(`${s.id}-note`) ? "checked" : ""}>
      Include my note
    </label>
    <small>${esc(s.note)}</small>
  </div>` : ""}`;
}

function renderShares() {
  const me = state.me;
  const song = state.replays[me.id];
  const count = me.signals.filter(s => me.shared.includes(s.id)).length + Number(!!song);
  const groups = {};
  for (const s of me.signals) (groups[s.app] ??= []).push(s);
  if (song) (groups.spotify ??= []).push({ ...song, label: song.artist, kind: "replay", id: "added", app_name: "Spotify" });
  $("#expand").innerHTML = `What you share <span>${count} on</span>${icon("down")}`;
  $("#controls").innerHTML = `
    <div class="section-title"><h2>What you share</h2>
      <button id="clear" class="text-button" ${count ? "" : "disabled"}>Clear all</button>
    </div>
    <div class="panel shares">
      ${Object.entries(groups).map(([app, signals]) => `<section>
        <h3>${icon(app)}${esc(signals[0].app_name)}</h3>${signals.map(signalRow).join("")}
      </section>`).join("")}
      <button class="add" id="add">${icon(song ? "edit" : "plus")}${song ? "Replace added song" : "Add a Spotify song"}</button>
    </div>
    <p class="privacy">${icon("lock")}Only items both people choose to share can lead to an introduction.</p>
    <button id="reset" class="text-button">${icon("refresh")}Reset demo</button>`;
}

function renderPairs() {
  $("#expand").innerHTML = `Browse pairs <span>${state.list.length}</span>${icon("down")}`;
  $("#controls").innerHTML = `<div class="section-title"><h2>All pairs</h2><span>${state.list.length} pairs</span></div>
    <div class="panel pairs">${state.list.map(({ a, b, connections }, i) => `
      <button data-pair="${i}" aria-pressed="${i === state.index}">
        <span class="faces">${portrait(a)}${portrait(b)}</span>
        <span><b>${esc(a.name)} &amp; ${esc(b.name)}</b><small>${esc(connections.length > 1 ? "Two connections" : connections[0].headline)}</small></span>
        ${icon("chevron")}
      </button>`).join("")}
    </div><button id="reset" class="text-button">${icon("refresh")}Reset demo</button>`;
}

function artwork(connections) {
  const types = connections.map(c => c.type);
  if (types.includes("twin_charts")) return "charts";
  if (types.some(t => t.startsWith("same_sentence"))) return types.includes("same_track") ? "duet" : "chapter";
  if (types.includes("tiny_gig") || types.includes("same_clip")) return "gig";
  if (types.includes("never_tried") || types.includes("first_go_guide")) {
    return Object.values(connections[0].shared)[0].label === "Sourdough" ? "bread" : "climb";
  }
  return "records";
}

function sources(intro) {
  const apps = new Map();
  for (const c of intro.connections) {
    for (const s of Object.values(c.shared)) apps.set(s.app, s.app_name);
  }
  const badges = [...apps].map(([app, name]) => `<span>${icon(app)}<span>${esc(name)}</span></span>`);
  return `<button id="sources" aria-label="See what both shared" title="See what both shared" aria-haspopup="dialog">${badges.join("")}${icon("chevron")}</button>`;
}

function showEvidence() {
  const intro = current();
  sheet("What both shared", intro.connections.map(c => {
    const signal = c.shared[intro.a.id];
    const people = [intro.a, intro.b].map(p => {
      const s = c.shared[p.id];
      const detail = s.kind === "highlight" ? (s.note ? `“${esc(s.note)}”` : "Highlighted this sentence")
        : signalDetails(s).map(esc).join(" · ");
      return `<div><b>${icon(s.app)}${esc(p.name)} · ${esc(s.app_name)}</b><p>${detail}</p>
        ${s.favourite ? `<small>Favourite: ${esc(s.favourite)}</small>` : ""}</div>`;
    });
    return `<section class="evidence"><h3>${esc(c.headline)}</h3>
      ${signal.kind === "highlight" ? `<blockquote>“${esc(signal.label)}” <cite>${esc(signal.book)}</cite></blockquote>` : ""}
      ${signal.monthly_listeners ? `<p>${esc(signal.label)} · ${signal.monthly_listeners.toLocaleString("en")} monthly listeners</p>` : ""}
      ${signal.shape ? chart(intro, c) : `<div class="sides">${people.join("")}</div>`}
    </section>`;
  }).join("") + `<p class="fine">${icon("lock")}Only these selections went into this introduction.</p>`);
}

function renderDraft(edit = false) {
  const intro = current();
  const text = intro.draft ?? intro.messages[intro.angle ?? 0];
  $(".draft").innerHTML = `
    <div class="draft-title"><h3>${icon("message")}First message</h3>
      <span>${esc(intro.a.name)} ${icon("forward")} ${esc(intro.b.name)}</span>
    </div>
    ${edit ? `<textarea aria-label="First message" maxlength="1000" rows="4">${esc(text)}</textarea>` : `<p id="message">${esc(text)}</p>`}
    <div class="actions">
      ${edit ? `<button id="cancel" class="text-button">Cancel</button>
        <button id="save" class="primary">${icon("check")}Done</button>` : `
        <button id="another" class="text-button">${icon("shuffle")}Another idea</button>
        <button id="edit" class="text-button">${icon("edit")}Edit</button>
        <button id="copy" class="primary">${icon("copy")}Copy message</button>`}
    </div>`;
  if (edit) $(".draft textarea").focus();
}

function renderResult() {
  const mine = state.mode === "mine";
  const intro = current();
  $("#title").textContent = mine ? "Your introductions" : "Pair spotlight";
  $(".pager").hidden = state.list.length < 2;
  $("#position").textContent = intro ? `${state.index + 1} of ${state.list.length}` : "";
  if (!intro) {
    const empty = !state.me.shared.length && !state.replays[state.viewer];
    const mainstream = state.me.signals.some(s => state.me.shared.includes(s.id) && s.monthly_listeners > 100000);
    const message = empty ? "Choose a song, a highlight or another moment to start. Nothing is matched until both people share."
      : mainstream ? "A chart hit alone is too common to start a conversation. Try a less obvious favourite."
      : "Nobody else has shared a close enough match for these choices yet.";
    $("#result").innerHTML = `<section class="panel empty">
      <img src="/art/records.webp" alt=""><h2>${empty ? "Nothing shared yet" : "No introductions yet"}</h2>
      <p>${mine ? message : "Try changing a demo profile's sharing choices."}</p></section>`;
    return;
  }
  const { a, b, connections, reason } = intro;
  const [area, city] = a.city.split(", ");
  const location = b.city.endsWith(`, ${city}`) ? `${area} & ${b.city}` : `${a.city} · ${b.city}`;
  const charts = connections.find(c => c.type === "twin_charts");
  const art = artwork(connections);
  $("#result").innerHTML = `<article class="panel match">
    <div class="cover ${art}">
      <img class="art" src="/art/${art}.webp" alt="">
      <div class="faces">${portrait(a)}${portrait(b)}</div>
      <h2>${esc(a.name)} <i>&amp;</i> ${esc(b.name)}</h2>
      <p>${icon("pin")}${esc(location)}</p>
    </div>
    <div class="story">
      <div class="reason-title"><h3>${icon("spark")}Why this match</h3>${sources(intro)}</div>
      <p>${esc(reason)}</p>
      ${charts ? chart(intro, charts) : ""}
      <section class="draft"></section>
    </div>
  </article>`;
  const illustration = $(".art");
  illustration.onload = () => illustration.classList.add("ready");
  if (illustration.complete) illustration.classList.add("ready");
  renderDraft();
}

function showPair(index) {
  const size = state.list.length;
  state.index = (index + size) % size;
  if (state.mode === "all") {
    document.querySelectorAll("[data-pair]").forEach((b, i) => b.setAttribute("aria-pressed", i === state.index));
    const active = $('[data-pair][aria-pressed="true"]');
    if (active) active.scrollIntoView({ block: "nearest" });
  }
  renderResult();
}

async function refresh(change) {
  if (state.busy) return;
  state.busy = true;
  const keep = change?.id === state.viewer ? current()?.b.id : null;
  const focus = document.activeElement?.dataset.signal;
  try {
    if (change === "reset") {
      await api("reset", {});
      Object.assign(state, { viewer: "maya", mode: "mine", replays: {} });
    } else if (change) {
      if (change.signal_id === "added" || change.signal_id === "all") delete state.replays[state.viewer];
      if (change.signal_id !== "added") await api("share", change);
    }
    const mine = state.mode === "mine";
    const query = mine ? `?for=${state.viewer}` : "";
    const [people, me, list] = await Promise.all([
      state.people.length ? state.people : api("people"),
      api(`me?id=${state.viewer}`),
      api(`introductions${query}`, Object.keys(state.replays).length ? state.replays : undefined),
    ]);
    Object.assign(state, { people, me, list, index: Math.max(0, list.findIndex(i => i.b.id === keep)) });
    $("#profile").disabled = false;
    $("#profile").setAttribute("aria-label", `Viewing as ${me.name}. Switch demo profile`);
    $("#profile").innerHTML = `${portrait(me)}<span><small>Viewing as</small>${esc(me.name)}</span>${icon("down")}`;
    document.querySelectorAll("[data-mode]").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === state.mode));
    if (mine) renderShares(); else renderPairs();
    renderResult();
    if (focus) $(`[data-signal="${focus}"]`)?.focus({ preventScroll: true });
  } catch {
    state.list = [];
    $("#controls").innerHTML = "";
    $(".pager").hidden = true;
    $("#result").innerHTML = `<div class="panel empty"><h2>Couldn't refresh</h2>
      <p>Your changes may not have been saved. Check the server and try again.</p>
      <button id="retry" class="primary">Retry</button></div>`;
  } finally {
    state.busy = false;
  }
}

async function copyDraft() {
  const text = $("#message");
  try {
    await navigator.clipboard.writeText(text.textContent);
    toast("Message copied");
  } catch {
    window.getSelection().selectAllChildren(text);
    toast("Message selected. Use your device's Copy command.");
  }
}

$("#close").onclick = () => $("#sheet").close();
$("#sheet").onclose = () => $("#sheet-body").replaceChildren();
$("#profile").onclick = chooseProfile;
$("#help").onclick = explain;
$("#expand").onclick = () => {
  const button = $("#expand");
  button.setAttribute("aria-expanded", button.getAttribute("aria-expanded") !== "true");
};
$("#controls").onchange = e => {
  const input = e.target;
  if (state.busy) {
    input.checked = !input.checked;
    return;
  }
  refresh({ id: state.viewer, signal_id: input.dataset.signal, shared: input.checked });
};
document.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button || state.busy) return;
  const { mode, person, step, pair } = button.dataset;
  if (mode || person) {
    if (person) {
      state.viewer = person;
      $("#sheet").close();
    }
    state.mode = mode || "mine";
    $("#expand").setAttribute("aria-expanded", "false");
    return refresh();
  }
  if (step) return showPair(state.index + Number(step));
  if (pair !== undefined) {
    $("#expand").setAttribute("aria-expanded", "false");
    return showPair(Number(pair));
  }
  switch (button.id) {
    case "add": return addSong();
    case "clear": return refresh({ id: state.viewer, signal_id: "all", shared: false });
    case "reset": return refresh("reset");
    case "retry": return refresh();
    case "sources": return showEvidence();
    case "copy": return copyDraft();
    case "edit": return renderDraft(true);
    case "cancel": return renderDraft();
    case "save": {
      const text = $(".draft textarea").value.trim();
      if (!text) return toast("Write a message first");
      current().draft = text;
      return renderDraft();
    }
    case "another": {
      const intro = current();
      intro.angle = ((intro.angle ?? 0) + 1) % intro.messages.length;
      delete intro.draft;
      renderDraft();
      $("#another").focus({ preventScroll: true });
    }
  }
});

refresh();
