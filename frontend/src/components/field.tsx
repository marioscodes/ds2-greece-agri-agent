import { useRef, useState, type CSSProperties, type ReactNode } from "react";
import {
  CalendarDays, Check, Droplets, MapPin, Pause, Sprout, TriangleAlert, Volume2,
} from "lucide-react";
import { audioUrl } from "../api";
import { factValue, localDate, productName, verdictCopy, type Lens } from "../presentation";
import type { AudioClip, Locale, Parcel, ParcelSummary } from "../types/contracts";
import { ParcelPicker } from "./parcel-picker";
import { Button, Card, cn } from "./ui";

const words = {
  en: {
    title: "Field check", date: "Demo clock", label: "Farm parcels", region: "AgroNIT · Greece",
    tank: "Tension reserve", trust: "Sensor trust", saved: "Water savings", notMeasured: "Not measured", notAssessed: "Not assessed",
    trusted: "Trusted", caution: "Use with care", flagged: "Not trusted",
    language: "Language", raw: "Raw sensor alone", ignored: "not used for advice",
    dose: "Planned dose", defaultDose: "config default", athens: "Athens time",
    nextCheck: (probe?: string) => `Check ${probe ? "probe #" + probe : "the sensor"} and its contact with the soil before deciding whether to water.`,
    listen: "Listen", pause: "Pause", transcript: "Read transcript", noClip: "Audio wasn’t recorded for this field.",
    noAudio: "Audio is unavailable. You can still read the transcript.",
    parcelError: "Unable to load that parcel. Try choosing it again.", fixture: "Synthetic fixture",
  },
  el: {
    title: "Έλεγχος αγρού", date: "Ημερομηνία δείγματος", label: "Αγροτεμάχια", region: "AgroNIT · Ελλάδα",
    tank: "Απόθεμα υγρασίας", trust: "Αξιοπιστία αισθητήρα", saved: "Εξοικονόμηση νερού", notMeasured: "Δεν μετρήθηκε", notAssessed: "Δεν εκτιμήθηκε",
    trusted: "Αξιόπιστος", caution: "Με επιφύλαξη", flagged: "Μη αξιόπιστος",
    language: "Γλώσσα", raw: "Μόνο η αρχική ένδειξη", ignored: "δεν χρησιμοποιείται για τη σύσταση",
    dose: "Δόση ποτίσματος", defaultDose: "προεπιλογή", athens: "Ώρα Αθήνας",
    nextCheck: (probe?: string) => `Ελέγξτε ${probe ? "τον αισθητήρα #" + probe : "τον αισθητήρα"} και την επαφή του με το έδαφος πριν αποφασίσετε αν θα ποτίσετε.`,
    listen: "Άκουσε", pause: "Παύση", transcript: "Διάβασε το κείμενο", noClip: "Δεν υπάρχει ηχογράφηση για αυτό το αγροτεμάχιο.",
    noAudio: "Ο ήχος δεν είναι διαθέσιμος. Μπορείς να διαβάσεις το κείμενο.",
    parcelError: "Δεν φορτώθηκε το αγροτεμάχιο. Επιλέξτε το ξανά.", fixture: "Συνθετικό δείγμα",
  },
};

export function Brand() {
  return <div className="field-brand"><span className="brand-icon"><Sprout size={24} aria-hidden="true" /></span>{productName}</div>;
}

export function LocaleSwitch({ locale, onLocale }: Pick<FieldProps, "locale" | "onLocale">) {
  return <div className="locale-switch" role="group" aria-label={words[locale].language}>
    <button type="button" lang="en" aria-pressed={locale === "en"} onClick={() => onLocale("en")}>EN</button>
    <button type="button" lang="el" aria-pressed={locale === "el"} onClick={() => onLocale("el")}>ΕΛ</button>
  </div>;
}

export function DemoClock({ demoClock, locale }: Pick<FieldProps, "demoClock" | "locale">) {
  return <p className="field-clock"><CalendarDays size={16} aria-hidden="true" />
    <span>{words[locale].date} · <time dateTime={demoClock}>{localDate(demoClock, locale)}</time></span>
  </p>;
}

function stamp(seconds: number) {
  return Math.floor(seconds / 60) + ":" + String(Math.floor(seconds % 60)).padStart(2, "0");
}

function AudioBrief({ clip, transcript, locale }: { clip: AudioClip; transcript: string; locale: Locale }) {
  const copy = words[locale];
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [failed, setFailed] = useState(false);

  async function toggleAudio() {
    const player = audio.current;
    if (!player) return;
    if (!player.paused) { player.pause(); return; }
    if (failed) player.load();
    setFailed(false);
    try { await player.play(); } catch { setFailed(true); }
  }

  return (
    <div className="verdict-audio">
        <audio ref={audio} src={audioUrl(clip.audio_path)} preload="none"
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
          onTimeUpdate={event => setElapsed(event.currentTarget.currentTime)}
          onEnded={() => { setPlaying(false); setElapsed(0); }}
          onError={() => { setPlaying(false); setFailed(true); }} />
        <Button className="audio-button" onClick={toggleAudio}
          style={{ "--played": `${clip.duration_s > 0 ? Math.min(elapsed / clip.duration_s, 1) * 100 : 0}%` } as CSSProperties}>
          {playing ? <Pause size={19} aria-hidden="true" /> : <Volume2 size={19} aria-hidden="true" />}
          {playing ? copy.pause : copy.listen}
          <span className="audio-time">{playing ? stamp(elapsed) + " / " : ""}{stamp(Math.round(clip.duration_s))}</span>
        </Button>
        {failed && <p className="audio-unavailable" role="status">{copy.noAudio}</p>}
        <details className="transcript"><summary>{copy.transcript}</summary><p>{transcript}</p></details>
    </div>
  );
}

