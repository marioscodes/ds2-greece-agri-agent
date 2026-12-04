import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUpRight, PanelRightClose, PanelRightOpen } from "lucide-react";
import { pageUrl } from "../api";
import { advancedDetailsCopy, defaultEvidenceLens, productName, type Lens } from "../presentation";
import type { StatusResponse } from "../types/contracts";
import { AskButton } from "./ask";
import { Brand, DemoClock, FieldView, LocaleSwitch, type FieldProps } from "./field";
import { Button } from "./ui";
import { XRayPanel } from "./xray";
import "../styles/stage.css";

type StageProps = Omit<FieldProps, "lens" | "embedded"> & { status: StatusResponse };

export function Stage({ status, ...field }: StageProps) {
  const direct = window.location.hash === "#xray";
  const [open, setOpen] = useState(direct || window.matchMedia("(min-width: 960px)").matches);
  const [lens, setLens] = useState<Lens>();
  const [focusPanel, setFocusPanel] = useState(direct);
  const xray = useRef<HTMLElement>(null);

  useEffect(() => {
    if (open && focusPanel) {
      xray.current?.focus({ preventScroll: true });
      xray.current?.scrollIntoView({ block: "start" });
      setFocusPanel(false);
    }
  }, [open, focusPanel]);

  function toggle() {
    if (!open && window.matchMedia("(max-width: 959px)").matches) setFocusPanel(true);
    setOpen(!open);
  }

  const phoneRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const frame = phoneRef.current;
    const grid = frame?.parentElement;
    if (!frame || !grid) return;
    const fit = () => {
      if (!window.matchMedia("(min-width: 960px)").matches) { grid.style.removeProperty("--phone-scale"); return; }
      const available = grid.clientHeight - 14;
      const scale = Math.max(0.6, Math.min(1.15, available / 844));
      grid.style.setProperty("--phone-scale", scale.toFixed(3));
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(grid);
    window.addEventListener("resize", fit);
    return () => { observer.disconnect(); window.removeEventListener("resize", fit); };
  }, [open]);

  return (
    <div className="stage-shell">
      <header className="stage-topbar">
        <Brand />
        <DemoClock demoClock={field.demoClock} locale={field.locale} />
        <div className="stage-topbar-actions">
          <LocaleSwitch locale={field.locale} onLocale={field.onLocale} />
          <AskButton locale={field.locale} />
          <a className="route-button" href={pageUrl("mobile", field.parcel.parcel_id, field.locale)}>
            <ArrowUpRight size={18} aria-hidden="true" />{field.locale === "el" ? "Προβολή κινητού" : "Mobile view"}
          </a>
          <Button aria-expanded={open} aria-controls="xray" onClick={toggle}>
            {open ? <PanelRightClose size={18} aria-hidden="true" /> : <PanelRightOpen size={18} aria-hidden="true" />}
            {advancedDetailsCopy[field.locale]}
          </Button>
        </div>
      </header>
      <main className={"stage-grid" + (open ? " stage-grid-open" : "")}>
        <h1 className="sr-only">{productName}</h1>
        <div className="phone-frame" ref={phoneRef}>
          <FieldView {...field} lens={open ? lens ?? "cleaned" : "cleaned"} embedded
            onParcel={id => { setLens(undefined); field.onParcel(id); }} />
        </div>
        <XRayPanel open={open} parcel={field.parcel} status={status} lens={lens ?? defaultEvidenceLens(field.parcel)}
          onLens={setLens} locale={field.locale} panelRef={xray}
          onParcel={id => { setLens(undefined); field.onParcel(id); }} />
      </main>
    </div>
  );
}
