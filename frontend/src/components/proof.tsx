import { useEffect, useRef, useState } from "react";
import { Activity, ArrowUpRight } from "lucide-react";
import { api } from "../api";
import { localDate } from "../presentation";
import type { StatusResponse, VerifyLiveResponse } from "../types/contracts";
import { Badge, Button, Card } from "./ui";

const catalog = "https://github.com/ds2-eu/HackathonDS2/blob/main/localcatalog/README.md";
const methodLinks = [
  { title: "Pearson et al. · Hampel filtering", url: "https://doi.org/10.1186/s13634-016-0383-6", match: /Hampel|Pearson/i },
  { title: "Shock & Wang · Soil water tension", url: "https://doi.org/10.21273/HORTSCI.46.2.178", match: /Watermark|Shock/i },
];

export function ProofPanel({ status }: { status: StatusResponse }) {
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
    ["Observation clock", localDate(manifest.demo_clock_utc)],
    ["Fetched at", manifest.fetched_at_utc ? localDate(manifest.fetched_at_utc) : "—"],
    ["Data coverage", coverage],
    ["Regression / clean false events", proof.regression === proof.clean_false_events
      ? proof.regression : proof.regression + " / " + proof.clean_false_events],
  ];
  return <>
    <Card className="xray-card">
      <div className="panel-heading">
        <h3 className="panel-title">Verify DS2 data</h3>
        <Button disabled={pending} onClick={() => { void verify(); }}>
          <Activity size={19} aria-hidden="true" />
          {pending ? "Checking…" : error || result?.call_status === "unavailable" ? "Try again" : "Verify Live DS2"}
        </Button>
      </div>
      <p className="panel-copy">Compare the DS2 response with the saved observation window.</p>
      <div aria-live="polite">
        {pending && <p className="stage-note">Checking the DS2 endpoint…</p>}
        {error && <p className="stage-note">Live check unavailable. The saved snapshot is still available.</p>}
        {result && <div className="verification-result">
          <div className="panel-heading">
            <h4>{result.call_status === "unavailable" ? "Live check unavailable" : result.coverage === "comparable" ? "Comparable response" : "Connected without overlap"}</h4>
            {result.call_status === "ok" && <Badge>DS2-LIVE</Badge>}
          </div>
          <p>{result.message_en}</p>
          {result.call_status === "ok" && <>
            <p>{result.ds2_component}{result.endpoint_path && <> · <code>{result.endpoint_path}</code></>}</p>
            <p>{result.overlap_count} overlapping observations{result.flags_agree !== null
              ? " · QC flags " + (result.flags_agree ? "agree" : "differ") : ""}</p>
            {result.window_start_utc && result.window_end_utc && <p>
              {localDate(result.window_start_utc, "en", "UTC")} → {localDate(result.window_end_utc, "en", "UTC")}
            </p>}
          </>}
        </div>}
      </div>
    </Card>
    <Card className="xray-card">
      <div className="panel-heading"><h3>Snapshot provenance</h3><Badge>DS2-PATTERN</Badge></div>
      <dl className="proof-fields">{metadata.map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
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
