import type { GroundedFact, Locale, Parcel, Verdict } from "./types/contracts";

export type Lens = "raw" | "cleaned";

export const advancedDetailsCopy: Record<Locale, string> = {
  en: "Why we say this",
  el: "Γιατί αυτή η σύσταση;",
};

export const productName = "AgriSense DS2";

export function defaultEvidenceLens(parcel: Parcel): Lens {
  const series = parcel.series;
  return series?.raw.some(point => point.value !== null) && series.cleaned.every(point => point.value === null)
    ? "raw" : "cleaned";
}

export const verdictCopy: Record<Verdict, Record<Locale, string>> = {
  CHECK_SENSOR: { en: "Check the sensor", el: "Ελέγξτε τον αισθητήρα" },
  WATER: { en: "Water", el: "Πότισμα" },
  NO_WATER: { en: "No need to water", el: "Δεν χρειάζεται πότισμα" },
};

export function localDate(value: string, locale: Locale = "en") {
  return new Intl.DateTimeFormat(locale === "el" ? "el-GR" : "en-GB", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit",
    minute: "2-digit", hourCycle: "h23", timeZone: "Europe/Athens",
  }).format(new Date(value)) + (locale === "el" ? " (Αθήνα)" : " Athens time");
}

const units: Record<string, string> = { m3: "m³", pct: "%", EUR: "€", degC: "°C" };

export function factValue(fact: GroundedFact, locale: Locale = "en") {
  if (fact.value === null) return locale === "el" ? "Καμία αξιόπιστη μέτρηση" : "No reliable reading";
  const value = typeof fact.value === "number"
    ? new Intl.NumberFormat(locale === "el" ? "el-GR" : "en-GB", { maximumFractionDigits: fact.unit === "kPa" ? 1 : 2 }).format(fact.value)
    : fact.value;
  return fact.unit ? value + " " + (units[fact.unit] ?? fact.unit) : value;
}

export const badgeHelp: Record<string, Record<Locale, string>> = {
  "DS2-LIVE": { en: "We just asked the live DS2 data service and it answered.", el: "Μόλις ρωτήσαμε την ζωντανή υπηρεσία δεδομένων DS2 και απάντησε." },
  "DS2-PATTERN": { en: "Built the way DS2 data services are meant to be used, but not a live call.", el: "Φτιαγμένο όπως προβλέπει το DS2, αλλά όχι ζωντανή κλήση." },
  "METHOD-REF": { en: "A published scientific method this check is based on.", el: "Δημοσιευμένη επιστημονική μέθοδος στην οποία βασίζεται ο έλεγχος." },
  assumed: { en: "A typical value we assumed, not measured on this field.", el: "Τυπική τιμή που υποθέσαμε, δεν μετρήθηκε σε αυτό το χωράφι." },
  synthetic: { en: "Simulated data, not from a real sensor.", el: "Προσομοιωμένα δεδομένα, όχι από πραγματικό αισθητήρα." },
};

/** Rewrites the fault-test sentence from the data into plain words (numbers unchanged). */
export function plainTest(text: string, locale: Locale) {
  const m = text.match(/^(\d+)\/(\d+) seeded faults caught, (\d+) false events/i);
  if (!m) return text;
  const [, caught, total, falseN] = m;
  const simulated = /synthetic/i.test(text);
  return locale === "el"
    ? `${caught} από ${total} βλάβες εντοπίστηκαν, ${falseN === "0" ? "χωρίς λανθασμένους συναγερμούς" : falseN + " λανθασμένοι συναγερμοί"}${simulated ? " (δοκιμή με προσομοίωση)" : ""}`
    : `${caught} of ${total} faults caught, ${falseN === "0" ? "no false alarms" : falseN + " false alarms"}${simulated ? " (simulated test)" : ""}`;
}

/** Display-time rewrite of data-supplied sentences into farmer words (never changes numbers). */
export function plainText(text: string, locale: Locale) {
  return locale === "el"
    ? text.replace(/Ελέγξτε τον αισθητήρα/g, "Ελέγξτε τον αισθητήρα")
    : text.replace(/\bprobe\b/gi, m => m[0] === "P" ? "Sensor" : "sensor").replace(/\s*→\s*excluded\b/i, " — not used for advice");
}