export type FieldProps = {
  parcel: Parcel;
  parcels: ParcelSummary[];
  locale: Locale;
  lens: Lens;
  demoClock: string;
  embedded?: boolean;
  pending: boolean;
  parcelError: boolean;
  synthetic: boolean;
  onParcel: (id: string) => void;
  onLocale: (locale: Locale) => void;
};

export function FieldView({
  parcel, parcels, locale, lens, demoClock, embedded, pending, parcelError, synthetic, onParcel, onLocale,
  beforeTranscript,
}: FieldProps & { beforeTranscript?: ReactNode }) {
  const copy = words[locale];
  const verdict = parcel.verdict_pair[lens];
  const rawComparison = lens === "raw";
  const VerdictIcon = verdict === "CHECK_SENSOR" ? TriangleAlert : verdict === "WATER" ? Droplets : Check;
  const Title = embedded ? "h2" : "h1";
  const talk = locale === "el" ? parcel.card.spoken_brief_el : parcel.card.spoken_brief_en;
  const clip = parcel.card.audio.find(item => item.locale === locale);
  const dose = parcel.facts.find(fact => fact.fact_id === parcel.parcel_id + ".plan.mm" && fact.value !== null);
  const when = parcel.facts.find(fact => fact.fact_id === parcel.parcel_id + ".plan.when" && fact.value !== null);
  const probe = parcel.series?.sensor_id.match(/^gateway_(\d+)\//)?.[1];
  const metrics = parcel.card.kpis;

  return (
    <div className="field-view" lang={locale}>
      {!embedded &&
      <header className="field-header">
        <Brand />
        <LocaleSwitch locale={locale} onLocale={onLocale} />
      </header>}
      <div className="field-content">
        <div className="field-context">
          <p className="field-region"><MapPin size={14} aria-hidden="true" /> {synthetic ? copy.fixture : copy.region}</p>
          <Title className="sr-only">{copy.title}</Title>
          {!embedded && <DemoClock demoClock={demoClock} locale={locale} />}
        </div>
        <ParcelPicker label={copy.label} locale={locale} parcels={parcels}
          value={parcel.parcel_id} pending={pending} onChange={onParcel} />
        {parcelError && <p className="field-error" role="status">{copy.parcelError}</p>}
        <section className={cn("field-verdict", rawComparison ? "field-verdict-raw" : "verdict-" + verdict.toLowerCase())} aria-live="polite">
          <p className="verdict-label"><VerdictIcon size={19} aria-hidden="true" />{rawComparison ? copy.raw : verdictCopy[verdict][locale]}</p>
          <h2 title={rawComparison ? undefined : parcel.card.fact_ids.join(", ")}>
            {rawComparison ? verdictCopy[verdict][locale] : locale === "el" ? parcel.card.headline_el : parcel.card.headline_en}
          </h2>
          {rawComparison ? <p>{copy.ignored}</p> : <>
            {verdict === "CHECK_SENSOR" && <p className="verdict-next" title={parcel.card.fact_ids.join(", ")}>{copy.nextCheck(probe)}</p>}
            {verdict === "WATER" && (dose || when) && <div className="verdict-plan">
              {dose && <div title={dose.fact_id}><strong>{factValue(dose, locale)}</strong>
                <span>{copy.dose}{dose.origin === "assumed" && " · " + copy.defaultDose}</span></div>}
              {when && <div title={when.fact_id}><strong>{factValue(when, locale).replace(/ Europe\/Athens$/, "")}</strong><span>{copy.athens}</span></div>}
            </div>}
            {parcel.verdict_pair.raw !== verdict && <p className="verdict-comparison">
              {copy.raw} · <s>{verdictCopy[parcel.verdict_pair.raw][locale]}</s> · {copy.ignored}
            </p>}
            {clip && <AudioBrief key={parcel.parcel_id + locale} clip={clip} transcript={talk} locale={locale} />}
          </>}
        </section>
        <dl className="field-kpis">
          {([["water_tank", copy.tank], ["sensor_trust", copy.trust], ["water_savings", copy.saved]] as const).map(([key, label]) => {
            const metric = metrics.find(item => item.key === key);
            const state = metric?.status ?? "unavailable";
            const detail = locale === "el" ? metric?.detail_el : metric?.detail_en;
            return <div className={cn("kpi-card", "kpi-" + state, key === "water_savings" && "savings-card")}
              key={key} title={metric?.fact_ids.join(", ")}>
              <dt>{label}</dt>
              <dd>{!metric || state === "unavailable" ? key === "water_tank" ? copy.notMeasured : copy.notAssessed
                : key === "sensor_trust" ? <><span className="grade-tile">{metric.value}</span>
                  <span>{state === "flagged" ? copy.flagged : state === "caution" ? copy.caution : copy.trusted}</span></>
                : locale === "el" ? metric.display_el : metric.display_en}
                {key === "water_tank" && state !== "unavailable" && typeof metric?.value === "number" &&
                  <meter min={0} max={100} value={metric.value} aria-label={label} />}
              </dd>
              {detail && (state === "unavailable" || key === "water_savings") && <dd className="kpi-detail">{detail}</dd>}
            </div>;
          })}
        </dl>
        {beforeTranscript}
        {!clip && <Card className="audio-card"><p className="panel-copy">{copy.noClip}</p>
          <details className="transcript"><summary>{copy.transcript}</summary><p>{talk}</p></details>
        </Card>}
      </div>
    </div>
  );
}
