import { useRef, useState, type ReactNode } from "react";
import {
  CalendarDays, Check, ChevronDown, Droplets, MapPin, Pause, Sprout, TriangleAlert, Volume2,
} from "lucide-react";
import { audioUrl } from "../api";
import { localDate, verdictCopy, type Lens } from "../presentation";
import type { AudioClip, Locale, Parcel, ParcelSummary } from "../types/contracts";
import { Button, Card, cn } from "./ui";

const words = {
  en: {
    title: "Field check", date: "Demo clock", label: "Parcel", region: "Thessaly · AgroNIT",
    tank: "Tension reserve", trust: "Sensor trust", saved: "Water savings", unavailable: "Unavailable",
    language: "Language", raw: "Raw readings suggest watering", rawNote: "Unfiltered sensor reading",
    airGap: "The probe stayed at its dry limit after irrigation.", listen: "Listen", pause: "Pause",
    transcript: "Transcript", noAudio: "Audio is unavailable. You can still read the transcript.",
    parcelError: "Unable to load that parcel. Try choosing it again.", fixture: "Synthetic fixture",
  },
  el: {
    title: "Έλεγχος αγρού", date: "Ημερομηνία δείγματος", label: "Αγροτεμάχιο", region: "Θεσσαλία · AgroNIT",
    tank: "Απόθεμα υγρασίας", trust: "Αξιοπιστία αισθητήρα", saved: "Εξοικονόμηση νερού", unavailable: "Μη διαθέσιμο",
    language: "Γλώσσα", raw: "Οι αρχικές μετρήσεις δείχνουν πότισμα", rawNote: "Αφιλτράριστη μέτρηση",
    airGap: "Η ένδειξη έμεινε στο όριο ξηρότητας μετά το πότισμα.", listen: "Άκουσε", pause: "Παύση",
    transcript: "Κείμενο", noAudio: "Ο ήχος δεν είναι διαθέσιμος. Το κείμενο είναι διαθέσιμο παρακάτω.",
    parcelError: "Δεν φορτώθηκε το αγροτεμάχιο. Επιλέξτε το ξανά.", fixture: "Συνθετικό δείγμα",
  },
};

export function Brand() {
  return <div className="field-brand"><span className="brand-icon"><Sprout size={24} aria-hidden="true" /></span>Greench</div>;
}

const wave = [9, 15, 22, 12, 26, 17, 28, 21, 14, 24, 12, 16, 8];

function stamp(seconds: number) {
  return Math.floor(seconds / 60) + ":" + String(Math.floor(seconds % 60)).padStart(2, "0");
}

