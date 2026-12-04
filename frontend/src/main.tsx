import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ChevronDown, ChevronUp } from "lucide-react";
import { api } from "./api";
import { AskPanel } from "./components/ask";
import { FieldView, type FieldProps } from "./components/field";
import { Stage } from "./components/stage";
import { Button } from "./components/ui";
import { XRayPanel } from "./components/xray";
import type { Lens } from "./presentation";
import type { Locale, Parcel, ParcelSummary, StatusResponse } from "./types/contracts";
import "./styles.css";

const url = new URL(window.location.href);
const mobile = /\/mobile\/?$/.test(url.pathname);
const initialParcel = url.searchParams.get("parcel");
const initialLocale: Locale = url.searchParams.get("lang") === "el" ? "el" : "en";

const mobileXRayLabel = {
  en: { show: "X-Ray · View sensor details", hide: "Hide X-Ray" },
  el: { show: "X-Ray · Στοιχεία αισθητήρα", hide: "Απόκρυψη X-Ray" },
};

function MobileField({ status, ...field }: Omit<FieldProps, "lens" | "embedded"> & { status: StatusResponse }) {
  const [open, setOpen] = useState(false);
  const [lens, setLens] = useState<Lens>("cleaned");
  const copy = mobileXRayLabel[field.locale];
  const Chevron = open ? ChevronUp : ChevronDown;

  return (
    <main className="mobile-route">
      <FieldView {...field} lens="cleaned" onParcel={id => { setLens("cleaned"); field.onParcel(id); }}
        beforeTranscript={<>
          <Button className="mobile-evidence-toggle" variant="outline" aria-expanded={open} aria-controls="xray"
            onClick={() => setOpen(value => !value)}>
            {open ? copy.hide : copy.show}<Chevron size={19} aria-hidden="true" />
          </Button>
          <XRayPanel open={open} parcel={field.parcel} status={status} lens={lens} onLens={setLens} locale={field.locale} />
        </>}
        afterTranscript={<AskPanel key={field.parcel.parcel_id} parcel={field.parcel} parcels={field.parcels}
          locale={field.locale} standalone />} />
    </main>
  );
}

function App() {
  const [locale, setLocale] = useState(initialLocale);
  const [status, setStatus] = useState<StatusResponse>();
  const [parcels, setParcels] = useState<ParcelSummary[]>([]);
  const [parcel, setParcel] = useState<Parcel>();
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const [revision, retry] = useState(0);
  const selection = useRef<AbortController | null>(null);
  const cache = useRef(new Map<string, Parcel>());

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const [project, farm] = await Promise.all([
          api.status(controller.signal), api.parcels(controller.signal),
        ]);
        const id = farm.parcels.find(item => item.parcel_id === initialParcel)?.parcel_id
          ?? farm.parcels.find(item => item.parcel_id === project.manifest.hero_parcel_id)?.parcel_id
          ?? farm.parcels[0]?.parcel_id;
        if (!id) throw new Error("The snapshot has no parcels");
        const selected = await api.parcel(id, controller.signal);
        cache.current.set(id, selected);
        setParcels(farm.parcels);
        setStatus(project);
        setParcel(selected);
      } catch {
        if (!controller.signal.aborted) setError(true);
      }
    }
    void load();
    return () => {
      controller.abort();
      selection.current?.abort();
    };
  }, [revision]);

  useEffect(() => { document.documentElement.lang = mobile ? locale : "en"; }, [locale]);

  async function selectParcel(id: string) {
    selection.current?.abort();
    const cached = cache.current.get(id);
    setError(false);
    if (cached) {
      setParcel(cached);
      setPending(false);
      return;
    }
    const controller = new AbortController();
    selection.current = controller;
    setPending(true);
    try {
      const selected = await api.parcel(id, controller.signal);
      cache.current.set(id, selected);
      setParcel(selected);
    } catch {
      if (!controller.signal.aborted) setError(true);
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  if (!status || !parcel) return (
    <main className="loading-view" aria-live="polite">
      <h1>Greench</h1>
      <p>{error ? "The parcel snapshot is unavailable." : "Loading the field snapshot…"}</p>
      {error && <Button onClick={() => { setError(false); retry(value => value + 1); }}>Try again</Button>}
    </main>
  );

  const field = {
    parcel, parcels, locale, onParcel: selectParcel, onLocale: setLocale, pending,
    demoClock: status.manifest.demo_clock_utc, parcelError: error,
    synthetic: status.manifest.data_source === "fixtures",
  };
  if (mobile) return <MobileField {...field} status={status} />;
  return <Stage {...field} status={status} />;
}

createRoot(document.getElementById("root")!).render(<App />);
