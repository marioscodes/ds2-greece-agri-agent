import { lazy, Suspense, useState, type Ref } from "react";
import { ArrowRight, TriangleAlert } from "lucide-react";
import { advancedDetailsCopy, factValue, localDate, plainText, verdictCopy, type Lens } from "../presentation";
import type { GroundedFact, Locale, Parcel, StatusResponse } from "../types/contracts";
import "../styles/xray.css";
import { FarmOverview } from "./farm-overview";
import { FieldHealth } from "./field-health";
import { ProofPanel } from "./proof";
import { Badge, Button, Card } from "./ui";
import { Plain } from "../plain";

const EvidenceChart = lazy(() => import("./evidence-chart"));
const words = {
  en: {
    fixture: "Synthetic walkthrough data", snapshot: "Saved sensor readings · AgroNIT, Greece",
    evidence: "What the sensors show", verify: "Check the data", sections: "Evidence sections",
    flagged: "Why we doubt this sensor", shared: "Fields measured by the same sensor", noGapTest: "We can't tell whether this sensor stopped sending data or got stuck.",
    scorecards: "How much we trust each sensor", variable: "What it measures", score: "Trust", issue: "Main problem", flags: "Problems found", advice: "Used for advice?", excluded: "Not used",
    air_temp: "Air temperature", soil_temp: "Soil temperature", rh: "Air humidity", rain: "Rain", leaf_wet: "Leaf wetness",
    gap: (probe: string | undefined, duration: string) => `${probe ? "Sensor #" + probe + ": " : ""}No data received for ${duration}.`,
    soil_tension: "How dry the soil is", soil_moisture: "Soil moisture", readings: "Sensor readings", probe: "Sensor",
    drier: "higher = drier", lens: "Which readings to show", raw: "All readings", cleaned: "Trusted readings", rawSays: "Sensor alone says", cleanedSays: "After our checks",
    loading: "Loading chart", noChart: "This parcel has no sensor chart in the snapshot.",
    facts: "Where the numbers come from", details: "More details", whyTitle: "Why we say this",
    irrigation: "irrigation", latest: "latest reading",
    grade: "Grade", trust: "how much we trust this sensor",
    real: "real", assumed: "assumed", synthetic: "simulated", observed: "measured",
    derived: "calculated", assumption: "assumption", reference: "reference",
  },
  el: {
    fixture: "Συνθετικά δεδομένα επίδειξης", snapshot: "Αποθηκευμένες μετρήσεις · AgroNIT, Ελλάδα",
    evidence: "Τι δείχνουν οι αισθητήρες", verify: "Έλεγχος δεδομένων", sections: "Ενότητες",
    flagged: "Γιατί δεν εμπιστευόμαστε τον αισθητήρα", shared: "Αγροτεμάχια που μετρά ο ίδιος αισθητήρας", noGapTest: "Δεν μπορούμε να ξέρουμε αν ο αισθητήρας σταμάτησε να στέλνει ή κόλλησε.",
    scorecards: "Πόσο εμπιστευόμαστε κάθε αισθητήρα", variable: "Τι μετράει", score: "Εμπιστοσύνη", issue: "Κύριο πρόβλημα", flags: "Προβλήματα που βρέθηκαν", advice: "Χρήση στη σύσταση;", excluded: "Δεν χρησιμοποιείται",
    air_temp: "Θερμοκρασία αέρα", soil_temp: "Θερμοκρασία εδάφους", rh: "Σχετική υγρασία", rain: "Βροχή", leaf_wet: "Διαβροχή φύλλων",
    gap: (probe: string | undefined, duration: string) => `${probe ? "Αισθητήρας #" + probe + ": " : ""}Δεν λάβαμε δεδομένα για ${duration}.`,
    soil_tension: "Πόσο ξερό είναι το έδαφος", soil_moisture: "Υγρασία εδάφους", readings: "Μετρήσεις αισθητήρα",
    probe: "Αισθητήρας", drier: "μεγαλύτερη τιμή = πιο ξερό", lens: "Ποιες μετρήσεις να εμφανίζονται",
    raw: "Όλες οι μετρήσεις", cleaned: "Αξιόπιστες μετρήσεις", rawSays: "Ο αισθητήρας μόνος του λέει", cleanedSays: "Μετά τους ελέγχους μας", loading: "Φόρτωση γραφήματος",
    noChart: "Δεν υπάρχει γράφημα αισθητήρα για αυτό το αγροτεμάχιο στο στιγμιότυπο.",
    facts: "Από πού βγαίνουν οι αριθμοί", details: "Περισσότερα", whyTitle: "Γιατί το λέμε αυτό",
    irrigation: "πότισμα",
    latest: "τελευταία μέτρηση", grade: "Βαθμός", trust: "πόσο εμπιστευόμαστε τον αισθητήρα",
    real: "πραγματικό", assumed: "κατά παραδοχή", synthetic: "προσομοιωμένο", observed: "μετρημένο",
    derived: "υπολογισμένο", assumption: "παραδοχή", reference: "αναφορά",
  },
};

