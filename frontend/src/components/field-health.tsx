import { useState } from "react";
import { factValue, localDate, verdictCopy } from "../presentation";
import type { FactKind, GroundedFact, Locale, Parcel, SensorScorecard, TrustGrade } from "../types/contracts";
import "../styles/field-health.css";

const T = {
  en: {
    health: "Sensor health", readings: "Key readings", setup: "Field setup", latest: "Latest observation",
    raw: "Raw data says", cleaned: "Cleaned data says", excluded: "excluded from advice", ok: "OK",
    assumed: "assumed", synthetic: "synthetic", notAssessed: "not assessed", probe: "Probe",
    showAll: (n: number) => `Show all ${n} facts`, showLess: "Show fewer", score: "score",
    observed: "Measured", derived: "Calculated", reference: "Reference", assumption: "Assumption",
    area: "Area", irrigation: "Irrigation type", tariff: "Water tariff", baseline: "Calendar baseline dose",
    horizon: "Scenario horizon", dose: "Default dose", fc: "Field-capacity tension", refill: "Refill threshold", flow: "Flow",
    days: "days", drip: "Drip", sprinkler: "Sprinkler",
    vars: { soil_tension: "Soil tension", soil_moisture: "Soil moisture", air_temp: "Air temperature", rh: "Humidity", rain: "Rain", soil_temp: "Soil temperature", leaf_wet: "Leaf wetness" } as Record<string, string>,
    issues: { STUCK: "stuck value", SPIKE: "spikes", OUT_OF_RANGE: "out of range", AIR_GAP: "ignored irrigation", OUTAGE: "data gap" } as Record<string, string>,
  },
  el: {
    health: "Υγεία αισθητήρων", readings: "Βασικές μετρήσεις", setup: "Ρυθμίσεις αγροτεμαχίου", latest: "Τελευταία παρατήρηση",
    raw: "Τα ακατέργαστα δεδομένα λένε", cleaned: "Τα ελεγμένα δεδομένα λένε", excluded: "εκτός συστάσεων", ok: "Εντάξει",
    assumed: "υπόθεση", synthetic: "συνθετικό", notAssessed: "δεν αξιολογήθηκε", probe: "Αισθητήρας",
    showAll: (n: number) => `Εμφάνιση και των ${n} στοιχείων`, showLess: "Λιγότερα", score: "βαθμός",
    observed: "Μετρημένα", derived: "Υπολογισμένα", reference: "Αναφορά", assumption: "Υπόθεση",
    area: "Έκταση", irrigation: "Τύπος άρδευσης", tariff: "Τιμή νερού", baseline: "Βασική δόση προγράμματος",
    horizon: "Ορίζοντας σεναρίου", dose: "Προεπιλεγμένη δόση", fc: "Τάση υδατοϊκανότητας", refill: "Όριο ποτίσματος", flow: "Παροχή",
    days: "ημέρες", drip: "Στάγδην", sprinkler: "Καταιονισμός",
    vars: { soil_tension: "Τάση νερού εδάφους", soil_moisture: "Υγρασία εδάφους", air_temp: "Θερμοκρασία αέρα", rh: "Υγρασία αέρα", rain: "Βροχή", soil_temp: "Θερμοκρασία εδάφους", leaf_wet: "Διαβροχή φύλλων" } as Record<string, string>,
    issues: { STUCK: "κολλημένη τιμή", SPIKE: "απότομες αιχμές", OUT_OF_RANGE: "εκτός ορίων", AIR_GAP: "αγνόησε το πότισμα", OUTAGE: "κενό δεδομένων" } as Record<string, string>,
  },
};

const gradeClass: Record<TrustGrade, string> = { A: "ok", B: "ok", C: "warn", D: "bad" };
const probeNo = (id: string) => id.match(/(?:gateway|probe)_?(\d+)/i)?.[1] ?? id.match(/(\d+)/)?.[1];
const num = (v: number, d: number, locale: Locale) =>
  new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: d }).format(v);

function Health({ s, locale }: { s: SensorScorecard; locale: Locale }) {
  const t = T[locale];
  const n = probeNo(s.sensor_id);
  const chips = Object.entries(s.flag_counts).filter(([, c]) => c > 0);
  return (
    <li className="fh-sensor" title={s.sensor_id}>
      <span className={`fh-grade fh-${gradeClass[s.grade]}`} aria-label={`${s.grade}`}>{s.grade}</span>
      <div className="fh-sensor-main">
        <div className="fh-sensor-head">
          <strong>{t.vars[s.variable] ?? s.variable}</strong>
          <span className="fh-muted">{n ? `${t.probe} #${n}` : s.sensor_id} · {t.score} {num(s.score, 0, locale)}</span>
        </div>
        <div className="fh-sensor-meta">
          <span className={s.top_issue ? "fh-issue" : "fh-okText"}>{s.top_issue ? (t.issues[s.top_issue] ?? s.top_issue) : t.ok}</span>
          {chips.map(([k, c]) => <span key={k} className="fh-chip" title={k}>{t.issues[k] ?? k} {num(c, 0, locale)}</span>)}
          {s.excluded_from_advice && <span className="fh-tag fh-tag-bad">{t.excluded}</span>}
        </div>
      </div>
    </li>
  );
}

