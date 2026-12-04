import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { ArrowUpRight, FileText, PanelRightClose, PanelRightOpen, TriangleAlert } from "lucide-react";
import { pageUrl } from "../api";
import { factValue, localDate, verdictCopy, type Lens } from "../presentation";
import type { GroundedFact, Parcel, StatusResponse } from "../types/contracts";
import { AskPanel } from "./ask";
import { Brand, FieldView, type FieldProps } from "./field";
import { ProofPanel } from "./proof";
import { Badge, Button, Card } from "./ui";

const EvidenceChart = lazy(() => import("./evidence-chart"));
const tabs = [
  ["evidence", "Sensor evidence"], ["ask", "Ask the agronomist"], ["proof", "DS2 verification"],
] as const;

function factCaption(fact: GroundedFact) {
  if (fact.fact_id.endsWith(".irrigation_mm")) return factValue(fact) + " · irrigation";
  if (fact.fact_id.endsWith(".latest")) return factValue(fact) + " · latest reading";
  if (fact.fact_id.endsWith(".grade")) return "Grade " + factValue(fact) + " · sensor trust";
  return fact.label_en;
}

function SourceFacts({ parcel, status }: { parcel: Parcel; status: StatusResponse }) {
  const [selected, setSelected] = useState<GroundedFact>();
  const facts = new Map(parcel.facts.map(fact => [fact.fact_id, fact]));
  const keys = new Set([
    ...parcel.facts.filter(fact => fact.fact_id.endsWith(".irrigation_mm")).map(fact => fact.fact_id),
    ...(parcel.series ? [parcel.parcel_id + "." + parcel.series.sensor_id + ".latest", parcel.parcel_id + "." + parcel.series.sensor_id + ".grade"] : []),
    ...parcel.card.fact_ids,
  ]);
  const primary = Array.from(keys).map(key => facts.get(key)).filter((fact): fact is GroundedFact => Boolean(fact));
  const visible = primary.slice(0, 3);
  const unavailable = status.capability_report.items.find(item => item.capability === "stuck_vs_outage_test" && !item.available);
  return (
    <Card className="xray-card">
      <div className="panel-heading">
        <div><h3>Source facts</h3><p className="panel-copy">Select a fact to see its source and timestamp.</p></div>
        {visible.length > 0 && <Button variant="outline" aria-expanded={Boolean(selected)}
          aria-controls="fact-detail" onClick={() => setSelected(selected ? undefined : visible[0])}>
          <FileText size={17} aria-hidden="true" />{selected ? "Close fact" : "View fact"}
        </Button>}
      </div>
      {visible.length > 0 && <div className="fact-controls">
        {visible.map(fact =>
          <Button key={fact.fact_id} variant="quiet" aria-pressed={selected?.fact_id === fact.fact_id}
            onClick={() => setSelected(selected?.fact_id === fact.fact_id ? undefined : fact)}>{factCaption(fact)}</Button>)}
      </div>}
      {selected && <div className="fact-detail" id="fact-detail" aria-live="polite">
        <div><strong>{selected.label_en}</strong><p><code>{selected.fact_id}</code></p>
          <p>{selected.origin} · {selected.kind}{selected.ts_utc ? " · " + localDate(selected.ts_utc) : ""}</p></div>
        <strong className="fact-value">{factValue(selected)}</strong>
      </div>}
      {unavailable && <p className="panel-copy">{unavailable.reason_en ?? "Received-uplink test unavailable."}</p>}
    </Card>
  );
}