function factCaption(fact: GroundedFact, locale: Locale) {
  const copy = words[locale];
  if (fact.fact_id.endsWith(".irrigation_mm")) return factValue(fact, locale) + " · " + copy.irrigation;
  if (fact.fact_id.endsWith(".latest")) return factValue(fact, locale) + " · " + copy.latest;
  if (fact.fact_id.endsWith(".grade")) return copy.grade + " " + factValue(fact, locale) + " · " + copy.trust;
  return factValue(fact, locale) + " · " + (locale === "el" ? fact.label_el : fact.label_en);
}

function SourceFacts({ parcel, locale }: { parcel: Parcel; locale: Locale }) {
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
  const parcelPrefix = parcel.parcel_id + ".";
  const sensorPrefix = parcel.series ? parcelPrefix + parcel.series.sensor_id + "." : undefined;
  const evidenceKeys = [
    sensorPrefix && sensorPrefix + "pinned_since",
    facts.has(parcelPrefix + "soil_tension.pinned_share") ? parcelPrefix + "soil_tension.pinned_share" : sensorPrefix && sensorPrefix + "pinned_share",
    parcelPrefix + "irrigations_ignored", parcelPrefix + "irrigation_ignored_mm",
    ...["air_gap_hours", "stuck_hours", "outage_hours"].map(suffix => sensorPrefix && sensorPrefix + suffix),
  ];
  const evidence = evidenceKeys.flatMap(key => {
    const fact = key ? facts.get(key) : undefined;
    return fact && fact.value !== null ? [fact] : [];
  });
  const shared = sensorPrefix && facts.get(sensorPrefix + "shared_fields");
  const reasons = evidence.slice(0, 3);
  const rest = evidence.slice(3);
  const reasonList = (list: GroundedFact[]) => <ul className="reason-list">{list.map(fact => <li key={fact.fact_id} title={fact.fact_id}>
    <span><Plain text={locale === "el" ? fact.label_el : fact.label_en} locale={locale} /></span><strong>{factValue(fact, locale)}</strong></li>)}</ul>;
  return <>
    {reasons.length > 0 && <section className="xr-reasons" aria-label={copy.whyTitle}>
      <h3 className="xr-label">{parcel.card.verdict === "CHECK_SENSOR" ? copy.flagged : copy.whyTitle}</h3>
      {reasonList(reasons)}
    </section>}
    <details className="xr-details">
      <summary>{copy.details}</summary>
      <div className="xr-details-body">
        {visible.length > 0 && <div className="fact-controls">
          {visible.map(fact =>
            <Button key={fact.fact_id} variant="quiet" title={fact.fact_id} aria-pressed={selected?.fact_id === fact.fact_id}
              onClick={() => setSelected(selected?.fact_id === fact.fact_id ? undefined : fact)}>{factCaption(fact, locale)}</Button>)}
        </div>}
        {selected && <div className="fact-detail" id="fact-detail" aria-live="polite">
          <div><strong>{locale === "el" ? selected.label_el : selected.label_en}</strong><p><code>{selected.fact_id}</code></p>
            <p>{copy[selected.origin]} · {copy[selected.kind]}{selected.ts_utc ? " · " + localDate(selected.ts_utc, locale) : ""}</p></div>
          <strong className="fact-value">{factValue(selected, locale)}</strong>
        </div>}
        {rest.length > 0 && reasonList(rest)}
        {shared && shared.value !== null && <p className="shared-probe" title={shared.fact_id}>
          <strong>{factValue(shared, locale)}</strong> {copy.shared}
        </p>}
        <Scorecards parcel={parcel} locale={locale} />
      </div>
    </details>
  </>;
}

