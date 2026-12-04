import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, XAxis, YAxis,
} from "recharts";
import type { Lens } from "../presentation";
import type { ChartSeries } from "../types/contracts";

const days = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Europe/Athens" });

function FlagMark({ cx, cy, payload }: { cx?: number; cy?: number; payload?: { flagged: boolean } }) {
  if (cx === undefined || cy === undefined || !payload?.flagged) return <g />;
  return <path d={"M" + (cx - 3) + "," + (cy - 3) + "l6,6m0,-6l-6,6"} stroke="var(--color-red)" strokeWidth="1.5" />;
}

export default function EvidenceChart({ series, lens, cadence }: { series: ChartSeries; lens: Lens; cadence: number | null }) {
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
  const max = Math.max(series.unit === "pct" ? 100 : 200, ...points.map(point => point.value ?? 0));
  const min = Math.min(0, ...points.map(point => point.value ?? 0));
  const ticks = Array.from({ length: 5 }, (_, index) => min + (max - min) * index / 4);
  const rawCount = series.raw.filter(point => point.value !== null).length;
  const tickLabel = (time: number) => days.format(time);

  return (
    <figure className="evidence-figure" aria-label="Sensor readings shown in Athens time">
      <div className="xray-chart">
        {points.length > 0 && <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 10, right: 12, bottom: 1, left: -12 }} accessibilityLayer={false}>
            <CartesianGrid stroke="var(--color-line)" vertical={false} />
            <XAxis type="number" dataKey="time" domain={[first, last === first ? last + 1 : last]}
              tickCount={5} minTickGap={20} tickFormatter={tickLabel}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            <YAxis domain={[min, max]} ticks={ticks} allowDataOverflow tickFormatter={value => String(Math.round(value * 10) / 10)}
              tick={{ fontSize: 12, fill: "var(--color-muted)" }} axisLine={false} tickLine={false} />
            <Line type="linear" dataKey="value" stroke={lens === "raw" ? "var(--color-raw)" : "var(--color-blue)"}
              strokeWidth={2} dot={lens === "raw" ? <FlagMark /> : false}
              connectNulls={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>}
        {!retained && <div className="chart-empty"><div>
          <strong>{lens === "cleaned" ? "No accepted readings" : "No raw readings"}</strong>
          <span>{lens === "cleaned" && rawCount
            ? "Quality checks excluded all " + rawCount + " readings in this window." : "No observations are available for this window."}</span>
        </div></div>}
      </div>
      <figcaption>{lens === "raw" && values.some(point => point.flagged) ? "× Flagged readings · " : ""}Time shown in Europe/Athens</figcaption>
    </figure>
  );
}