function AudioBrief({ clip, transcript, locale }: { clip?: AudioClip; transcript: string; locale: Locale }) {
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
    <Card className="audio-card" aria-label={copy.transcript}>
      {clip && <>
        <audio ref={audio} src={audioUrl(clip.audio_path)} preload="none"
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
          onTimeUpdate={event => setElapsed(event.currentTarget.currentTime)}
          onEnded={() => { setPlaying(false); setElapsed(0); }}
          onError={() => { setPlaying(false); setFailed(true); }} />
        <div className="audio-controls">
          <Button className="audio-button" onClick={toggleAudio}>
            {playing ? <Pause size={19} aria-hidden="true" /> : <Volume2 size={19} aria-hidden="true" />}
            {playing ? copy.pause : copy.listen}
          </Button>
          <div className="waveform" aria-hidden="true">{wave.map((height, index) =>
            <i key={index} className={elapsed / clip.duration_s >= (index + 1) / wave.length ? "wave-played" : ""}
              style={{ height }} />
          )}</div>
          <span className="audio-time">{playing ? stamp(elapsed) + " / " : ""}{stamp(Math.round(clip.duration_s))}</span>
        </div>
      </>}
      <div className="transcript">
        <span>{copy.transcript}</span>
        <p>{transcript}</p>
        {playing && locale === "el" && clip && <p className="audio-caption" lang="en">{clip.caption_en}</p>}
        {failed && <p className="audio-unavailable" role="status">{copy.noAudio}</p>}
      </div>
    </Card>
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
  beforeTranscript, afterTranscript,
}: FieldProps & { beforeTranscript?: ReactNode; afterTranscript?: ReactNode }) {
  const copy = words[locale];
  const verdict = parcel.verdict_pair[lens];
  const rawComparison = lens === "raw" && verdict !== parcel.verdict_pair.cleaned;
  const airGap = parcel.scorecards.some(score => score.variable === "soil_tension" && score.flag_counts.AIR_GAP > 0);
  const VerdictIcon = verdict === "CHECK_SENSOR" ? TriangleAlert : verdict === "WATER" ? Droplets : Check;
  const Title = embedded ? "h2" : "h1";
  const talk = locale === "el" ? parcel.card.spoken_brief_el : parcel.card.spoken_brief_en;
  const metrics = parcel.card.kpis;
  const savings = metrics.find(kpi => kpi.key === "water_savings");

  return (
    <div className="field-view" lang={locale}>
      <header className="field-header">
        <Brand />
        <div className="locale-switch" role="group" aria-label={copy.language}>
          <button type="button" lang="en" aria-pressed={locale === "en"} onClick={() => onLocale("en")}>EN</button>
          <button type="button" lang="el" aria-pressed={locale === "el"} onClick={() => onLocale("el")}>ΕΛ</button>
        </div>
      </header>
      <div className="field-content">
        <div className="field-context">
          <p className="field-region"><MapPin size={14} aria-hidden="true" /> {synthetic ? copy.fixture : copy.region}</p>
          <Title>{copy.title}</Title>
          <p className="field-clock"><CalendarDays size={16} aria-hidden="true" />
            <span>{copy.date} · <time dateTime={demoClock}>{localDate(demoClock, locale)}</time></span>
          </p>
        </div>
        <label className="parcel-picker">
          <span>{copy.label}</span>
          <select value={parcel.parcel_id} onChange={event => onParcel(event.target.value)} disabled={pending}>
            {parcels.map(item => (
              <option key={item.parcel_id} value={item.parcel_id}>{locale === "el" ? item.name_el : item.name_en.replace(" " + item.parcel_id, " · " + item.parcel_id)}</option>
            ))}
          </select>
          <ChevronDown size={20} aria-hidden="true" />
        </label>
        {parcelError && <p className="field-error" role="status">{copy.parcelError}</p>}
        <section className={cn("field-verdict", "verdict-" + verdict.toLowerCase())} aria-live="polite">
          <p className="verdict-label"><VerdictIcon size={19} aria-hidden="true" />{verdictCopy[verdict][locale]}</p>
          <h2>{rawComparison ? copy.raw : locale === "el" ? parcel.card.headline_el : parcel.card.headline_en}</h2>
          {rawComparison ? <p>{copy.rawNote}</p> : airGap && <p>{copy.airGap}</p>}
        </section>
        <dl className="field-kpis">
          {([["water_tank", copy.tank], ["sensor_trust", copy.trust]] as const).map(([key, label]) => {
            const metric = metrics.find(item => item.key === key);
            return <div className="kpi-card" key={key}>
              <dt>{label}</dt>
              <dd>{!metric || metric.status === "unavailable" ? copy.unavailable : locale === "el" ? metric.display_el : metric.display_en}</dd>
            </div>;
          })}
          <div className="savings-card">
            <div><dt>{copy.saved}</dt><dd className="kpi-detail">{locale === "el" ? savings?.detail_el : savings?.detail_en}</dd></div>
            <dd>{(locale === "el" ? savings?.display_el : savings?.display_en) ?? "—"}</dd>
          </div>
        </dl>
        {beforeTranscript}
        <AudioBrief key={parcel.parcel_id + locale} clip={parcel.card.audio.find(clip => clip.locale === locale)} transcript={talk} locale={locale} />
        {afterTranscript}
      </div>
    </div>
  );
}
