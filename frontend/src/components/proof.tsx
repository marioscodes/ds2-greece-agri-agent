import { useEffect, useRef, useState } from "react";
import { Activity, ArrowUpRight } from "lucide-react";
import { api } from "../api";
import { localDate } from "../presentation";
import type { Locale, StatusResponse, VerifyLiveResponse } from "../types/contracts";
import { Badge, Button, Card } from "./ui";

const catalog = "https://github.com/ds2-eu/HackathonDS2/blob/main/localcatalog/README.md";
const methodLinks = [
  { title: "Pearson et al. · Hampel filtering", url: "https://doi.org/10.1186/s13634-016-0383-6", match: /Hampel|Pearson/i },
  { title: "Shock & Wang · Soil water tension", url: "https://doi.org/10.21273/HORTSCI.46.2.178", match: /Watermark|Shock/i },
];

const words = {
  en: { title: "Verify DS2 data", copy: "Compare the DS2 response with the saved observation window.", button: "Verify Live DS2",
        retry: "Try again", checking: "Checking…", checkingLong: "Checking the DS2 endpoint…",
        failed: "Live check unavailable. The saved snapshot is still available.", unavailable: "Live check unavailable",
        comparable: "Comparable response", noOverlap: "Connected without overlap", overlapping: "overlapping observations",
        agree: "QC flags agree", differ: "QC flags differ", provenance: "Snapshot provenance", datasets: "Datasets" },
  el: { title: "Επαλήθευση δεδομένων DS2", copy: "Σύγκριση της απάντησης DS2 με το αποθηκευμένο παράθυρο μετρήσεων.",
        button: "Ζωντανός έλεγχος DS2", retry: "Δοκιμάστε ξανά", checking: "Έλεγχος…", checkingLong: "Έλεγχος του DS2…",
        failed: "Ο ζωντανός έλεγχος δεν είναι διαθέσιμος. Το αποθηκευμένο στιγμιότυπο παραμένει διαθέσιμο.",
        unavailable: "Ο ζωντανός έλεγχος δεν είναι διαθέσιμος", comparable: "Συγκρίσιμη απάντηση",
        noOverlap: "Σύνδεση χωρίς επικάλυψη", overlapping: "κοινές μετρήσεις", agree: "οι έλεγχοι ποιότητας συμφωνούν",
        differ: "οι έλεγχοι ποιότητας διαφέρουν", provenance: "Προέλευση στιγμιότυπου", datasets: "Σύνολα δεδομένων" },
};

export function ProofPanel({ status, locale = "en" }: { status: StatusResponse; locale?: Locale }) {
  const t = words[locale];
  const [result, setResult] = useState<VerifyLiveResponse>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);
  const request = useRef<AbortController | null>(null);
  const { manifest, proof_stats: proof } = status;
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

  const coverage = [manifest.data_span_days + " days", manifest.cadence_s === 3600
    ? "hourly means" : manifest.cadence_s ? manifest.cadence_s / 60 + "-minute cadence" : null].filter(Boolean).join(" · ");
  const metadata = [
    ["Source", status.provenance[0]?.title ?? manifest.data_source],
    ["Bundle", manifest.bundle_version],
    ["Observation clock", localDate(manifest.demo_clock_utc, locale)],
    ["Fetched at", manifest.fetched_at_utc ? localDate(manifest.fetched_at_utc, locale) : "—"],
    ["Data coverage", coverage],
    ["Regression / clean false events", proof.regression === proof.clean_false_events
      ? proof.regression : proof.regression + " / " + proof.clean_false_events],
  ];
  return <>
    <Card className="xray-card">
      <div className="panel-heading">
        <h3 className="panel-title">{t.title}</h3>
        <Button disabled={pending} onClick={() => { void verify(); }}>
          <Activity size={19} aria-hidden="true" />
          {pending ? t.checking : error || result?.call_status === "unavailable" ? t.retry : t.button}
        </Button>
      </div>
      <p className="panel-copy">{t.copy}</p>
      <div aria-live="polite">
        {pending && <p className="stage-note">{t.checkingLong}</p>}
        {error && <p className="stage-note">{t.failed}</p>}
        {result && <div className="verification-result">
          <div className="panel-heading">
            <h4>{result.call_status === "unavailable" ? t.unavailable : result.coverage === "comparable" ? t.comparable : t.noOverlap}</h4>
            {result.call_status === "ok" && <Badge>DS2-LIVE</Badge>}
          </div>
          <p>{result.message_en}</p>
          {result.call_status === "ok" && <>
            <p>{result.ds2_component}{result.endpoint_path && <> · <code>{result.endpoint_path}</code></>}</p>
            <p>{result.overlap_count} {t.overlapping}{result.flags_agree !== null
              ? " · " + (result.flags_agree ? t.agree : t.differ) : ""}</p>
            {result.window_start_utc && result.window_end_utc && <p>
              {localDate(result.window_start_utc, locale, "UTC")} → {localDate(result.window_end_utc, locale, "UTC")}
            </p>}
          </>}
        </div>}
      </div>
    </Card>
    <Card className="xray-card">
      <div className="panel-heading"><h3>{t.provenance}</h3><Badge>DS2-PATTERN</Badge></div>
      <dl className="proof-fields">{metadata.map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      <h4 className="proof-subhead">{t.datasets}</h4>
      <ul className="proof-datasets">{status.provenance.map(item =>
        <li key={item.source_dataset_id}><span>{item.title}</span><Badge>{item.badge}</Badge></li>)}</ul>
      <div className="proof-links">
        <a href={catalog} target="_blank" rel="noreferrer"><ArrowUpRight size={17} aria-hidden="true" />Local Catalog guide</a>
        {methodLinks.filter(method => status.citations.some(citation => method.match.test(citation.short + " " + citation.used_for_en))).map(method =>
          <a href={method.url} key={method.url} target="_blank" rel="noreferrer"><ArrowUpRight size={17} aria-hidden="true" />
            <span>METHOD-REF · {method.title}</span>
          </a>)}
      </div>
    </Card>
  </>;
}
