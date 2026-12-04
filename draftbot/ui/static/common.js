// Funzioni condivise tra la pagina completa (index.html) e il pannello compatto (panel.html):
// aiuti di formato e disegno di un pick e dei mazzi proposti. Scrivono negli elementi con gli id
// options, pack, arch, sigBox/signals, planBox/plan, pool/poolN, where, ctx, builds/buildList.

const $ = (id) => document.getElementById(id);
const pct = (x, d = 0) => x == null ? "–" : (x * 100).toFixed(d) + "%";
const pts = (x) => x == null ? "–" : (x >= 0 ? "+" : "") + (x * 100).toFixed(2);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const pips = (cols) => (cols || "").split("").map((c) => `<span class="pip" style="background:var(--${c})"></span>`).join("")
  || `<span class="pip" style="background:var(--C)"></span>`;

// incertezza in punti (deviazione standard): "±1,8"
const sdTxt = (sd) => sd == null || !(sd > 0) ? "" : `<span class="sd">±${(sd * 100).toFixed(1)}</span>`;

function qualityNote(ev) {
  // avviso sulle qualita' (set senza partite pubblicate): solo se la pagina ha il riquadro
  const box = document.getElementById("qnote");
  if (!box || !ev.quality) return;
  box.textContent = ev.quality.note;
  box.classList.toggle("hidden", !!ev.quality.game_data);
}

function qbar(q, sd) {
  // qualita' in punti: lo zero al 33% della barra, +12 punti a destra, -6 punti a sinistra
  const x = Math.max(-0.06, Math.min(0.12, q));
  const w = x >= 0 ? x / 0.12 * 67 : -x / 0.06 * 33;
  const left = x >= 0 ? 33 : 33 - w;
  // banda chiara: qualita' +- una deviazione standard (stessa scala della barra)
  const pos = (v) => { const y = Math.max(-0.06, Math.min(0.12, v)); return y >= 0 ? 33 + y / 0.12 * 67 : 33 - (-y) / 0.06 * 33; };
  const band = sd > 0 ? `<b style="left:${pos(q - sd)}%;width:${Math.max(1, pos(q + sd) - pos(q - sd))}%"></b>` : "";
  return `<span class="qbar">${band}<i style="left:${left}%;width:${w}%;background:${x >= 0 ? "var(--good)" : "var(--bad)"}"></i></span>`;
}

// Fase 22c: dai pick dei giocatori (modello del set): affinita' con il pool e carte che la alzano o abbassano
function pickModel(o) {
  const parts = Object.entries(o.pick_model || {}).filter(([, m]) => m.up.length || m.down.length).map(([n, m]) => {
    const up = m.up.length ? ` (la alzano ${m.up.map(([c]) => esc(c)).join(", ")})` : "";
    const down = m.down.length ? ` (la abbassano ${m.down.map(([c]) => esc(c)).join(", ")})` : "";
    const who = Object.keys(o.pick_model).length > 1 ? `${esc(n)}: ` : "";
    return `${who}con il tuo pool ${m.affinity >= 0 ? "+" : ""}${m.affinity.toFixed(2)}${up}${down}`;
  });
  return parts.length ? `<div class="why">dai pick dei giocatori: ${parts.join("; ")}</div>` : "";
}

