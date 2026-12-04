import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, PanelRightClose, PanelRightOpen } from "lucide-react";
import { pageUrl } from "../api";
import { advancedDetailsCopy, type Lens } from "../presentation";
import type { StatusResponse } from "../types/contracts";
import { Brand, FieldView, type FieldProps } from "./field";
import { Button } from "./ui";
import { XRayPanel, type XRayTab } from "./xray";

type StageProps = Omit<FieldProps, "lens" | "embedded"> & { status: StatusResponse };

export function Stage({ status, ...field }: StageProps) {
  const direct = window.location.hash === "#xray";
  const [open, setOpen] = useState(direct || window.matchMedia("(min-width: 960px)").matches);
  const [lens, setLens] = useState<Lens>("cleaned");
  const [tab, setTab] = useState<XRayTab>("evidence");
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

  return (
    <div className="stage-shell">
      <header className="stage-topbar">
        <div className="stage-brand"><Brand /><span>AgriSense DS2</span></div>
        <div className="stage-topbar-actions">
          <a className="route-button" href={pageUrl("mobile", field.parcel.parcel_id, field.locale)}>
            <ArrowUpRight size={18} aria-hidden="true" />Open mobile view
          </a>
          <Button aria-expanded={open} aria-controls="xray" onClick={toggle}>
            {open ? <PanelRightClose size={18} aria-hidden="true" /> : <PanelRightOpen size={18} aria-hidden="true" />}
            {advancedDetailsCopy.en}
          </Button>
        </div>
      </header>
      <main className={"stage-grid" + (open ? " stage-grid-open" : "")}>
        {!open && <h1 className="sr-only">AgriSense DS2</h1>}
        <div className="phone-frame">
          <FieldView {...field} lens={open && tab === "evidence" ? lens : "cleaned"} embedded
            onParcel={id => { setLens("cleaned"); field.onParcel(id); }} />
        </div>
        <XRayPanel open={open} parcel={field.parcel} status={status} lens={lens} onLens={setLens}
          stage={{ tab, onTab: setTab, panelRef: xray, parcels: field.parcels }} />
      </main>
    </div>
  );
}
