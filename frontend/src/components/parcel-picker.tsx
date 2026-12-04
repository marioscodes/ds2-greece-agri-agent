import { Check, ChevronRight, Droplets, TriangleAlert } from "lucide-react";
import type { Locale, ParcelSummary } from "../types/contracts";

const verdictIcons = { CHECK_SENSOR: TriangleAlert, WATER: Droplets, NO_WATER: Check };

type Props = {
  label: string;
  locale: Locale;
  parcels: ParcelSummary[];
  value: string;
  pending: boolean;
  onChange: (id: string) => void;
};

export function ParcelPicker({ label, locale, parcels, value, pending, onChange }: Props) {
  return (
    <ol className="farm-list" aria-label={label} aria-busy={pending}>
      {[...parcels].sort((a, b) => a.urgency_rank - b.urgency_rank).map(parcel => {
        const Icon = verdictIcons[parcel.verdict];
        const selected = parcel.parcel_id === value;
        return <li key={parcel.parcel_id}>
          <button type="button" className={"farm-row farm-" + parcel.verdict.toLowerCase()}
            aria-current={selected ? "true" : undefined} aria-disabled={pending}
            onClick={() => { if (!pending && !selected) onChange(parcel.parcel_id); }} title={parcel.fact_ids.join(", ")}>
            <Icon size={18} aria-hidden="true" />
            <strong>{locale === "el" ? parcel.crop_el : parcel.crop_en} · {parcel.parcel_id}</strong>
            <ChevronRight className="farm-chevron" size={16} aria-hidden="true" />
            <span className="farm-headline">{locale === "el" ? parcel.headline_el : parcel.headline_en}</span>
          </button>
        </li>;
      })}
    </ol>
  );
}