function renderPick(ev) {
  qualityNote(ev);
  // mazzi proposti di un draft precedente: nella pagina completa restavano visibili durante il draft dopo
  const bl = document.getElementById("builds");
  if (bl && bl.dataset.draft && bl.dataset.draft !== ev.draft_id) bl.classList.add("hidden");
  $("where").textContent = `P${ev.pack} p${ev.pick}`;
  $("ctx").textContent = `${ev.set} · ${ev.format === "pick_two" ? "Pick Two" : "Premier"} · draft ${ev.draft_id.slice(0, 8)}`;
  const best = ev.options.length ? ev.options[0].value : 0;
  // Colori: verde se la prima dei forti e' anche la prima del motore; se no arancio (forti) e blu (motore)
  const layered = ev.options.length && ev.options[0].p_strong != null;
  const engIdx = layered ? ev.options.findIndex((o) => o.engine_best) : -1;
  const agree = !layered || engIdx <= 0;
  const role = (i) => !layered ? (i === 0 ? "first" : "") : agree ? (i === 0 ? "both" : "")
    : i === 0 ? "strong" : i === engIdx ? "engine" : "";
  const tag = {both: "forti e motore d'accordo", strong: "scelta dei forti", engine: "prima del motore"};
  $("options").innerHTML = (layered && !agree ? `<div class="legend"><span class="strong">■</span> scelta dei forti
    <span class="engine">■</span> prima del motore (non sono d'accordo)</div>` : "") + ev.options.map((o, i) => {
    const themes = Object.entries(o.themes || {}).filter(([, t]) => t.length)
      .map(([n, t]) => `${esc(n)}: ${esc(t.join(", "))}`).join("; ");
    const wheel = o.wheel_bonus ? ` · ritorno atteso ${pts(o.wheel_bonus)}` : "";
    const strong = o.p_strong != null ? ` · scelta dei forti ${Math.round(o.p_strong * 100)}%` : "";
    const r = role(i);
    return `<div class="opt ${r}">
      <span class="val">${pts(o.value)}</span>
      <div class="names">${i + 1}. ${o.cards.map(esc).join(" + ")}${tag[r] ? ` <span class="tag">${tag[r]}</span>` : ""}</div>
      <div class="why">mazzo ${pts(o.deck_gain)}${wheel}${strong}${i ? ` · ${pts(o.value - best)} dalla prima` : ""}</div>
      ${themes ? `<div class="why">temi: ${themes}</div>` : ""}
      ${pickModel(o)}
    </div>`;
  }).join("") || '<div class="empty">Nessuna opzione</div>';
  const reco = new Set(ev.options.length ? ev.options[0].cards : []);
  const engCards = new Set(engIdx > 0 ? ev.options[engIdx].cards : []);
  const rowCls = (n) => !layered ? (reco.has(n) ? "reco" : "")
    : reco.has(n) && (agree || engCards.has(n)) ? "both" : reco.has(n) ? "strong" : engCards.has(n) ? "engine" : "";
  const showWheel = ev.wheel_possible && ev.pack_cards.some((c) => c.wheel != null);
  $("pack").innerHTML = `<table><tr><th>Carta</th><th></th><th class="num">Qualità</th><th></th><th class="num">Costo</th>
    ${showWheel ? '<th class="num">Torna</th>' : ""}</tr>` + ev.pack_cards.map((c) => `<tr class="${rowCls(c.name)}">
      <td title="${esc(c.name)}">${esc(c.name)}${(c.links || []).map((l) => `<div class="small">${esc(l)}</div>`).join("")}</td><td>${pips(c.colors)}</td>
      <td class="num">${pts(c.q)}${sdTxt(c.q_sd)}</td><td>${qbar(c.q, c.q_sd)}</td><td class="num">${c.mv}</td>
      ${showWheel ? `<td class="num">${pct(c.wheel)}</td>` : ""}</tr>`).join("") + "</table>" +
    (ev.unknown_ids && ev.unknown_ids.length ? `<div class="small loss">ID senza corrispondenza: ${ev.unknown_ids.join(", ")}</div>` : "");
  $("arch").innerHTML = Object.entries(ev.archetypes).slice(0, 6).map(([a, p]) => `<div class="arch">
      <span>${pips(a)} <span class="small">${a}</span></span><span><span class="bar" style="width:${Math.max(2, p * 100)}%"></span></span>
      <span class="small" style="text-align:right">${pct(p)}</span></div>`).join("");
  if (ev.signals) {
    $("sigBox").classList.remove("hidden");
    const mx = Math.max(0.005, ...Object.values(ev.signals).map(Math.abs));
    $("signals").innerHTML = Object.entries(ev.signals).map(([c, v]) => `<div class="arch">
      <span>${pips(c)} <span class="small">${c}</span></span>
      <span><span class="bar" style="width:${Math.max(2, Math.abs(v) / mx * 100)}%;background:${v >= 0 ? "var(--good)" : "var(--bad)"}"></span></span>
      <span class="small" style="text-align:right">${pts(v)}</span></div>`).join("");
  }
  if (ev.plan) {
    const pl = ev.plan;
    $("planBox").classList.remove("hidden");
    $("plan").innerHTML = `<div class="small">costruisci <b>${pips(pl.building)} ${pl.building}</b>: ${pl.usable} carte utilizzabili, apertura ${pts(pl.open)}</div>
      <table><tr><th>Coppia</th><th class="num">Prob.</th><th class="num">Mazzo atteso</th><th class="num">Apertura</th><th class="num">Utilizzabili</th></tr>` +
      pl.rows.map((r) => `<tr class="${r.pair === pl.building ? "reco" : ""}"><td>${pips(r.pair)} <span class="small">${r.pair}</span></td>
        <td class="num">${pct(r.prob)}</td><td class="num">${pts(r.expected)}</td>
        <td class="num" style="color:${r.open >= 0 ? "var(--good)" : "var(--bad)"}">${pts(r.open)}</td><td class="num">${r.usable}</td></tr>`).join("") + "</table>" +
      (pl.alert ? `<div class="loss" style="margin-top:4px"><b>${esc(pl.alert)}</b></div>` : "") +
      (pl.note ? `<div class="small" style="margin-top:4px">${esc(pl.note)}</div>` : "");
  } else { $("planBox").classList.add("hidden"); }
  $("poolN").textContent = `(${ev.pool.length})` + (ev.pool_interaction ? ` · interazioni ${ev.pool_interaction.length}` : "");
  const counts = {};
  ev.pool.forEach((n) => counts[n] = (counts[n] || 0) + 1);
  $("pool").innerHTML = Object.entries(counts).map(([n, k]) => `<span>${esc(n)}${k > 1 ? " ×" + k : ""}</span>`).join("");
}

