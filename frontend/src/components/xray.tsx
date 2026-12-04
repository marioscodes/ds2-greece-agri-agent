import { lazy, Suspense, useState, type Ref } from "react";
import { FileText, TriangleAlert } from "lucide-react";
import { factValue, localDate, verdictCopy, type Lens } from "../presentation";
import type { GroundedFact, Locale, Parcel, ParcelSummary, StatusResponse } from "../types/contracts";
import { AskPanel } from "./ask";
import { Badge, Button, Card } from "./ui";

const EvidenceChart = lazy(() => import("./evidence-chart"));
const tabs = ["evidence", "ask"] as const;
export type XRayTab = (typeof tabs)[number];

const words = {
  en: {
    evidence: "Sensor evidence", ask: "Ask the agronomist", sections: "X-Ray sections",
    fixture: "Synthetic walkthrough data", snapshot: "Historical pilot data · Thessaly, Greece",
    soil_tension: "Soil tension", soil_moisture: "Soil moisture", readings: "Sensor readings", probe: "Probe",
    drier: "higher means drier", lens: "Evidence view", raw: "Raw", cleaned: "Cleaned",
    loading: "Loading chart", noChart: "This parcel has no sensor chart in the snapshot.",
    facts: "Source facts", factHint: "Select a fact to see its source and timestamp.",
    viewFact: "View fact", closeFact: "Close fact", irrigation: "irrigation", latest: "latest reading",
    grade: "Grade", trust: "sensor trust", unavailable: "Received-uplink test unavailable.",
    real: "real", assumed: "assumed", synthetic: "synthetic", observed: "observed",
    derived: "derived", assumption: "assumption", reference: "reference",
  },
  el: {
    evidence: "Στοιχεία αισθητήρα", ask: "Ρώτησε τον γεωπόνο", sections: "Ενότητες X-Ray",
    fixture: "Συνθετικά δεδομένα επίδειξης", snapshot: "Ιστορικά δεδομένα πιλοτικού έργου · Θεσσαλία",
    soil_tension: "Τάση νερού στο έδαφος", soil_moisture: "Υγρασία εδάφους", readings: "Μετρήσεις αισθητήρα",
    probe: "Αισθητήρας", drier: "μεγαλύτερη τιμή σημαίνει πιο ξηρό έδαφος", lens: "Προβολή μετρήσεων",
    raw: "Αρχικές", cleaned: "Ελεγμένες", loading: "Φόρτωση γραφήματος",
    noChart: "Δεν υπάρχει γράφημα αισθητήρα για αυτό το αγροτεμάχιο στο στιγμιότυπο.",
    facts: "Πηγές στοιχείων", factHint: "Επίλεξε ένα στοιχείο για να δεις την πηγή και την ημερομηνία του.",
    viewFact: "Προβολή στοιχείου", closeFact: "Κλείσιμο στοιχείου", irrigation: "πότισμα",
    latest: "τελευταία μέτρηση", grade: "Βαθμός", trust: "αξιοπιστία αισθητήρα",
    unavailable: "Ο έλεγχος λήψης μεταδόσεων δεν είναι διαθέσιμος.",
    real: "πραγματικό", assumed: "κατά παραδοχή", synthetic: "συνθετικό", observed: "μετρημένο",
    derived: "υπολογισμένο", assumption: "παραδοχή", reference: "αναφορά",
  },
};

function factCaption(fact: GroundedFact, locale: Locale) {
  const copy = words[locale];
  if (fact.fact_id.endsWith(".irrigation_mm")) return factValue(fact, locale) + " · " + copy.irrigation;
  if (fact.fact_id.endsWith(".latest")) return factValue(fact, locale) + " · " + copy.latest;
  if (fact.fact_id.endsWith(".grade")) return copy.grade + " " + factValue(fact, locale) + " · " + copy.trust;
  return locale === "el" ? fact.label_el : fact.label_en;
}

function SourceFacts({ parcel, status, locale }: { parcel: Parcel; status: StatusResponse; locale: Locale }) {
  const copy = words[locale];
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
        <div><h3>{copy.facts}</h3><p className="panel-copy">{copy.factHint}</p></div>
        {visible.length > 0 && <Button variant="outline" aria-expanded={Boolean(selected)}
          aria-controls="fact-detail" onClick={() => setSelected(selected ? undefined : visible[0])}>
          <FileText size={17} aria-hidden="true" />{selected ? copy.closeFact : copy.viewFact}
        </Button>}
      </div>
      {visible.length > 0 && <div className="fact-controls">
        {visible.map(fact =>
          <Button key={fact.fact_id} variant="quiet" aria-pressed={selected?.fact_id === fact.fact_id}
            onClick={() => setSelected(selected?.fact_id === fact.fact_id ? undefined : fact)}>{factCaption(fact, locale)}</Button>)}
      </div>}
      {selected && <div className="fact-detail" id="fact-detail" aria-live="polite">
        <div><strong>{locale === "el" ? selected.label_el : selected.label_en}</strong><p><code>{selected.fact_id}</code></p>
          <p>{copy[selected.origin]} · {copy[selected.kind]}{selected.ts_utc ? " · " + localDate(selected.ts_utc, locale) : ""}</p></div>
        <strong className="fact-value">{factValue(selected, locale)}</strong>
      </div>}
      {unavailable && <p className="panel-copy">{locale === "en" ? unavailable.reason_en ?? copy.unavailable : copy.unavailable}</p>}
    </Card>
  );
}

