import { useEffect, useRef, useState } from "react";
import { Activity, ArrowUpRight, Check, Minus } from "lucide-react";
import { api } from "../api";
import { localDate } from "../presentation";
import type { Locale, StatusResponse, VerifyLiveResponse } from "../types/contracts";
import "../styles/xray.css";
import { Badge, Button, Card } from "./ui";

const catalog = "https://github.com/ds2-eu/HackathonDS2/blob/main/localcatalog/README.md";
const methodLinks = [
  { title: "Pearson et al. · Hampel filtering", url: "https://doi.org/10.1186/s13634-016-0383-6", match: /Hampel|Pearson/i },
  { title: "Shock & Wang · Soil water tension", url: "https://doi.org/10.21273/HORTSCI.46.2.178", match: /Watermark|Shock/i },
];

const words = {
  en: {
    title: "Verify DS2 data", button: "Verify live with DS2", retry: "Try again", checking: "Checking the DS2 endpoint…",
    unavailable: "Live check unavailable. The saved snapshot is still available.", comparable: "Comparable response",
    noOverlap: "Connected without comparable data", checked: "Checked", window: "Observation window",
    provenance: "Snapshot provenance", fetched: "Fetched", previous: "Historical DS2 fetch", synthetic: "Synthetic",
    regression: "Regression check", falseEvents: "Clean false events", capabilities: "Feed capabilities",
    available: "Available", missing: "Unavailable", catalog: "Local Catalog guide", intro: "Compare our saved readings with the live DS2 service.", sources: "Data sources", details: "Details", ok: "Live check passed",
  },
  el: {
    title: "Επαλήθευση δεδομένων DS2", button: "Ζωντανός έλεγχος DS2", retry: "Δοκιμάστε ξανά", checking: "Έλεγχος του DS2…",
    unavailable: "Ο ζωντανός έλεγχος δεν είναι διαθέσιμος. Το αποθηκευμένο στιγμιότυπο παραμένει διαθέσιμο.",
    comparable: "Συγκρίσιμη απάντηση", noOverlap: "Σύνδεση χωρίς συγκρίσιμα δεδομένα",
    checked: "Έλεγχος", window: "Περίοδος μετρήσεων", provenance: "Προέλευση στιγμιότυπου",
    fetched: "Ανάκτηση", previous: "Προηγούμενη ανάκτηση από το DS2", synthetic: "Συνθετικό",
    regression: "Δοκιμή παλινδρόμησης", falseEvents: "Ψευδείς σημάνσεις", capabilities: "Δυνατότητες ροής",
    available: "Διαθέσιμο", missing: "Μη διαθέσιμο", catalog: "Οδηγός Local Catalog", intro: "Σύγκριση των αποθηκευμένων μετρήσεων με την ζωντανή υπηρεσία DS2.", sources: "Πηγές δεδομένων", details: "Λεπτομέρειες", ok: "Ο ζωντανός έλεγχος πέτυχε",
  },
};

const capabilityLabels: Record<string, Record<Locale, string>> = {
  soil_tension: { en: "Soil tension", el: "Τάση νερού στο έδαφος" },
  stuck_vs_outage_test: { en: "Stuck probe vs. outage test", el: "Διάκριση κολλημένου αισθητήρα και διακοπής" },
  air_temp_rh: { en: "Air temperature and humidity", el: "Θερμοκρασία και υγρασία αέρα" },
  rain: { en: "Rain", el: "Βροχή" },
  irrigation_log: { en: "Irrigation log", el: "Ημερολόγιο ποτίσματος" },
  et0_comparison: { en: "Reference evapotranspiration comparison", el: "Σύγκριση εξατμισοδιαπνοής αναφοράς" },
};

function observationWindow(start: string | null, end: string | null, locale: Locale) {
  return [start, end].flatMap(value => value ? [localDate(value, locale)] : []).join(" → ");
}