function renderBuilds(ev) {
  qualityNote(ev);
  $("builds").classList.remove("hidden");
  $("builds").dataset.draft = ev.draft_id;
  $("where").textContent = "draft concluso";
  $("ctx").textContent = `${ev.set} · ${ev.format === "pick_two" ? "Pick Two" : "Premier"} · draft ${ev.draft_id.slice(0, 8)}`;
  $("buildList").innerHTML = ev.builds.map((b, i) => {
    const curve = Object.entries(b.curve).map(([k, v]) => `${k}${k === "6" ? "+" : ""}: ${v}`).join(" · ");
    const basics = Object.entries(b.basics).map(([n, k]) => `${k} ${esc(n)}`).join(", ");
    return `<div class="build"><h3>${i + 1}. ${esc(b.label)} <span class="small">${pct(b.expected_wr, 1)}${b.wr_sd != null ? ` ±${(b.wr_sd * 100).toFixed(1)}` : ""}</span></h3>
      <div class="small">terre ${b.lands}: ${basics}${b.nonbasic_lands.length ? ", " + b.nonbasic_lands.map(esc).join(", ") : ""}</div>
      <div class="small">curva ${curve} · giocate da 2 mana: ${b.two_drops}${b.two_drops < 6 ? ' <span class="loss">(poche: i dati dicono almeno 6)</span>' : ""}
        · interazioni: ${b.interaction ?? "–"}${b.interaction != null && b.interaction < 5 ? ' <span class="loss">(sotto la media: ogni rimozione vale circa mezzo punto)</span>' : ""}</div>${b.notes.map((n) => `<div class="small">${esc(n)}</div>`).join("")}
      ${(b.alternatives || []).length ? `<div class="small" style="margin-top:4px"><b>quasi equivalenti</b> (entro 1 punto: il modello non le distingue, scegli tu):` +
        b.alternatives.map((a) => `<div class="small">· ${esc(a.card)} al posto di ${esc(a.instead_of)} <span style="float:right">${pts(a.delta)}</span></div>`).join("") + "</div>" : ""}
      <div style="margin-top:6px">${b.spells.map((c) => `<div class="small">${c.mv} · ${esc(c.name)} <span style="float:right">${pts(c.q)}</span></div>`).join("")}</div>
    </div>`;
  }).join("") || '<div class="empty">Nessuna build possibile con questo pool</div>';
}