function Row({ fact, locale }: { fact: GroundedFact; locale: Locale }) {
  const t = T[locale];
  const tag = fact.origin === "assumed" ? t.assumed : fact.origin === "synthetic" ? t.synthetic : null;
  return (
    <li className="fh-row" title={fact.fact_id}>
      <span className="fh-label">{plainLabel(locale === "el" ? fact.label_el : fact.label_en, locale)}</span>
      <span className="fh-val">
        {fact.value === null ? t.notAssessed : factValue(fact, locale)}
        {tag && <span className="fh-tag">{tag}</span>}
      </span>
    </li>
  );
}

export function FieldHealth({ parcel, locale }: { parcel: Parcel; locale: Locale }) {
  const t = T[locale];
  const [all, setAll] = useState(false);
  const a = parcel.assumptions;
  const kinds: FactKind[] = ["observed", "derived", "reference"];
  const facts = parcel.facts.filter(f => f.kind !== "assumption" && !/trust grade/i.test(f.label_en));
  const sorted = kinds.flatMap(k => facts.filter(f => f.kind === k));
  const shown = all ? sorted : sorted.slice(0, 10);
  const setup: [string, string, boolean][] = [
    [t.area, `${num(a.area_ha, 2, locale)} ha`, true],
    [t.irrigation, a.irrigation_type === "drip" ? t.drip : t.sprinkler, true],
    [t.tariff, `€${num(a.tariff_eur_m3, 2, locale)}/m³`, true],
    [t.baseline, `${num(a.baseline_mm, 1, locale)} mm`, true],
    [t.horizon, `${num(a.horizon_days, 0, locale)} ${t.days}`, true],
    [t.dose, `${num(a.default_mm, 1, locale)} mm`, true],
    [t.fc, `${num(a.kpa_fc, 0, locale)} kPa`, true],
    [t.refill, `${num(a.kpa_refill, 0, locale)} kPa`, true],
    [t.flow, `${num(a.flow_mm_per_hour, 1, locale)} mm/h`, true],
  ];
  const vp = parcel.verdict_pair;
  return (
    <div className="fh-root">
      <div className="fh-latest">
        <span className="fh-h">{t.latest}</span>
        <span className="fh-latest-date">{parcel.latest_obs_utc ? localDate(parcel.latest_obs_utc, locale) : t.notAssessed}</span>
        <span className="fh-pill">{t.raw}: <b>{verdictCopy[vp.raw][locale]}</b></span>
        <span className="fh-pill fh-pill-brand">{t.cleaned}: <b>{verdictCopy[vp.cleaned][locale]}</b></span>
      </div>
      <div className="fh-grid">
        <section className="fh-card fh-wide">
          <h3 className="fh-h">{t.health}</h3>
          {parcel.scorecards.length === 0 ? <p className="fh-muted">{t.notAssessed}</p> :
            <ul className="fh-list fh-sensors">{parcel.scorecards.map(s => <Health key={s.sensor_id + s.variable} s={s} locale={locale} />)}</ul>}
        </section>
        <section className="fh-card">
          <h3 className="fh-h">{t.readings}</h3>
          {sorted.length === 0 ? <p className="fh-muted">{t.notAssessed}</p> : <>
            <ul className="fh-list">{shown.map(f => <Row key={f.fact_id} fact={f} locale={locale} />)}</ul>
            {sorted.length > 10 && <button type="button" className="fh-toggle" onClick={() => setAll(v => !v)}>
              {all ? t.showLess : t.showAll(sorted.length)}</button>}
          </>}
        </section>
        <section className="fh-card">
          <h3 className="fh-h">{t.setup} <span className="fh-tag">{t.assumed}</span></h3>
          <ul className="fh-list">
            {setup.map(([l, v]) => <li key={l} className="fh-row"><span className="fh-label">{l}</span><span className="fh-val">{v}</span></li>)}
          </ul>
        </section>
      </div>
    </div>
  );
}

const VAR_NAMES: Record<string, [string, string]> = {
  air_temp: ["air temperature", "θερμοκρασία αέρα"], leaf_wet: ["leaf wetness", "υγρασία φύλλων"], rain: ["rain", "βροχή"],
  rh: ["humidity", "υγρασία αέρα"], soil_temp: ["soil temperature", "θερμοκρασία εδάφους"],
  soil_tension: ["soil tension", "τάση εδάφους"], soil_moisture: ["soil moisture", "υγρασία εδάφους"],
};
function plainLabel(label: string, locale: Locale) {
  return label
    .replace(/\s*\(gateway_(\d+)\/node_\d+\)/g, (_m, n) => (locale === "el" ? " (αισθητήρας #" : " (probe #") + n + ")")
    .replace(/\b(air_temp|leaf_wet|rain|rh|soil_temp|soil_tension|soil_moisture)\b/g, v => VAR_NAMES[v][locale === "el" ? 1 : 0]);
}
