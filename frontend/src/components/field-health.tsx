import { useState } from "react";
import { badgeHelp, factValue, localDate, verdictCopy } from "../presentation";
import type { FactKind, GroundedFact, Locale, Parcel, SensorScorecard, TrustGrade } from "../types/contracts";
import "../styles/field-health.css";
import { Plain } from "../plain";

const T = {
  en: {
    health: "How the sensors are doing", readings: "Key readings", setup: "Field settings", latest: "Latest reading",
    raw: "Sensor alone says", cleaned: "After our checks", excluded: "not used for advice", ok: "OK",
    assumed: "assumed", synthetic: "simulated", notAssessed: "can't estimate yet", probe: "Sensor", noReading: "No reliable reading", trust: "trust",
    showAll: (n: number) => `Show all ${n} readings`, showLess: "Show fewer", score: "trust",
    observed: "Measured", derived: "Calculated", reference: "Reference", assumption: "Assumption", of100: "/100",
    area: "Area", irrigation: "Irrigation type", tariff: "Water tariff", baseline: "Usual scheduled watering",
    horizon: "Savings counted over", dose: "Usual dose", fc: "Soil is full of water at", refill: "Water when soil reaches", flow: "Water delivered per hour",
    days: "days", drip: "Drip", sprinkler: "Sprinkler",
    vars: { soil_tension: "How dry the soil is", soil_moisture: "Soil moisture", air_temp: "Air temperature", rh: "Air humidity", rain: "Rain", soil_temp: "Soil temperature", leaf_wet: "Leaf wetness" } as Record<string, string>,
    issues: { STUCK: "stuck on one value", SPIKE: "sudden jumps", OUT_OF_RANGE: "impossible values", AIR_GAP: "didn't react to watering", OUTAGE: "stopped sending data" } as Record<string, string>,
  },
  el: {
    health: "Πώς πάνε οι αισθητήρες", readings: "Βασικές μετρήσεις", setup: "Ρυθμίσεις αγροτεμαχίου", latest: "Τελευταία μέτρηση",
    raw: "Ο αισθητήρας μόνος του λέει", cleaned: "Μετά τους ελέγχους μας", excluded: "δεν χρησιμοποιείται για τη σύσταση", ok: "Εντάξει",
    assumed: "υπόθεση", synthetic: "προσομοίωση", notAssessed: "δεν μπορούμε να εκτιμήσουμε ακόμα", probe: "Αισθητήρας", noReading: "Καμία αξιόπιστη μέτρηση", trust: "εμπιστοσύνη",
    showAll: (n: number) => `Εμφάνιση και των ${n} μετρήσεων`, showLess: "Λιγότερα", score: "εμπιστοσύνη",
    observed: "Μετρημένα", derived: "Υπολογισμένα", reference: "Αναφορά", assumption: "Υπόθεση", of100: "/100",
    area: "Έκταση", irrigation: "Τύπος άρδευσης", tariff: "Τιμή νερού", baseline: "Συνηθισμένο πρόγραμμα ποτίσματος",
    horizon: "Εξοικονόμηση για", dose: "Συνηθισμένη δόση", fc: "Το έδαφος είναι γεμάτο νερό στα", refill: "Ποτίζουμε όταν το έδαφος φτάσει στα", flow: "Νερό ανά ώρα",
    days: "ημέρες", drip: "Στάγδην", sprinkler: "Καταιονισμός",
    vars: { soil_tension: "Πόσο ξερό είναι το έδαφος", soil_moisture: "Υγρασία εδάφους", air_temp: "Θερμοκρασία αέρα", rh: "Υγρασία αέρα", rain: "Βροχή", soil_temp: "Θερμοκρασία εδάφους", leaf_wet: "Διαβροχή φύλλων" } as Record<string, string>,
    issues: { STUCK: "κολλημένος στην ίδια τιμή", SPIKE: "απότομα άλματα", OUT_OF_RANGE: "αδύνατες τιμές", AIR_GAP: "δεν αντέδρασε στο πότισμα", OUTAGE: "σταμάτησε να στέλνει δεδομένα" } as Record<string, string>,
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
          <span className="fh-muted">{n ? `${t.probe} #${n}` : s.sensor_id} · {t.score} {num(s.score, 0, locale)}/100</span>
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
      <span className="fh-label"><Plain text={plainLabel(locale === "el" ? fact.label_el : fact.label_en, locale)} locale={locale} /></span>
      <span className="fh-val">
        {fact.value === null ? t.noReading : factValue(fact, locale)}
        {tag && <span className="fh-tag" title={badgeHelp[fact.origin]?.[locale]}>{tag}</span>}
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
          <h3 className="fh-h">{t.setup} <span className="fh-tag" title={badgeHelp.assumed[locale]}>{t.assumed}</span></h3>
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
  const el = locale === "el";
  const vn = (v: string) => VAR_NAMES[v]?.[el ? 1 : 0] ?? v.replace(/_/g, " ");
  const V = "(air_temp|leaf_wet|rain|rh|soil_temp|soil_tension|soil_moisture)";
  const cap = (x: string) => x.charAt(0).toLocaleUpperCase() + x.slice(1);
  let m: RegExpMatchArray | null;
  let out = label.replace(/\s*\(gateway_(\d+)\/node_\d+\)/g, (_m, n) => (el ? " (αισθητήρας #" : " (sensor #") + n + ")");
  if ((m = out.match(new RegExp("^Latest valid " + V + "(.*)$", "i")))) out = el ? cap(vn(m[1])) + " (τελευταία)" + m[2] : cap(vn(m[1])) + " (latest)" + m[2];
  else if ((m = out.match(new RegExp("^Readings rejected as out of range \\(" + V + "\\)(.*)$", "i")))) out = el ? "Αδύνατες τιμές που αφαιρέθηκαν: " + vn(m[1]) + m[2] : "Impossible " + vn(m[1]) + " readings removed" + m[2];
  else if ((m = out.match(/^Hours without received data(.*)$/i))) out = (el ? "Ώρες χωρίς δεδομένα" : "Hours with no data") + m[1];
  else if ((m = out.match(/^(.*)\bstuck hours\b(.*)$/i))) out = m[1] + (el ? "Ώρες κολλημένης τιμής" : "Hours stuck on one value") + m[2];
  if (el && (m = out.match(/^Μετρήσεις εκτός ορίων που απορρίφθηκαν \((.*)\)(.*)$/))) out = "Αδύνατες τιμές που αφαιρέθηκαν (" + m[1] + ")" + m[2];
  if (!el) out = out.replace(/Soil[- ]tension reserve/i, "Water left in soil").replace(/\bvs calendar\b/i, "vs usual schedule")
    .replace(/Scenario difference/i, "Water difference").replace(/\bprobe #/gi, "sensor #")
    .replace(/^Soil tension \(sensor #(\d+)\), last reading/i, "How dry the soil is (sensor #$1, latest)");
  out = out.replace(/\bpinned share\b/i, el ? "ποσοστό κολλημένων τιμών" : "share of stuck readings")
    .replace(/\bpinned since\b/i, el ? "κολλημένος από" : "stuck since")
    .replace(/\boutage hours\b/i, el ? "ώρες χωρίς δεδομένα" : "hours with no data")
    .replace(/\bkPa\b/g, "kPa");
  return out.replace(new RegExp("\\b" + V + "\\b", "g"), v => vn(v));
}
