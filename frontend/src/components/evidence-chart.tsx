import {
  CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, XAxis, YAxis,
} from "recharts";
import type { Lens } from "../presentation";
import type { ChartSeries, Locale } from "../types/contracts";
import { Button } from "./ui";
import "../styles/xray.css";

const days = {
  en: new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Europe/Athens" }),
  el: new Intl.DateTimeFormat("el-GR", { day: "numeric", month: "short", timeZone: "Europe/Athens" }),
};

const words = {
  en: {
    label: "Sensor readings shown in Athens time", cleaned: "No accepted readings", raw: "No raw readings",
    noObservations: "No observations are available for this window.", flagged: "Flagged by quality checks", rawLine: "Raw sensor readings", cleanedLine: "Accepted readings",
    time: "Time shown in Europe/Athens", excluded: "Quality checks excluded all readings in this window.",
    showRaw: "Show raw readings", ceiling: "Dry ceiling (200 kPa)",
  },
  el: {
    label: "Μετρήσεις αισθητήρα σε ώρα Αθήνας", cleaned: "Καμία αποδεκτή μέτρηση", raw: "Καμία αρχική μέτρηση",
    noObservations: "Δεν υπάρχουν μετρήσεις για αυτή την περίοδο.", flagged: "Επισημάνθηκαν από τον έλεγχο", rawLine: "Αρχικές μετρήσεις", cleanedLine: "Αποδεκτές μετρήσεις",
    time: "Ώρα Αθήνας", excluded: "Ο ποιοτικός έλεγχος απέκλεισε όλες τις μετρήσεις αυτής της περιόδου.",
    showRaw: "Δες τις αρχικές μετρήσεις", ceiling: "Όριο ξηρότητας (200 kPa)",
  },
};

function niceStep(span: number) {
  const raw = span / 4;
  const pow = Math.pow(10, Math.floor(Math.log10(raw || 1)));
  const unit = raw / pow;
  return (unit <= 1 ? 1 : unit <= 2 ? 2 : unit <= 5 ? 5 : 10) * pow;
}

function CeilingLabel({ viewBox, text }: { viewBox?: { x: number; y: number; width: number }; text: string }) {
  if (!viewBox) return null;
  return <text x={viewBox.x + viewBox.width - 4} y={viewBox.y - 11} textAnchor="end" fontSize="12" fill="#5C6B62" stroke="#fff" strokeWidth="4" paintOrder="stroke">{text}</text>;
}

export default function EvidenceChart({ series, lens, cadence, locale, onLens }: {
  series: ChartSeries; lens: Lens; cadence: number | null; locale: Locale; onLens: (lens: Lens) => void;
}) {
  const copy = words[locale];
  const values = series[lens].filter(point => Number.isFinite(Date.parse(point.ts_utc)));
  const points = values.flatMap((point, index) => {
    const time = Date.parse(point.ts_utc);
    const previous = index > 0 ? Date.parse(values[index - 1].ts_utc) : time;
    const value = { time, value: point.value, flagged: point.flagged, flaggedValue: point.flagged ? point.value : null };
    return cadence && time - previous > cadence * 1500
      ? [{ time: previous + cadence * 1000, value: null, flagged: false, flaggedValue: null }, value]
      : [value];
  });
  const retained = points.some(point => point.value !== null);
  const first = points[0]?.time ?? 0;
  const last = points.at(-1)?.time ?? 1;
  const isTension = series.unit === "kPa" && series.variable === "soil_tension";
  const dataMax = Math.max(isTension ? 200 : series.unit === "pct" ? 100 : 1, ...points.map(point => point.value ?? 0));
  const dataMin = Math.min(0, ...points.map(point => point.value ?? 0));
  const step = isTension ? 50 : niceStep(dataMax - dataMin);
  const top = Math.ceil(dataMax / step) * step;
  const bottom = Math.floor(dataMin / step) * step;
  const ticks = Array.from({ length: Math.round((top - bottom) / step) + 1 }, (_, index) => bottom + step * index);
  const domainMax = isTension ? Math.max(top, 220) : top;
  const flaggedIdx = points.flatMap((point, index) => point.flaggedValue !== null ? [index] : []);
  const markEvery = Math.max(1, Math.ceil(flaggedIdx.length / 12));
  const markers = new Set(flaggedIdx.filter((_, n) => n % markEvery === 0).map(index => points[index].time));
  const FlagMark = ({ cx, cy, payload }: { cx?: number; cy?: number; payload?: { time: number; flaggedValue: number | null } }) => {
    if (cx === undefined || cy === undefined || payload?.flaggedValue === null || !payload || !markers.has(payload.time)) return <g />;
    return <circle cx={cx} cy={cy} r={4} fill="#fff" stroke="#C53030" strokeWidth="2" />;
  };
  const canShowRaw = lens === "cleaned" && series.raw.some(point => point.value !== null);
  const tickLabel = (time: number) => days[locale].format(time);
  const tickValue = new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: 1 });

  return (
    <figure className="evidence-figure" aria-label={copy.label}>
      <div className="chart-legend" aria-hidden="true">
        <span><i style={{ background: lens === "raw" ? "#9AA5A0" : "#1F5C45" }} />{lens === "raw" ? copy.rawLine : copy.cleanedLine}</span>
        {lens === "raw" && values.some(point => point.flagged) && <span><i className="red" />{copy.flagged}</span>}
      </div>
      <div className="xray-chart">
        {points.length > 0 && <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 10, right: 12, bottom: 1, left: -12 }} accessibilityLayer={false}>
            <CartesianGrid stroke="var(--color-line)" vertical={false} />
            <XAxis type="number" dataKey="time" domain={[first, last === first ? last + 1 : last]}
              tickCount={5} minTickGap={20} tickFormatter={tickLabel}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            <YAxis domain={[bottom, domainMax]} ticks={ticks} allowDataOverflow tickFormatter={value => tickValue.format(value)}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            {isTension && <ReferenceLine y={200} stroke="var(--color-muted)" strokeDasharray="4 4"
              label={<CeilingLabel text={copy.ceiling} />} />}
            <Line type="linear" dataKey="value" stroke={lens === "raw" ? "#9AA5A0" : "#1F5C45"}
              strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
            {lens === "raw" && flaggedIdx.length > 0 && <Line type="linear" dataKey="flaggedValue" stroke="#C53030"
              strokeWidth={3} strokeOpacity={0.85} dot={<FlagMark />} activeDot={false} connectNulls={false} isAnimationActive={false} />}
          </LineChart>
        </ResponsiveContainer>}
        {!retained && <div className="chart-empty"><div>
          <strong>{copy[lens]}</strong>
          <span>{canShowRaw ? copy.excluded : copy.noObservations}</span>
          {canShowRaw && <Button variant="outline" onClick={() => onLens("raw")}>{copy.showRaw}</Button>}
        </div></div>}
      </div>
      <figcaption>{copy.time}</figcaption>
    </figure>
  );
}
