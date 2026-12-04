import {
  CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, XAxis, YAxis,
} from "recharts";
import type { Lens } from "../presentation";
import type { ChartSeries, Locale } from "../types/contracts";
import { Button } from "./ui";

const days = {
  en: new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Europe/Athens" }),
  el: new Intl.DateTimeFormat("el-GR", { day: "numeric", month: "short", timeZone: "Europe/Athens" }),
};

const words = {
  en: {
    label: "Sensor readings shown in Athens time", cleaned: "No accepted readings", raw: "No raw readings",
    noObservations: "No observations are available for this window.", flagged: "× Flagged readings",
    time: "Time shown in Europe/Athens", excluded: "Quality checks excluded all readings in this window.",
    showRaw: "Show raw readings", ceiling: "Dry ceiling (200 kPa)",
  },
  el: {
    label: "Μετρήσεις αισθητήρα σε ώρα Αθήνας", cleaned: "Καμία αποδεκτή μέτρηση", raw: "Καμία αρχική μέτρηση",
    noObservations: "Δεν υπάρχουν μετρήσεις για αυτή την περίοδο.", flagged: "× Επισημασμένες μετρήσεις",
    time: "Ώρα Αθήνας", excluded: "Ο ποιοτικός έλεγχος απέκλεισε όλες τις μετρήσεις αυτής της περιόδου.",
    showRaw: "Δες τις αρχικές μετρήσεις", ceiling: "Όριο ξηρότητας (200 kPa)",
  },
};

function FlagMark({ cx, cy, payload }: { cx?: number; cy?: number; payload?: { flagged: boolean } }) {
  if (cx === undefined || cy === undefined || !payload?.flagged) return <g />;
  return <path d={"M" + (cx - 3) + "," + (cy - 3) + "l6,6m0,-6l-6,6"} stroke="var(--color-red)" strokeWidth="1.5" />;
}

export default function EvidenceChart({ series, lens, cadence, locale, onLens }: {
  series: ChartSeries; lens: Lens; cadence: number | null; locale: Locale; onLens: (lens: Lens) => void;
}) {
  const copy = words[locale];
  const values = series[lens].filter(point => Number.isFinite(Date.parse(point.ts_utc)));
  const points = values.flatMap((point, index) => {
    const time = Date.parse(point.ts_utc);
    const previous = index > 0 ? Date.parse(values[index - 1].ts_utc) : time;
    const value = { time, value: point.value, flagged: point.flagged };
    return cadence && time - previous > cadence * 1500
      ? [{ time: previous + cadence * 1000, value: null, flagged: false }, value]
      : [value];
  });
  const retained = points.some(point => point.value !== null);
  const first = points[0]?.time ?? 0;
  const last = points.at(-1)?.time ?? 1;
  const isTension = series.unit === "kPa" && series.variable === "soil_tension";
  const max = Math.max(isTension ? 220 : series.unit === "pct" ? 100 : 1, ...points.map(point => point.value ?? 0));
  const min = Math.min(0, ...points.map(point => point.value ?? 0));
  const ticks = Array.from({ length: 5 }, (_, index) => min + (max - min) * index / 4);
  const canShowRaw = lens === "cleaned" && series.raw.some(point => point.value !== null);
  const tickLabel = (time: number) => days[locale].format(time);
  const tickValue = new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: 1 });

  return (
    <figure className="evidence-figure" aria-label={copy.label}>
      <div className="xray-chart">
        {points.length > 0 && <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 10, right: 12, bottom: 1, left: -12 }} accessibilityLayer={false}>
            <CartesianGrid stroke="var(--color-line)" vertical={false} />
            <XAxis type="number" dataKey="time" domain={[first, last === first ? last + 1 : last]}
              tickCount={5} minTickGap={20} tickFormatter={tickLabel}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            <YAxis domain={[min, max]} ticks={ticks} allowDataOverflow tickFormatter={value => tickValue.format(value)}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            {isTension && <ReferenceLine y={200} stroke="var(--color-muted)" strokeDasharray="4 4"
              label={{ value: copy.ceiling, position: "insideTopRight", fill: "var(--color-muted)", fontSize: 12 }} />}
            <Line type="linear" dataKey="value" stroke={lens === "raw" ? "var(--color-raw)" : "var(--color-blue)"}
              strokeWidth={2} dot={lens === "raw" ? <FlagMark /> : false}
              connectNulls={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>}
        {!retained && <div className="chart-empty"><div>
          <strong>{copy[lens]}</strong>
          <span>{canShowRaw ? copy.excluded : copy.noObservations}</span>
          {canShowRaw && <Button variant="outline" onClick={() => onLens("raw")}>{copy.showRaw}</Button>}
        </div></div>}
      </div>
      <figcaption>{lens === "raw" && values.some(point => point.flagged) ? copy.flagged + " · " : ""}{copy.time}</figcaption>
    </figure>
  );
}