function Evidence({ parcel, lens, status, locale, onLens }: {
  parcel: Parcel; lens: Lens; status: StatusResponse; locale: Locale; onLens: (lens: Lens) => void;
}) {
  const copy = words[locale];
  const series = parcel.series;
  const kind = series?.variable === "soil_tension" || series?.variable === "soil_moisture" ? copy[series.variable] : copy.readings;
  const probe = series?.sensor_id.match(/^gateway_(\d+)\//)?.[1];
  const irrigation = parcel.facts.find(fact => fact.fact_id.endsWith(".irrigation_mm") && fact.value !== null);
  const englishCallout = probe && irrigation
    ? "Probe #" + probe + " stayed at its dry limit after " + factValue(irrigation) + " of logged irrigation."
    : series?.callout_en;
  const callout = locale === "el" ? series?.callout_el ?? englishCallout : englishCallout;
  return <>
    <Card className="xray-card">
      <div className="panel-heading">
        <div><h3 className="panel-title">{kind}</h3>
          {series && <p className="panel-copy">{probe ? copy.probe + " #" + probe + " · " : ""}{series.unit}
            {series.variable === "soil_tension" ? " · " + copy.drier : ""}</p>}
        </div>
        <div className="segmented-control" role="group" aria-label={copy.lens}>
          <Button variant={lens === "raw" ? "primary" : "quiet"} aria-pressed={lens === "raw"} onClick={() => onLens("raw")}>{copy.raw}</Button>
          <Button variant={lens === "cleaned" ? "primary" : "quiet"} aria-pressed={lens === "cleaned"} onClick={() => onLens("cleaned")}>{copy.cleaned}</Button>
        </div>
      </div>
      <div className="verdict-pair">
        <div className="pair-raw"><span>{copy.raw}</span><strong>{verdictCopy[parcel.verdict_pair.raw][locale]}</strong></div>
        <div className={"verdict-" + parcel.verdict_pair.cleaned.toLowerCase()}><span>{copy.cleaned}</span><strong>{verdictCopy[parcel.verdict_pair.cleaned][locale]}</strong></div>
      </div>
      {series ? <Suspense fallback={<div className="xray-chart" aria-label={copy.loading} />}>
        <EvidenceChart series={series} lens={lens} cadence={status.manifest.cadence_s} locale={locale} />
      </Suspense> : <p className="stage-note">{copy.noChart}</p>}
      {callout && <p className="chart-callout"><TriangleAlert size={19} aria-hidden="true" />
        <span>{series?.callout_ts_utc && <>{localDate(series.callout_ts_utc, locale).split(",")[0]} · </>}
          <span lang={locale === "el" && !series?.callout_el ? "en" : locale}>{callout}</span></span>
      </p>}
    </Card>
    <SourceFacts key={parcel.parcel_id} parcel={parcel} status={status} locale={locale} />
  </>;
}

type XRayProps = {
  open: boolean;
  parcel: Parcel;
  status: StatusResponse;
  lens: Lens;
  onLens: (lens: Lens) => void;
  locale?: Locale;
  stage?: {
    parcels: ParcelSummary[];
    tab: XRayTab;
    onTab: (tab: XRayTab) => void;
    panelRef: Ref<HTMLElement>;
  };
};

export function XRayPanel({ open, parcel, status, lens, onLens, locale = "en", stage }: XRayProps) {
  const copy = words[locale];
  const fixture = status.manifest.data_source === "fixtures";
  const Heading = stage ? "h1" : "h2";
  return (
    <section id="xray" className="xray-panel" aria-labelledby="xray-heading" hidden={!open}
      ref={stage?.panelRef} tabIndex={stage ? -1 : undefined}>
      {open && <>
        <header className="xray-heading">
          <div><Heading id="xray-heading">X-Ray</Heading><p>{fixture ? copy.fixture : copy.snapshot}</p></div>
          {locale === "en" && <Badge className="snapshot-badge" variant="slate">{fixture ? "FIXTURE" : "SNAPSHOT"}</Badge>}
        </header>
        {stage && <nav className="xray-tabs" aria-label={copy.sections}>
          {tabs.map(id => <Button key={id} variant={stage.tab === id ? "primary" : "quiet"}
            aria-pressed={stage.tab === id} onClick={() => stage.onTab(id)}>{copy[id]}</Button>)}
        </nav>}
        {stage?.tab === "ask"
          ? <AskPanel key={parcel.parcel_id} parcel={parcel} parcels={stage.parcels} locale={locale} />
          : <Evidence parcel={parcel} lens={lens} status={status} locale={locale} onLens={onLens} />}
      </>}
    </section>
  );
}
