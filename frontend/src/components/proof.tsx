import { useEffect, useRef, useState } from "react";
import { Activity, ArrowUpRight, Check, Minus } from "lucide-react";
import { api } from "../api";
import { badgeHelp, localDate, plainTest } from "../presentation";
import type { Locale, StatusResponse, VerifyLiveResponse } from "../types/contracts";
import "../styles/xray.css";
import { Badge, Button, Card } from "./ui";
import { Plain } from "../plain";

const catalog = "https://github.com/ds2-eu/HackathonDS2/blob/main/localcatalog/README.md";
const methodLinks = [
  { title: "Pearson et al. · Hampel filtering", url: "https://doi.org/10.1186/s13634-016-0383-6", match: /Hampel|Pearson/i },
  { title: "Shock & Wang · Soil water tension", url: "https://doi.org/10.21273/HORTSCI.46.2.178", match: /Watermark|Shock/i },
];

const words = {
  en: {
    title: "Check the data", button: "Check against the live DS2 data", retry: "Try again", checking: "Checking the live DS2 data…",
    unavailable: "The live check isn't available right now. Your saved readings are still shown.", comparable: "Live data matches our saved readings",
    noOverlap: "Connected, but no overlapping readings to compare", checked: "Checked", window: "Period covered",
    provenance: "Where the saved data came from", fetched: "Downloaded", previous: "Earlier DS2 download", synthetic: "Simulated",
    regression: "Test on simulated faults", falseEvents: "False alarms on healthy data", capabilities: "What this data can tell us",
    available: "Yes", missing: "No", catalog: "Guide to the data catalogue", intro: "This asks the live DS2 data service for recent readings and compares them with the ones we saved.", sources: "Where the data comes from", details: "More details", ok: "Live check passed", cantYet: "Can't estimate yet",
  },
  el: {
    title: "Έλεγχος δεδομένων", button: "Έλεγχος με τα ζωντανά δεδομένα DS2", retry: "Δοκιμάστε ξανά", checking: "Έλεγχος με τα ζωντανά δεδομένα DS2…",
    unavailable: "Ο ζωντανός έλεγχος δεν είναι διαθέσιμος αυτή τη στιγμή. Οι αποθηκευμένες μετρήσεις εμφανίζονται κανονικά.",
    comparable: "Τα ζωντανά δεδομένα συμφωνούν με τις αποθηκευμένες μετρήσεις", noOverlap: "Η σύνδεση πέτυχε, αλλά δεν υπάρχουν κοινές μετρήσεις για σύγκριση",
    checked: "Έλεγχος", window: "Περίοδος", provenance: "Από πού προήλθαν τα αποθηκευμένα δεδομένα",
    fetched: "Λήψη", previous: "Προηγούμενη λήψη από το DS2", synthetic: "Προσομοίωση",
    regression: "Δοκιμή με προσομοιωμένες βλάβες", falseEvents: "Λανθασμένοι συναγερμοί σε υγιή δεδομένα", capabilities: "Τι μπορούν να μας πουν τα δεδομένα",
    available: "Ναι", missing: "Όχι", catalog: "Οδηγός καταλόγου δεδομένων", intro: "Ζητάει από την ζωντανή υπηρεσία δεδομένων DS2 πρόσφατες μετρήσεις και τις συγκρίνει με αυτές που έχουμε αποθηκεύσει.", sources: "Από πού προέρχονται τα δεδομένα", details: "Περισσότερα", ok: "Ο ζωντανός έλεγχος πέτυχε", cantYet: "Δεν μπορούμε να εκτιμήσουμε ακόμα",
  },
};

const capabilityLabels: Record<string, Record<Locale, string>> = {
  soil_tension: { en: "How dry the soil is", el: "Πόσο ξερό είναι το έδαφος" },
  stuck_vs_outage_test: { en: "Telling a stuck sensor from one that stopped sending", el: "Διάκριση κολλημένου αισθητήρα από αισθητήρα που σταμάτησε να στέλνει" },
  air_temp_rh: { en: "Air temperature and humidity", el: "Θερμοκρασία και υγρασία αέρα" },
  rain: { en: "Rain", el: "Βροχή" },
  irrigation_log: { en: "Irrigation log", el: "Ημερολόγιο ποτίσματος" },
  et0_comparison: { en: "Comparison with expected water loss from the field", el: "Σύγκριση με την αναμενόμενη απώλεια νερού" },
};

const reasons: Record<string, Record<Locale, string>> = {
  "Feed has no uplink IDs": { en: "this data doesn't say when a sensor tried to send", el: "τα δεδομένα δεν δείχνουν πότε προσπάθησε να στείλει ο αισθητήρας" },
  "Not assessed in MVP": { en: "can't estimate yet", el: "δεν μπορούμε να εκτιμήσουμε ακόμα" },
};
const reasonText = (reason: string, locale: Locale) => reasons[reason]?.[locale] ?? reason;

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
            <strong><Plain text={item.title} locale={locale} /></strong>
            <Badge variant="slate" title={badgeHelp[item.origin === "synthetic" ? "synthetic" : item.badge]?.[locale]}>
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
          <div className="xr-ok"><h4><span><Plain text={result.message_en} locale={locale} /></span></h4><Badge title={badgeHelp["DS2-LIVE"][locale]}>DS2-LIVE</Badge></div>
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
        <div><dt>{copy.regression}</dt><dd>{plainTest(status.proof_stats.regression, locale)}</dd></div>
        <div><dt>{copy.falseEvents}</dt><dd>{/not assessed/i.test(String(status.proof_stats.clean_false_events)) ? copy.cantYet : status.proof_stats.clean_false_events}</dd></div>
      </dl>
      <h4 className="xr-label">{copy.capabilities}</h4>
      <ul className="capability-list">{status.capability_report.items.map(item => {
        const Icon = item.available ? Check : Minus;
        return <li key={item.capability}>
          <Icon size={16} aria-hidden="true" />
          <span>{capabilityLabels[item.capability]?.[locale] ?? item.capability} · {item.available ? copy.available : copy.missing}
            {item.reason_en && <> · {reasonText(item.reason_en, locale)}</>}
          </span>
        </li>;
      })}</ul>
      <div className="proof-links">
        <a href={catalog} target="_blank" rel="noreferrer"><ArrowUpRight size={17} aria-hidden="true" />{copy.catalog}</a>
        {methodLinks.filter(method => status.citations.some(citation => method.match.test(citation.short + " " + citation.used_for_en))).map(method =>
          <a href={method.url} key={method.url} target="_blank" rel="noreferrer">
            <ArrowUpRight size={17} aria-hidden="true" /><span lang="en" title={badgeHelp["METHOD-REF"][locale]}>METHOD-REF · {method.title}</span>
          </a>)}
      </div>
      </div>
    </details>
  </>;
}
