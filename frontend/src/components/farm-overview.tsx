import { useEffect, useState } from "react";
import { api } from "../api";
import { localDate, verdictCopy } from "../presentation";
import type { Locale, ParcelSummary, StatusResponse, Verdict } from "../types/contracts";
import "../styles/farm-overview.css";

const words = {
  en: {
    title: "Farm overview", dq: "Data quality", src: "Sources & methods",
    check: "Fields needing a sensor check", water: "Fields to water", fine: "Fields fine",
    field: "Field", verdict: "Verdict", trust: "Trust", tension: "Soil tension", reserve: "Reserve",
    loading: "Loading fields", error: "Could not load fields.", na: "not assessed",
    plain: { CHECK_SENSOR: "Check the sensor", WATER: "Water now", NO_WATER: "No water needed" } as Record<Verdict, string>,
    clock: "Data up to", cadence: "Reading every", data: "Data source", span: "History",
    days: "days", min: "min", regression: "Fault test", falseEv: "False events on clean data", tokens: "LLM context tokens",
    snapshot: "Historical snapshot", live: "Live", fixtures: "Synthetic fixtures", real: "real", assumed: "assumed", synthetic: "synthetic",
    window: "Window", unknown: "window unknown", used: "used for",
  },
  el: {
    title: "Επισκόπηση αγροκτήματος", dq: "Ποιότητα δεδομένων", src: "Πηγές & μέθοδοι",
    check: "Αγροτεμάχια για έλεγχο αισθητήρα", water: "Αγροτεμάχια για πότισμα", fine: "Αγροτεμάχια εντάξει",
    field: "Αγροτεμάχιο", verdict: "Σύσταση", trust: "Αξιοπιστία", tension: "Τάση εδάφους", reserve: "Απόθεμα",
    loading: "Φόρτωση αγροτεμαχίων", error: "Αδυναμία φόρτωσης αγροτεμαχίων.", na: "δεν αξιολογήθηκε",
    plain: { CHECK_SENSOR: "Έλεγχος αισθητήρα", WATER: "Πότισμα τώρα", NO_WATER: "Δεν χρειάζεται πότισμα" } as Record<Verdict, string>,
    clock: "Δεδομένα έως", cadence: "Μέτρηση ανά", data: "Πηγή δεδομένων", span: "Ιστορικό",
    days: "ημέρες", min: "λεπτά", regression: "Δοκιμή σφαλμάτων", falseEv: "Ψευδή συμβάντα σε καθαρά δεδομένα", tokens: "Tokens πλαισίου LLM",
    snapshot: "Ιστορικό στιγμιότυπο", live: "Ζωντανά", fixtures: "Συνθετικά δεδομένα", real: "πραγματικά", assumed: "υπόθεση", synthetic: "συνθετικά",
    window: "Περίοδος", unknown: "άγνωστη περίοδος", used: "χρήση",
  },
};