const flagNames: Record<string, Record<Locale, string>> = {
  STUCK: { en: "Stuck on one value", el: "Κολλημένος στην ίδια τιμή" },
  SPIKE: { en: "Sudden jumps", el: "Απότομα άλματα" },
  OUT_OF_RANGE: { en: "Impossible values", el: "Αδύνατες τιμές" },
  AIR_GAP: { en: "Didn't react to watering", el: "Δεν αντέδρασε στο πότισμα" },
  OUTAGE: { en: "Stopped sending data", el: "Σταμάτησε να στέλνει δεδομένα" },
};
const flagName = (code: string, locale: Locale) => flagNames[code]?.[locale] ?? code.toLowerCase().replace(/_/g, " ");

const variables = ["soil_tension", "soil_moisture", "air_temp", "soil_temp", "rh", "rain", "leaf_wet"] as const;

function Scorecards({ parcel, locale }: { parcel: Parcel; locale: Locale }) {
  const copy = words[locale];
  if (!parcel.scorecards.length) return null;
  return <div className="xr-scorecards">
    <h4 className="xr-label" id="scorecards-heading">{copy.scorecards}</h4>
    <div className="scorecard-scroll" role="region" tabIndex={0} aria-labelledby="scorecards-heading">
      <table className="scorecard-table" aria-labelledby="scorecards-heading">
        <thead><tr>{[copy.variable, copy.grade, copy.score, copy.issue, copy.flags, copy.advice].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{parcel.scorecards.map(item => {
          const variable = variables.find(key => item.variable === key);
          const evidence = parcel.facts.filter(fact => fact.fact_id.startsWith(parcel.parcel_id + "." + item.sensor_id + ".")
            && (fact.fact_id.includes("." + item.variable + ".") || (item.variable === parcel.series?.variable &&
              ["grade", "outage_hours", "stuck_hours", "air_gap_hours"].includes(fact.fact_id.split(".").at(-1) ?? ""))));
          const title = evidence.map(fact => fact.fact_id).join(", ");
          return <tr key={item.sensor_id + "/" + item.variable} title={title || undefined}>
            <th scope="row">{variable ? copy[variable] : item.variable}</th>
            <td><span className={"grade-tile grade-" + item.grade}>{item.grade}</span></td><td>{item.score}</td>
            <td>{item.top_issue ? flagName(item.top_issue, locale) : "—"}</td>
            <td>{Object.entries(item.flag_counts).map(([flag, count]) => <div key={flag} className="flag-count"><span>{flagName(flag, locale)}</span><b>{count}</b></div>)}</td>
            <td>{item.excluded_from_advice ? copy.excluded : "—"}</td>
          </tr>;
        })}</tbody>
      </table>
    </div>
  </div>;
}

function Evidence({ parcel, lens, status, locale, onLens, onParcel }: {
  parcel: Parcel; lens: Lens; status: StatusResponse; locale: Locale; onLens: (lens: Lens) => void; onParcel?: (id: string) => void;
}) {
  const copy = words[locale];
  const series = parcel.series;
  const kind = series?.variable === "soil_tension" || series?.variable === "soil_moisture" ? copy[series.variable] : copy.readings;
  const probe = series?.sensor_id.match(/^gateway_(\d+)\//)?.[1];
  const noGapTest = status.capability_report.items.some(item => item.capability === "stuck_vs_outage_test" && !item.available);
  const gap = parcel.facts.find(fact => fact.fact_id === parcel.parcel_id + "." + series?.sensor_id + ".outage_hours" && fact.value);
  const uncertainOutage = noGapTest && /outage/i.test(series?.callout_en ?? "");
  const translatedCallout = locale === "el" ? series?.callout_el : series?.callout_en;
  const callout = uncertainOutage ? gap ? copy.gap(probe, factValue(gap, locale)) : copy.noGapTest
    : translatedCallout ?? series?.callout_en;
  const differentVerdicts = parcel.verdict_pair.raw !== parcel.verdict_pair.cleaned;
  const rawVerdict = verdictCopy[parcel.verdict_pair.raw][locale];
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
        <div className="pair-raw"><span>{copy.rawSays}</span><strong>{differentVerdicts ? <s>{rawVerdict}</s> : rawVerdict}</strong></div>
        <ArrowRight size={17} aria-hidden="true" />
        <div className={"verdict-" + parcel.verdict_pair.cleaned.toLowerCase()}><span>{copy.cleanedSays}</span><strong>{verdictCopy[parcel.verdict_pair.cleaned][locale]}</strong></div>
      </div>
      {series ? <Suspense fallback={<div className="xray-chart" aria-label={copy.loading} />}>
        <EvidenceChart series={series} lens={lens} cadence={status.manifest.cadence_s} locale={locale} onLens={onLens} />
      </Suspense> : <p className="stage-note">{copy.noChart}</p>}
      {callout && <p className="chart-callout" title={uncertainOutage ? gap?.fact_id : parcel.card.fact_ids.join(", ")}><TriangleAlert size={19} aria-hidden="true" />
        <span>{series?.callout_ts_utc && <>{localDate(series.callout_ts_utc, locale)} · </>}
          <span lang={!uncertainOutage && !translatedCallout ? "en" : locale}><Plain text={plainText(callout, locale === "el" && !translatedCallout ? "en" : locale)} locale={locale} /></span></span>
      </p>}
    </Card>
    <FieldHealth key={parcel.parcel_id} parcel={parcel} locale={locale} />
    <FarmOverview status={status} parcelId={parcel.parcel_id} locale={locale} onParcel={onParcel} />
    <SourceFacts key={"src-" + parcel.parcel_id} parcel={parcel} locale={locale} />
  </>;
}

type XRayProps = {
  open: boolean;
  parcel: Parcel;
  status: StatusResponse;
  lens: Lens;
  onLens: (lens: Lens) => void;
  locale: Locale;
  panelRef?: Ref<HTMLElement>;
  onParcel?: (id: string) => void;
};

export function XRayPanel({ open, parcel, status, lens, onLens, locale, panelRef, onParcel }: XRayProps) {
  const copy = words[locale];
  const fixture = status.manifest.data_source === "fixtures";
  const [section, setSection] = useState<"evidence" | "verify">("evidence");
  return (
    <section id="xray" className="xray-panel" aria-labelledby="xray-heading" hidden={!open}
      ref={panelRef} tabIndex={panelRef ? -1 : undefined}>
      {open && <>
        <header className="xray-heading">
          <div>
            <h2 id="xray-heading" className="sr-only">{advancedDetailsCopy[locale]}</h2>
            <p>{fixture ? copy.fixture : copy.snapshot}</p>
          </div>
        </header>
        <div className="segmented-control xray-sections" role="group" aria-label={copy.sections}>
          {(["evidence", "verify"] as const).map(item => <Button key={item} variant={section === item ? "primary" : "quiet"}
            aria-pressed={section === item} onClick={() => setSection(item)}>{copy[item]}</Button>)}
        </div>
        {section === "evidence" ? <Evidence parcel={parcel} lens={lens} status={status} locale={locale} onLens={onLens} onParcel={onParcel} />
          : <ProofPanel status={status} locale={locale} />}
      </>}
    </section>
  );
}
