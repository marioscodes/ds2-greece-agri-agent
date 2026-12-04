import type { GroundedFact, Locale, Parcel, Verdict } from "./types/contracts";

export type Lens = "raw" | "cleaned";

export const advancedDetailsCopy: Record<Locale, string> = {
  en: "Why this verdict",
  el: "Γιατί αυτή η σύσταση;",
};

export const productName = "AgriSense DS2";

export function defaultEvidenceLens(parcel: Parcel): Lens {
  const series = parcel.series;
  return series?.raw.some(point => point.value !== null) && series.cleaned.every(point => point.value === null)
    ? "raw" : "cleaned";
}

export const verdictCopy: Record<Verdict, Record<Locale, string>> = {
  CHECK_SENSOR: { en: "Check sensor", el: "Έλεγχος αισθητήρα" },
  WATER: { en: "Water", el: "Πότισμα" },
  NO_WATER: { en: "No water", el: "Χωρίς πότισμα" },
};

export function localDate(value: string, locale: Locale = "en") {
  return new Intl.DateTimeFormat(locale === "el" ? "el-GR" : "en-GB", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit",
    minute: "2-digit", hourCycle: "h23", timeZone: "Europe/Athens",
  }).format(new Date(value)) + (locale === "el" ? " ώρα Αθήνας" : " Athens time");
}

const units: Record<string, string> = { m3: "m³", pct: "%", EUR: "€", degC: "°C" };

export function factValue(fact: GroundedFact, locale: Locale = "en") {
  if (fact.value === null) return locale === "el" ? "Μη διαθέσιμο" : "Unavailable";
  const value = typeof fact.value === "number"
    ? new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: fact.unit === "kPa" ? 1 : 2 }).format(fact.value)
    : fact.value;
  return fact.unit ? value + " " + (units[fact.unit] ?? fact.unit) : value;
}
