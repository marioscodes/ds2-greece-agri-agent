import { useEffect, useState } from "react";
import { api } from "../api";
import { badgeHelp, localDate, plainTest, plainText, verdictCopy } from "../presentation";
import type { Locale, ParcelSummary, StatusResponse, Verdict } from "../types/contracts";
import "../styles/farm-overview.css";
import { Plain } from "../plain";

const words = {
  en: {
    title: "Farm overview", dq: "How good is the data", src: "Where the data comes from",
    check: "Fields where the sensor needs checking", water: "Fields to water", fine: "Fields that are fine",
    field: "Field", verdict: "Advice", trust: "Sensor trust", tension: "Soil dryness", reserve: "Water left",
    loading: "Loading fields", error: "Could not load fields.", na: "can't estimate yet",
    plain: { CHECK_SENSOR: "Check the sensor", WATER: "Water now", NO_WATER: "No water needed" } as Record<Verdict, string>,
    clock: "Latest reading", cadence: "New reading every", data: "Kind of data", span: "Days of history",
    days: "days", min: "min", regression: "Fault test", falseEv: "False alarms on healthy data", tokens: "LLM context tokens", hour: "hour", hours: "hours",
    snapshot: "Saved real readings", live: "Live", fixtures: "Simulated data", real: "real", assumed: "assumed", synthetic: "simulated",
    earlier: "Earlier DS2 download", earlierHelp: "Real readings downloaded from DS2 earlier. Not a live check.", window: "Period", unknown: "period unknown", used: "used for",
  },
  el: {
    title: "Επισκόπηση αγροκτήματος", dq: "Πόσο καλά είναι τα δεδομένα", src: "Από πού προέρχονται τα δεδομένα",
    check: "Αγροτεμάχια με αισθητήρα προς έλεγχο", water: "Αγροτεμάχια για πότισμα", fine: "Αγροτεμάχια σε καλή κατάσταση",
    field: "Αγροτεμάχιο", verdict: "Σύσταση", trust: "Αξιοπιστία αισθητήρα", tension: "Ξηρότητα εδάφους", reserve: "Νερό που απομένει",
    loading: "Φόρτωση αγροτεμαχίων", error: "Αδυναμία φόρτωσης αγροτεμαχίων.", na: "δεν μπορούμε να εκτιμήσουμε ακόμα",
    plain: { CHECK_SENSOR: "Ελέγξτε τον αισθητήρα", WATER: "Πότισμα τώρα", NO_WATER: "Δεν χρειάζεται πότισμα" } as Record<Verdict, string>,
    clock: "Τελευταία μέτρηση", cadence: "Νέα μέτρηση κάθε", data: "Είδος δεδομένων", span: "Ημέρες ιστορικού",
    days: "ημέρες", min: "λεπτά", regression: "Δοκιμή βλαβών", falseEv: "Λανθασμένοι συναγερμοί σε υγιή δεδομένα", tokens: "Tokens πλαισίου LLM", hour: "ώρα", hours: "ώρες",
    snapshot: "Αποθηκευμένες πραγματικές μετρήσεις", live: "Ζωντανά", fixtures: "Προσομοιωμένα δεδομένα", real: "πραγματικά", assumed: "υπόθεση", synthetic: "προσομοίωση",
    window: "Περίοδος", earlier: "Προηγούμενη λήψη από το DS2", earlierHelp: "Πραγματικές μετρήσεις που κατέβηκαν νωρίτερα από το DS2. Όχι ζωντανός έλεγχος.", unknown: "άγνωστη περίοδος", used: "χρήση",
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
    [t.cadence, m.cadence_s ? (m.cadence_s % 3600 === 0 ? nf.format(m.cadence_s / 3600) + " " + (m.cadence_s === 3600 ? t.hour : t.hours) : nf.format(m.cadence_s / 60) + " " + t.min) : t.na],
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
                    <div className="fo-headline">{plainText(locale === "el" ? p.headline_el : p.headline_en, locale)}</div></td>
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
          <p className="fo-note">{/synthetic/i.test(ps.regression) && <span className="fo-tag" title={badgeHelp.synthetic[locale]}>{t.synthetic}</span>} {ps.regression ? plainTest(ps.regression, locale) : t.na}</p>
        </div>
        <div className="fo-card">
          <h3 className="fo-label">{t.src}</h3>
          <ul className="fo-list">
            {status.provenance.map(p => (
              <li key={p.source_dataset_id}>
                <b><Plain text={p.title} locale={locale} /></b>
                <div><span className="fo-badge" title={p.badge === "DS2-LIVE" ? t.earlierHelp : badgeHelp[p.badge]?.[locale]}>{p.badge === "DS2-LIVE" ? t.earlier : p.badge}</span>{p.origin !== "real" && <span className="fo-tag" title={badgeHelp[p.origin]?.[locale]}>{t[p.origin]}</span>}
                  <span className="fo-muted"> {p.window_start_utc && p.window_end_utc ? localDate(p.window_start_utc, locale).split(",")[0] + " – " + localDate(p.window_end_utc, locale).split(",")[0] : t.unknown}</span></div>
              </li>))}
            {status.citations.slice(0, 2).map(c => (
              <li key={c.short}><span className="fo-badge fo-ref" title={badgeHelp["METHOD-REF"][locale]}>METHOD-REF</span> {c.short}<div className="fo-muted"><Plain text={c.used_for_en} locale={locale} /></div></li>))}
          </ul>
        </div>
      </div>
    </section>
  );
}

function cap(text: string) { return text ? text.charAt(0).toLocaleUpperCase() + text.slice(1) : text; }