export function ProofPanel({ status, locale }: { status: StatusResponse; locale: Locale }) {
  const copy = words[locale];
  const [result, setResult] = useState<VerifyLiveResponse>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function verify() {
    const controller = new AbortController();
    request.current = controller;
    setPending(true);
    setResult(undefined);
    setError(false);
    try {
      setResult(await api.verify(AbortSignal.any([controller.signal, AbortSignal.timeout(15000)])));
    } catch {
      if (!controller.signal.aborted) setError(true);
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  const unavailable = error || result?.call_status === "unavailable";
  const window = result && observationWindow(result.window_start_utc, result.window_end_utc, locale);
  const tryAgain = unavailable || Boolean(result);
  return <>
    <Card className="xray-card">
      <div className="xr-verify-head">
        <h3 className="panel-title">{copy.title}</h3>
        <p>{copy.intro}</p>
      </div>
      <h4 className="xr-label">{copy.sources}</h4>
      <ul className="xr-datasets">{status.provenance.map(item => {
        const w = observationWindow(item.window_start_utc, item.window_end_utc, locale);
        return <li key={item.source_dataset_id}>
          <div className="panel-heading">
            <strong lang="en">{item.title}</strong>
            <Badge variant="slate">
              {item.origin === "synthetic" ? copy.synthetic : item.badge === "DS2-LIVE" ? copy.previous : item.badge}
            </Badge>
          </div>
          {w && <p>{copy.window} · {w}</p>}
          {item.fetched_at_utc && <p>{copy.fetched} · {localDate(item.fetched_at_utc, locale)}</p>}
        </li>;
      })}</ul>
      <Button className="xr-verify-btn" disabled={pending} onClick={() => { void verify(); }}>
        <Activity size={19} aria-hidden="true" />{pending ? copy.checking : tryAgain ? (unavailable ? copy.retry : copy.button) : copy.button}
      </Button>
      <div aria-live="polite">
        {unavailable && <div className="xr-result fail"><p>{copy.unavailable}</p></div>}
        {result && result.call_status === "ok" && <div className="xr-result">
          <div className="xr-ok"><h4><span lang="en">{result.message_en}</span></h4><Badge>DS2-LIVE</Badge></div>
          <p>{result.coverage === "comparable" ? copy.comparable : copy.noOverlap}</p>
          {window && <p>{copy.window} · {window}</p>}
          <p>{copy.checked} · <time dateTime={result.checked_at_utc}>{localDate(result.checked_at_utc, locale)}</time></p>
        </div>}
      </div>
    </Card>
    <details className="xr-details">
      <summary>{copy.details}</summary>
      <div className="xr-details-body">
      <dl className="proof-fields">
        <div><dt>{copy.regression}</dt><dd lang="en">{status.proof_stats.regression}</dd></div>
        <div><dt>{copy.falseEvents}</dt><dd lang="en">{status.proof_stats.clean_false_events}</dd></div>
      </dl>
      <h4 className="xr-label">{copy.capabilities}</h4>
      <ul className="capability-list">{status.capability_report.items.map(item => {
        const Icon = item.available ? Check : Minus;
        return <li key={item.capability}>
          <Icon size={16} aria-hidden="true" />
          <span>{capabilityLabels[item.capability]?.[locale] ?? item.capability} · {item.available ? copy.available : copy.missing}
            {item.reason_en && <> · <span lang="en">{item.reason_en}</span></>}
          </span>
        </li>;
      })}</ul>
      <div className="proof-links">
        <a href={catalog} target="_blank" rel="noreferrer"><ArrowUpRight size={17} aria-hidden="true" />{copy.catalog}</a>
        {methodLinks.filter(method => status.citations.some(citation => method.match.test(citation.short + " " + citation.used_for_en))).map(method =>
          <a href={method.url} key={method.url} target="_blank" rel="noreferrer">
            <ArrowUpRight size={17} aria-hidden="true" /><span lang="en">METHOD-REF · {method.title}</span>
          </a>)}
      </div>
      </div>
    </details>
  </>;
}
