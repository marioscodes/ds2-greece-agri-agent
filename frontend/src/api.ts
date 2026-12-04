import type { AskRequest, AskResponse, Parcel, ParcelsResponse, StatusResponse, VerifyLiveResponse } from "./types/contracts";

const base = new URL(window.location.href);
base.pathname = base.pathname.replace(/\/mobile\/?$/, "/").replace(/\/?$/, "/");
base.search = "";
base.hash = "";

export function pageUrl(route: "" | "mobile", parcelId: string, locale: string, evidence = false) {
  const url = new URL(route, base);
  url.searchParams.set("parcel", parcelId);
  url.searchParams.set("lang", locale);
  if (evidence) url.hash = "xray";
  return url.href;
}

export function audioUrl(path: string) {
  const filename = path.split("/").at(-1) ?? "";
  return new URL("./api/audio/" + encodeURIComponent(filename), base).href;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(new URL("./api/" + path, base), init);
  if (!response.ok) throw new Error("Request failed (" + response.status + ")");
  return response.json() as Promise<T>;
}

export const api = {
  status: (signal: AbortSignal) => request<StatusResponse>("status", { signal }),
  parcels: (signal: AbortSignal) => request<ParcelsResponse>("parcels", { signal }),
  parcel: (id: string, signal?: AbortSignal) => request<Parcel>("parcels/" + encodeURIComponent(id), { signal }),
  ask: (question: AskRequest, signal: AbortSignal) => request<AskResponse>("ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(question),
    signal,
  }),
  verify: (signal: AbortSignal) => request<VerifyLiveResponse>("ds2/verify-live", { method: "POST", signal }),
};