export function FarmOverview({ status, parcelId, locale, onParcel }: { status: StatusResponse; parcelId: string; locale: Locale; onParcel?: (id: string) => void }) {
  const t = words[locale];
  const [rows, setRows] = useState<ParcelSummary[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const ctl = new AbortController();
    api.parcels(ctl.signal).then(r => { setRows([...r.parcels].sort((a, b) => a.urgency_rank - b.urgency_rank)); setFailed(false); })
      .catch(() => { if (!ctl.signal.aborted) setFailed(true); });
    return () => ctl.abort();
  }, []);
  const count = (v: Verdict) => rows?.filter(p => p.verdict === v).length ?? "–";
  const nf = new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: 1 });
  const m = status.manifest, ps = status.proof_stats;
  const tiles: [string, string][] = [
    [t.clock, localDate(m.demo_clock_utc, locale)],
    [t.data, t[m.data_source]],
    [t.cadence, m.cadence_s ? nf.format(m.cadence_s / 60) + " " + t.min : t.na],
    [t.span, nf.format(m.data_span_days) + " " + t.days],
    [t.falseEv, !ps.clean_false_events || /not assessed/i.test(String(ps.clean_false_events)) ? t.na : ps.clean_false_events],
  ];
  return (
    <section className="fo-root" aria-label={t.title}>
      <div className="fo-card">
        <h3 className="fo-label">{t.title}</h3>
        <div className="fo-counters">
          <div className="fo-counter fo-amber"><b>{count("CHECK_SENSOR")}</b><span>{t.check}</span></div>
          <div className="fo-counter fo-blue"><b>{count("WATER")}</b><span>{t.water}</span></div>
          <div className="fo-counter fo-green"><b>{count("NO_WATER")}</b><span>{t.fine}</span></div>
        </div>
        {failed ? <p className="fo-muted">{t.error}</p> : !rows ? <p className="fo-muted">{t.loading}</p> : (
          <div className="fo-scroll"><table className="fo-table">
            <thead><tr><th>{t.field}</th><th>{t.verdict}</th><th>{t.trust}</th><th className="fo-num">{t.tension}</th><th className="fo-num">{t.reserve}</th></tr></thead>
            <tbody>{rows.map(p => {
              const open = () => onParcel?.(p.parcel_id);
              return (
                <tr key={p.parcel_id} className={p.parcel_id === parcelId ? "fo-current" : ""} tabIndex={onParcel ? 0 : undefined}
                  aria-current={p.parcel_id === parcelId ? "true" : undefined}
                  onClick={open} onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } }}>
                  <td><b>{cap(locale === "el" ? p.crop_el : p.crop_en)}</b> <span className="fo-muted">{p.parcel_id}</span>
                    <div className="fo-headline">{locale === "el" ? p.headline_el : p.headline_en}</div></td>
                  <td><span className={"fo-chip fo-" + p.verdict} title={verdictCopy[p.verdict][locale]}>{t.plain[p.verdict]}</span></td>
                  <td>{p.trust_grade ? <span className={"fo-grade fo-g" + p.trust_grade}>{p.trust_grade}</span> : <span className="fo-muted">–</span>}</td>
                  <td className="fo-num">{p.latest_value_kpa === null ? "–" : Math.round(p.latest_value_kpa) + " kPa"}</td>
                  <td className="fo-num">{p.reserve_pct === null ? "–" : nf.format(p.reserve_pct) + "%"}</td>
                </tr>);
            })}</tbody>
          </table></div>
        )}
      </div>
      <div className="fo-grid">
        <div className="fo-card">
          <h3 className="fo-label">{t.dq}</h3>
          <div className="fo-tiles">{tiles.map(([k, v]) => <div key={k} className="fo-tile"><span>{k}</span><b>{v}</b></div>)}</div>
          <p className="fo-note">{/synthetic/i.test(ps.regression) && <span className="fo-tag">{t.synthetic}</span>} {ps.regression || t.na}</p>
        </div>
        <div className="fo-card">
          <h3 className="fo-label">{t.src}</h3>
          <ul className="fo-list">
            {status.provenance.map(p => (
              <li key={p.source_dataset_id}>
                <b>{p.title}</b>
                <div><span className="fo-badge">{p.badge === "DS2-LIVE" ? (locale === "el" ? "Ιστορική λήψη DS2" : "Historical DS2 fetch") : p.badge}</span>{p.origin !== "real" && <span className="fo-tag">{t[p.origin]}</span>}
                  <span className="fo-muted"> {p.window_start_utc && p.window_end_utc ? localDate(p.window_start_utc, locale).split(",")[0] + " – " + localDate(p.window_end_utc, locale).split(",")[0] : t.unknown}</span></div>
              </li>))}
            {status.citations.slice(0, 2).map(c => (
              <li key={c.short}><span className="fo-badge fo-ref">METHOD-REF</span> {c.short}<div className="fo-muted">{c.used_for_en}</div></li>))}
          </ul>
        </div>
      </div>
    </section>
  );
}

function cap(text: string) { return text ? text.charAt(0).toLocaleUpperCase() + text.slice(1) : text; }
