import { ChevronRight } from "lucide-react";
import { plainText } from "../presentation";
import type { Locale, ParcelSummary } from "../types/contracts";

const cap = (text: string) => text.charAt(0).toLocaleUpperCase() + text.slice(1);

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
        const selected = parcel.parcel_id === value;
        return <li key={parcel.parcel_id}>
          <button type="button" className={"farm-row farm-" + parcel.verdict.toLowerCase()}
            aria-current={selected ? "true" : undefined} aria-disabled={pending}
            onClick={() => { if (!pending && !selected) onChange(parcel.parcel_id); }} title={parcel.fact_ids.join(", ")}>
            <span className="farm-dot" aria-hidden="true" />
            <strong>{cap(locale === "el" ? parcel.crop_el : parcel.crop_en)} · {parcel.parcel_id}</strong>
            <ChevronRight className="farm-chevron" size={16} aria-hidden="true" />
            <span className="farm-headline">{plainText(locale === "el" ? parcel.headline_el : parcel.headline_en, locale)}</span>
          </button>
        </li>;
      })}
    </ol>
  );
}