function Evidence({ parcel, lens, status, onLens }: { parcel: Parcel; lens: Lens; status: StatusResponse; onLens: (lens: Lens) => void }) {
  const series = parcel.series;
  const kind = series?.variable === "soil_tension" ? "Soil tension" : series?.variable === "soil_moisture" ? "Soil moisture" : "Sensor readings";
  const probe = series?.sensor_id.match(/^gateway_(\d+)\//)?.[1];
  const irrigation = parcel.facts.find(fact => fact.fact_id.endsWith(".irrigation_mm") && fact.value !== null);
  const callout = probe && irrigation
    ? "Probe #" + probe + " stayed at its dry limit after " + factValue(irrigation) + " of logged irrigation."
    : series?.callout_en;
  return <>
    <Card className="xray-card">
      <div className="panel-heading">
        <div><h3 className="panel-title">{kind}</h3>
          {series && <p className="panel-copy">{probe ? "Probe #" + probe + " · " : ""}{series.unit}
            {series.variable === "soil_tension" ? " · higher means drier" : ""}</p>}
        </div>
        <div className="segmented-control" role="group" aria-label="Evidence view">
          <Button variant={lens === "raw" ? "primary" : "quiet"} aria-pressed={lens === "raw"} onClick={() => onLens("raw")}>Raw</Button>
          <Button variant={lens === "cleaned" ? "primary" : "quiet"} aria-pressed={lens === "cleaned"} onClick={() => onLens("cleaned")}>Cleaned</Button>
        </div>
      </div>
      <div className="verdict-pair">
        <div className="pair-raw"><span>Raw</span><strong>{verdictCopy[parcel.verdict_pair.raw].en}</strong></div>
        <div className={"verdict-" + parcel.verdict_pair.cleaned.toLowerCase()}><span>Cleaned</span><strong>{verdictCopy[parcel.verdict_pair.cleaned].en}</strong></div>
      </div>
      {series ? <Suspense fallback={<div className="xray-chart" aria-label="Loading chart" />}>
        <EvidenceChart series={series} lens={lens} cadence={status.manifest.cadence_s} />
      </Suspense> : <p className="stage-note">This parcel has no sensor chart in the snapshot.</p>}
      {callout && <p className="chart-callout"><TriangleAlert size={19} aria-hidden="true" />
        <span>{series?.callout_ts_utc && <>{localDate(series.callout_ts_utc).split(",")[0]} · </>}{callout}</span>
      </p>}
    </Card>
    <SourceFacts key={parcel.parcel_id} parcel={parcel} status={status} />
  </>;
}

type StageProps = Omit<FieldProps, "lens" | "embedded"> & { status: StatusResponse };

export function Stage({ status, ...field }: StageProps) {
  const direct = window.location.hash === "#xray";
  const [open, setOpen] = useState(direct || window.matchMedia("(min-width: 960px)").matches);
  const [lens, setLens] = useState<Lens>("cleaned");
  const [tab, setTab] = useState<(typeof tabs)[number][0]>("evidence");
  const [focusPanel, setFocusPanel] = useState(direct);
  const xray = useRef<HTMLElement>(null);

  useEffect(() => {
    if (open && focusPanel) {
      xray.current?.focus({ preventScroll: true });
      xray.current?.scrollIntoView({ block: "start" });
      setFocusPanel(false);
    }
  }, [open, focusPanel]);

  function toggle() {
    if (!open && window.matchMedia("(max-width: 959px)").matches) setFocusPanel(true);
    setOpen(!open);
  }

  return (
    <div className="stage-shell">
      <header className="stage-topbar">
        <div className="stage-brand"><Brand /><span>AgriSense DS2</span></div>
        <div className="stage-topbar-actions">
          <a className="route-button" href={pageUrl("mobile", field.parcel.parcel_id, field.locale)}>
            <ArrowUpRight size={18} aria-hidden="true" />Open mobile view
          </a>
          <Button aria-expanded={open} aria-controls="xray" onClick={toggle}>
            {open ? <PanelRightClose size={18} aria-hidden="true" /> : <PanelRightOpen size={18} aria-hidden="true" />}
            {open ? "Hide X-Ray" : "Open X-Ray"}
          </Button>
        </div>
      </header>
      <main className={"stage-grid" + (open ? " stage-grid-open" : "")}>
        {!open && <h1 className="sr-only">AgriSense DS2</h1>}
        <div className="phone-frame">
          <FieldView {...field} lens={open && tab === "evidence" ? lens : "cleaned"} embedded
            onParcel={id => { setLens("cleaned"); field.onParcel(id); }} />
        </div>
        <section id="xray" className="xray-panel" aria-labelledby="xray-heading" hidden={!open} ref={xray} tabIndex={-1}>
          {open && <>
            <header className="xray-heading">
              <div><h1 id="xray-heading">X-Ray</h1><p>{field.synthetic ? "Synthetic walkthrough data" : "Historical pilot data · Thessaly, Greece"}</p></div>
              <Badge className="snapshot-badge" variant="slate">{status.manifest.data_source === "fixtures" ? "FIXTURE" : "SNAPSHOT"}</Badge>
            </header>
            <nav className="xray-tabs" aria-label="X-Ray sections">
              {tabs.map(([id, label]) => <Button key={id} variant={tab === id ? "primary" : "quiet"}
                aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</Button>)}
            </nav>
            {tab === "evidence" && <Evidence parcel={field.parcel} lens={lens} status={status} onLens={setLens} />}
            {tab === "ask" && <AskPanel key={field.parcel.parcel_id} parcel={field.parcel} parcels={field.parcels} />}
            {tab === "proof" && <ProofPanel status={status} />}
          </>}
        </section>
      </main>
    </div>
  );
}
