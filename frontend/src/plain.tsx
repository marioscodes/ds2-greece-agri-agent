import { useEffect, useState } from "react";
import type { Locale } from "./types/contracts";

// On-the-fly farmer wording from Gemini (POST ./api/plain). The deterministic text shows first and stays on failure.
const cache = new Map<string, string>();
const waiting = new Map<string, Array<(value: string) => void>>();
let timer: ReturnType<typeof setTimeout> | undefined;

function flush() {
  timer = undefined;
  const keys = [...waiting.keys()];
  waiting.forEach(() => undefined);
  const byLocale = new Map<string, string[]>();
  for (const key of keys) {
    const [locale, text] = [key.slice(0, 2), key.slice(3)];
    byLocale.set(locale, [...(byLocale.get(locale) ?? []), text]);
  }
  byLocale.forEach((texts, locale) => {
    for (let i = 0; i < texts.length; i += 60) {
      const batch = texts.slice(i, i + 60);
      const settle = (values: string[]) => batch.forEach((text, index) => {
        const key = locale + ":" + text;
        const value = values[index] ?? text;
        cache.set(key, value);
        (waiting.get(key) ?? []).forEach(resolve => resolve(value));
        waiting.delete(key);
      });
      fetch("./api/plain", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ texts: batch, locale }), signal: AbortSignal.timeout(8000),
      }).then(response => response.ok ? response.json() : Promise.reject(response.status))
        .then((data: { texts?: unknown }) => settle(Array.isArray(data.texts) ? data.texts.map(String) : batch))
        .catch(() => settle(batch));
    }
  });
}

function request(text: string, locale: Locale): Promise<string> {
  const key = locale + ":" + text;
  const hit = cache.get(key);
  if (hit !== undefined) return Promise.resolve(hit);
  return new Promise(resolve => {
    waiting.set(key, [...(waiting.get(key) ?? []), resolve]);
    timer ??= setTimeout(flush, 40);
  });
}

export function usePlain(text: string | undefined, locale: Locale): string | undefined {
  const [value, setValue] = useState(() => (text ? cache.get(locale + ":" + text) ?? text : text));
  useEffect(() => {
    if (!text || text.length > 400) { setValue(text); return; }
    let live = true;
    setValue(cache.get(locale + ":" + text) ?? text);
    void request(text, locale).then(result => { if (live) setValue(result); });
    return () => { live = false; };
  }, [text, locale]);
  return value;
}

export function Plain({ text, locale }: { text: string; locale: Locale }) {
  const value = usePlain(text, locale) ?? text;
  return <span title={value !== text ? text : undefined}>{value}</span>;
}
