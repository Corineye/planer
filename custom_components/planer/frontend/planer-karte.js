// Kleine Schicht-Karte fürs Dashboard, wie das Schichten-Widget der Kalender-App.
// Klein: heute und morgen. Woche: die nächsten sieben Tage. Groß: ganze Wochen ab dieser,
// mit den Schichten der anderen Person als schmalem Streifen darunter. Antippen öffnet den Planer.
(() => {
  if (customElements.get("planer-schicht-card")) return;
  const WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const plus = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const wt = (d) => (d.getDay() + 6) % 7;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const farbe = (f) => (/^#[0-9a-fA-F]{6}$/.test(f || "") ? f : "#8e8e93");
  const zeit = (a) => (a && a.von && a.bis ? `${a.von}–${a.bis}` : "");

  class PlanerSchichtCard extends HTMLElement {
    static getStubConfig() { return { groesse: "klein" }; }
    static getConfigForm() {
      return {
        schema: [
          { name: "groesse", selector: { select: { mode: "dropdown", options: [
            { value: "klein", label: "Klein: heute und morgen" },
            { value: "woche", label: "Woche: die nächsten 7 Tage" },
            { value: "gross", label: "Groß: Wochen mit der anderen Person" },
            { value: "naechste", label: "Klein: nächste Schicht von beiden" },
            { value: "woche_beide", label: "Klein: Woche von beiden" },
          ] } } },
          { name: "wochen", selector: { number: { min: 2, max: 6, mode: "box" } } },
          { name: "titel", selector: { text: {} } },
        ],
        computeLabel: (s) => ({ groesse: "Größe", wochen: "Wochen (nur Groß)", titel: "Titel (leer = keiner)" }[s.name]),
      };
    }
    setConfig(c) { this._c = { groesse: "klein", wochen: 4, ...c }; this._zeichnen(); }
    getCardSize() { return { klein: 2, woche: 2, naechste: 2, woche_beide: 2, gross: 4 + Math.max(0, (this._c?.wochen || 4) - 3) }[this._c?.groesse] || 2; }
    getGridOptions() {
      const g = this._c?.groesse;
      return g === "gross" ? { columns: 12, rows: 2 + (this._c.wochen || 4), min_columns: 6 } : g === "woche" ? { columns: 12, rows: 2, min_columns: 6 } : { columns: 6, rows: 2, min_columns: 3 };
    }
    set hass(h) {
      const erst = !this._hass;
      this._hass = h;
      if (erst) this._laden();
    }
    connectedCallback() {
      if (this._hass && !this._abo) this._abonnieren();
      // Tageswechsel ohne Neuladen
      this._uhr = setInterval(() => { if (this._tag !== iso(new Date())) this._zeichnen(); }, 60000);
    }
    disconnectedCallback() {
      clearInterval(this._uhr);
      this._abo?.then((ab) => ab()).catch(() => {});
      this._abo = null;
    }
    async _laden() {
      try {
        const d = await this._hass.callWS({ type: "planer/lesen" });
        this._d = { ich: d.ich, personen: d.personen || [], schichten: d.schichten || {} };
        this._fehler = "";
      } catch (e) { this._fehler = e.code === "unknown_command" ? "Planer ist nicht eingerichtet." : "Schichten konnten nicht geladen werden."; }
      if (!this._abo && this.isConnected) this._abonnieren();
      this._zeichnen();
    }
    _abonnieren() {
      try {
        this._abo = this._hass.connection.subscribeMessage(() => {
          clearTimeout(this._neu);
          this._neu = setTimeout(() => this._laden(), 300);
        }, { type: "planer/abonnieren" });
        this._abo.catch(() => { this._abo = null; });
      } catch (e) { this._abo = null; }
    }
    _am(person, tag) {
      const p = this._d?.schichten?.[person];
      const id = p?.tage?.[tag];
      return id ? (p.arten || []).find((a) => a.id === id) || null : null;
    }
    _marke(a, px) {
      return `<span class="marke ${a ? "" : "leer"}" style="--k:${a ? farbe(a.farbe) : "transparent"};--g:${px}px" aria-hidden="true">${a ? esc(a.kurz) : "–"}</span>`;
    }
    _tagZeile(wann, a) {
      return `<div class="tag">${this._marke(a, 34)}<div class="text"><small>${wann}</small><b>${esc(a?.name || "Keine Schicht")}</b>${zeit(a) ? `<small>${esc(zeit(a))}</small>` : ""}</div></div>`;
    }
    // Personen mit Schichtplan, ich zuerst
    _personen() {
      const d = this._d;
      return Object.keys(d.schichten).filter((p) => (d.schichten[p]?.arten || []).length).sort((a, b) => (a === d.ich ? -1 : b === d.ich ? 1 : 0));
    }
    _vorname(p) { return ((this._d.personen.find((x) => x.id === p) || {}).name || "?").split(" ")[0]; }
    // Kleine Karten (2×2) mit beiden Personen: nächste Schicht oder die Woche ab heute
    _beide(art, jetzt) {
      const pers = this._personen();
      if (art === "naechste") {
        return `<div class="beide">${pers.map((p) => {
          let t = null, a = null;
          for (let i = 0; i < 60 && !a; i++) { t = plus(jetzt, i); a = this._am(p, iso(t)); }
          const i = a ? Math.round((new Date(t.getFullYear(), t.getMonth(), t.getDate()) - new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate())) / 864e5) : -1;
          const wann = !a ? "" : i === 0 ? "Heute" : i === 1 ? "Morgen" : `${WT[wt(t)]} ${t.getDate()}.`;
          return `<div class="tag">${this._marke(a, 32)}<div class="text"><small><b class="wer">${esc(this._vorname(p))}</b>${wann ? ` · ${wann}` : ""}</small><b>${esc(a?.name || "Keine Schicht geplant")}</b>${zeit(a) ? `<small>${esc(zeit(a))}</small>` : ""}</div></div>`;
        }).join("")}</div>`;
      }
      return `<div class="wb" style="--n:${pers.length}">
        <span></span>${[...Array(7)].map((_, i) => { const t = plus(jetzt, i); return `<small class="wbk ${i === 0 ? "heute" : ""}" aria-hidden="true">${WT[wt(t)][0]}<br>${t.getDate()}</small>`; }).join("")}
        ${pers.map((p) => `<small class="wbp" title="${esc(this._vorname(p))}">${esc(this._vorname(p)[0])}</small>${[...Array(7)].map((_, i) => {
          const t = plus(jetzt, i), a = this._am(p, iso(t));
          return `<span class="wbz" aria-label="${esc(`${this._vorname(p)}, ${WT[wt(t)]} ${t.getDate()}.: ${a ? `${a.name} ${zeit(a)}` : "keine Schicht"}`)}">${this._marke(a, 22)}</span>`;
        }).join("")}`).join("")}
      </div>`;
    }
    _zeichnen() {
      if (!this._c) return;
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      const jetzt = new Date();
      this._tag = iso(jetzt);
      const c = this._c, d = this._d;
      const ich = d?.ich;
      let inhalt;
      if (this._fehler) inhalt = `<p class="hinweis">${esc(this._fehler)}</p>`;
      else if (!d) inhalt = `<p class="hinweis">Lädt …</p>`;
      else if (!(d.schichten[ich]?.arten || []).length && !(c.groesse === "naechste" || c.groesse === "woche_beide") || !this._personen().length) inhalt = `<p class="hinweis">Noch keine Schichten</p>`;
      else if (c.groesse === "naechste" || c.groesse === "woche_beide") inhalt = this._beide(c.groesse, jetzt);
      else if (c.groesse === "woche") {
        inhalt = `<div class="woche">${[...Array(7)].map((_, i) => {
          const t = plus(jetzt, i), a = this._am(ich, iso(t));
          return `<div class="wtag ${i === 0 ? "heute" : ""}" aria-label="${esc(`${i === 0 ? "Heute" : `${WT[wt(t)]} ${t.getDate()}.`}: ${a ? `${a.name} ${zeit(a)}` : "keine Schicht"}`)}"><small aria-hidden="true">${i === 0 ? "Heute" : WT[wt(t)]}</small>${this._marke(a, 30)}<small class="nr" aria-hidden="true">${t.getDate()}.</small></div>`;
        }).join("")}</div>`;
      } else if (c.groesse === "gross") {
        const andere = Object.keys(d.schichten).filter((p) => p !== ich);
        const vorname = (p) => ((d.personen.find((x) => x.id === p) || {}).name || "?").split(" ")[0];
        const mo = plus(jetzt, -wt(jetzt));
        const wochen = Math.min(6, Math.max(2, +c.wochen || 4));
        inhalt = `<div class="gkopf"><b>${MON[jetzt.getMonth()]}</b>${andere.length ? `<small>${andere.map((p) => `<i class="strich"></i>${esc(vorname(p))}`).join(" ")}</small>` : ""}</div>
          <div class="raster" role="grid">${WT.map((w) => `<small class="kw" role="columnheader">${w}</small>`).join("")}
          ${[...Array(wochen * 7)].map((_, i) => {
            const t = plus(mo, i), tag = iso(t), a = this._am(ich, tag);
            const s = andere.map((p) => ({ p, a: this._am(p, tag) })).filter((x) => x.a);
            const sagen = `${t.getDate()}. ${MON[t.getMonth()]}: ${[a ? `ich ${a.name}` : "", ...s.map((x) => `${vorname(x.p)} ${x.a.name}`)].filter(Boolean).join(", ") || "keine Schicht"}`;
            return `<div class="zelle ${tag === this._tag ? "heute" : ""} ${tag < this._tag ? "vorbei" : ""}" role="gridcell" aria-label="${esc(sagen)}"><small class="nr" aria-hidden="true">${t.getDate()}</small>${this._marke(a, 26)}<span class="streifen" aria-hidden="true">${s.slice(0, 2).map((x) => `<i style="--k:${farbe(x.a.farbe)}"></i>`).join("")}</span></div>`;
          }).join("")}</div>`;
      } else {
        inhalt = `<div class="klein">${this._tagZeile("Heute", this._am(ich, this._tag))}${this._tagZeile("Morgen", this._am(ich, iso(plus(jetzt, 1))))}</div>`;
      }
      this.shadowRoot.innerHTML = `<style>
        :host{display:block}
        ha-card{height:100%;box-sizing:border-box;padding:14px 16px;cursor:pointer;overflow:hidden}
        ha-card:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
        h3{margin:0 0 10px;font-size:15px;font-weight:600;color:var(--primary-text-color)}
        small{color:var(--secondary-text-color);font-size:12px}
        .hinweis{margin:8px 0;color:var(--secondary-text-color);font-size:14px;text-align:center}
        .marke{flex:none;display:inline-grid;place-items:center;width:var(--g);height:var(--g);border-radius:50%;background:var(--k);font-weight:800;font-size:calc(var(--g) * .42);line-height:1;color:#fff;color:oklch(from var(--k) calc((0.72 - l) * 1000) 0 0)}
        .marke.leer{background:none;color:var(--secondary-text-color);box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--secondary-text-color) 45%,transparent)}
        .klein{display:grid;gap:10px}
        .tag{display:flex;align-items:center;gap:10px;min-width:0}
        .tag .text{display:grid;min-width:0}
        .tag b{font-size:14px;font-weight:600;color:var(--primary-text-color);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
        .beide{display:grid;gap:10px}
        .wer{color:var(--primary-text-color);font-weight:600;font-size:12px}
        .wb{display:grid;grid-template-columns:14px repeat(7,minmax(0,1fr));gap:4px 2px;align-items:center;justify-items:center}
        .wbk{text-align:center;font-size:10px;line-height:1.2}
        .wbk.heute{color:var(--primary-color);font-weight:700}
        .wbp{font-weight:700;color:var(--primary-text-color)}
        .wbz{display:grid;place-items:center}
        .wb .marke.leer{box-shadow:none;opacity:.6}
        .woche{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}
        .wtag{display:grid;justify-items:center;gap:4px}
        .wtag.heute small{color:var(--primary-color);font-weight:700}
        .gkopf{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px;color:var(--primary-text-color)}
        .strich{display:inline-block;width:14px;height:4px;border-radius:2px;background:var(--secondary-text-color);margin:0 4px 2px 0;vertical-align:middle}
        .raster{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:2px 4px}
        .kw{text-align:center;font-weight:600}
        .zelle{display:grid;justify-items:center;gap:2px;padding:2px 0 4px;border-radius:10px}
        .zelle.vorbei{opacity:.45}
        .zelle.heute{box-shadow:inset 0 0 0 1.5px var(--error-color,#ff3b30)}
        .zelle.heute .nr{color:var(--error-color,#ff3b30);font-weight:700}
        .nr{font-size:11px}
        .streifen{display:flex;gap:2px;height:4px}
        .streifen i{width:16px;height:4px;border-radius:2px;background:var(--k)}
      </style>
      <ha-card tabindex="0" role="button" aria-label="Schichtplan, öffnet den Planer">${c.titel ? `<h3>${esc(c.titel)}</h3>` : ""}${inhalt}</ha-card>`;
      const k = this.shadowRoot.querySelector("ha-card");
      const oeffnen = () => {
        history.pushState(null, "", "/planer");
        window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
      };
      k.addEventListener("click", oeffnen);
      k.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); oeffnen(); } });
    }
  }
  customElements.define("planer-schicht-card", PlanerSchichtCard);
  (window.customCards ||= []).push({ type: "planer-schicht-card", name: "Planer: Schichten", description: "Deine Schichten heute und morgen, die Woche oder mehrere Wochen", preview: true });
})();
