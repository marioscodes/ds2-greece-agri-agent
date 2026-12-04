import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { MessageCircle, Sparkles, X } from "lucide-react";
import { api } from "../api";
import { factValue } from "../presentation";
import type { AskResponse, Locale, Parcel, ParcelSummary } from "../types/contracts";
import { Button, Card } from "./ui";

const words = {
  en: {
    title: "AI agronomist", subtitle: "Answers in plain words from your field's checked sensor data", askAi: "Ask AI", aiAnswer: "AI answer · checked against sensor data", quickAnswer: "Quick answer from the farm data", close: "Close chat", description: "Ask in English or Greek about a field, sensor, or irrigation plan.",
    label: "Question for the agronomist", placeholder: "Type a question", ask: "Ask",
    checking: "Checking the parcel data…", short: "Shorten the question, then try again.",
    timeout: "The request timed out. Try again.", unavailable: "The agronomist service is unavailable. Try again.", retry: "Retry",
    answered: "Answer", clarification: "Clarification", refusal: "Question outside scope", error: "Check your question",
    llm: "LLM planner", fallback: "Deterministic fallback", trace: "Tool used", details: "How we know", tools: { get_farm_status: "Farm overview", get_parcel_diagnostics: "Parcel sensor check", simulate_irrigation_plan: "Irrigation plan simulation" }, facts: "Supporting facts",
    real: "real", assumed: "assumed", synthetic: "synthetic",
    verdict: { CHECK_SENSOR: "Why check this sensor?", WATER: "Why water tonight?", NO_WATER: "Why no water today?" },
    diagnosis: "What do the sensors say about this parcel?", dose: "Try 25.5 mm",
    simulation: "What would I save with 20 mm?", farm: "Which field needs me first?",
  },
  el: {
    title: "AI γεωπόνος", subtitle: "Απαντά απλά, με βάση τα ελεγμένα δεδομένα του χωραφιού σας", askAi: "Ρώτα το AI", aiAnswer: "Απάντηση AI · ελεγμένη με τα δεδομένα αισθητήρων", quickAnswer: "Γρήγορη απάντηση από τα δεδομένα", close: "Κλείσιμο συνομιλίας", description: "Ρώτησε στα ελληνικά ή στα αγγλικά για ένα αγροτεμάχιο, έναν αισθητήρα ή το πότισμα.",
    label: "Ερώτηση προς τον γεωπόνο", placeholder: "Η ερώτησή σου", ask: "Ρώτησε",
    checking: "Έλεγχος των στοιχείων του αγροτεμαχίου…", short: "Συντόμευσε την ερώτηση και δοκίμασε ξανά.",
    timeout: "Ο χρόνος αναμονής έληξε. Δοκίμασε ξανά.", unavailable: "Η υπηρεσία δεν είναι διαθέσιμη. Δοκίμασε ξανά.",
    retry: "Δοκίμασε ξανά", answered: "Απάντηση", clarification: "Διευκρίνιση", refusal: "Ερώτηση εκτός θέματος",
    error: "Έλεγξε την ερώτησή σου", llm: "Σχεδιασμός με LLM", fallback: "Απάντηση βάσει κανόνων",
    trace: "Εργαλείο που χρησιμοποιήθηκε", details: "Πώς το ξέρουμε", tools: { get_farm_status: "Επισκόπηση αγρού", get_parcel_diagnostics: "Έλεγχος αισθητήρων", simulate_irrigation_plan: "Προσομοίωση ποτίσματος" }, facts: "Στοιχεία τεκμηρίωσης",
    real: "πραγματικό", assumed: "κατά παραδοχή", synthetic: "συνθετικό",
    verdict: { CHECK_SENSOR: "Γιατί θέλει έλεγχο ο αισθητήρας;", WATER: "Γιατί χρειάζεται πότισμα απόψε;", NO_WATER: "Γιατί δεν χρειάζεται πότισμα σήμερα;" },
    diagnosis: "Τι λένε οι αισθητήρες για αυτό το αγροτεμάχιο;", dose: "Δοκίμασε 25,5 mm",
    simulation: "Πόσο νερό γλιτώνω με 20 mm;", farm: "Ποιο χωράφι με χρειάζεται πρώτο;",
  },
} as const;

type AskSubmission = {
  question: string;
  clarification?: { parcelId: string; candidateIds: string[]; locale: Locale };
};

function scopeParcelReferences(question: string, candidates: Parcel[], parcelId: string) {
  const names = new Set(candidates.flatMap(candidate => [
    candidate.parcel_id, candidate.name_en, candidate.name_el,
    candidate.crop_en, candidate.crop_el, ...candidate.aliases,
  ]));
  const alternatives = [...names]
    .map(name => name.trim().normalize("NFD").replace(/\p{M}/gu, ""))
    .filter(Boolean)
    .sort((left, right) => right.length - left.length)
    .map(name => name.split(/\s+/u).map(word => Array.from(word, character =>
      /\p{L}/u.test(character) ? character + "\\p{M}*" : character.replace(/[.*+?^\x24{}()|[\]\\]/g, "\\$&"),
    ).join("")).join("\\s+"));
  alternatives.push("[a-z]\\d+(?:\\.\\d+)*");
  const word = "[\\p{L}\\p{M}\\p{N}_]";
  const references = new RegExp("(?<!" + word + ")(?:" + alternatives.join("|") + ")(?!" + word + ")", "giu");
  let replaced = false;
  const scoped = question.normalize("NFD").replace(references, () => {
    replaced = true;
    return parcelId;
  }).normalize("NFC");
  return replaced ? scoped : scoped + " " + parcelId;
}

type AskProps = { parcel: Parcel; parcels: ParcelSummary[]; locale: Locale };

export const ASK_EVENT = "agrisense:ask";
export function openAsk() { window.dispatchEvent(new Event(ASK_EVENT)); }

export function AskButton({ locale }: { locale: Locale }) {
  return <Button className="ask-entry" variant="quiet" lang={locale} aria-label={locale === "el" ? "Ρώτα το AI γεωπόνο" : "Ask the AI agronomist"} aria-haspopup="dialog" aria-controls="agronomist-chat"
    onClick={openAsk}><Sparkles size={18} aria-hidden="true" /><span>{locale === "el" ? words.el.askAi : words.en.askAi}</span></Button>;
}

export function AgronomistChat(props: AskProps & { desktop: boolean }) {
  const { locale } = props;
  const copy = words[locale];
  const [open, setOpen] = useState(false);
  const launcher = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  const openChat = useCallback((entry: "tap" | "swipe") => {
    const panel = dialog.current;
    if (!panel || panel.open) return;
    panel.dataset.entry = entry;
    panel.showModal();
    setOpen(true);
  }, []);

  useEffect(() => {
    const listeners = new AbortController();
    let start: Touch | undefined;

    function trackStart(event: TouchEvent) {
      start = undefined;
      if (dialog.current?.open || event.touches.length !== 1) return;
      const touch = event.touches[0];
      const onLauncher = event.target instanceof Node && launcher.current?.contains(event.target);
      if (onLauncher || touch.clientX >= document.documentElement.clientWidth - 32) start = touch;
    }

    function trackEnd(event: TouchEvent) {
      const initial = start;
      start = undefined;
      if (!initial || event.touches.length !== 0 || dialog.current?.open) return;
      const touch = Array.from(event.changedTouches).find(item => item.identifier === initial.identifier);
      if (!touch) return;
      const distance = initial.clientX - touch.clientX;
      const vertical = Math.abs(initial.clientY - touch.clientY);
      if (distance < 56 || distance < vertical * 1.5) return;
      openChat("swipe");
    }

    const { signal } = listeners;
    window.addEventListener("touchstart", trackStart, { passive: true, signal });
    window.addEventListener("touchend", trackEnd, { passive: true, signal });
    window.addEventListener("touchcancel", () => { start = undefined; }, { passive: true, signal });
    const onAsk = () => openChat("tap");
    window.addEventListener(ASK_EVENT, onAsk, { signal });
    return () => listeners.abort();
  }, [openChat]);

  return <>
    <Button ref={launcher} className="ask-launcher" lang={locale} aria-label={copy.title} aria-haspopup="dialog"
      aria-controls="agronomist-chat" aria-expanded={open} onClick={() => openChat("tap")}>
      <MessageCircle size={21} aria-hidden="true" /><span>{copy.title}</span>
    </Button>
    <dialog ref={dialog} id="agronomist-chat" className="ask-dialog" lang={locale} aria-labelledby="ask-heading"
      onClose={() => {
        setOpen(false);
        launcher.current?.focus({ preventScroll: true });
      }}
      onClick={event => {
        if (event.target === event.currentTarget) event.currentTarget.close();
      }}>
      <header className="ask-dialog-header">
        <Sparkles className="ask-spark" size={20} aria-hidden="true" />
        <div className="ask-title"><h2 id="ask-heading">{copy.title}</h2><p>{copy.subtitle}</p></div>
        <Button className="ask-close" variant="quiet" aria-label={copy.close} onClick={() => dialog.current?.close()}>
          <X size={21} aria-hidden="true" />
        </Button>
      </header>
      <AskPanel {...props} />
    </dialog>
  </>;
}

function AskPanel({ parcel, parcels, locale, desktop }: AskProps & { desktop: boolean }) {
  const copy = words[locale];
  const starters = [
    [copy.verdict[parcel.card.verdict], copy.verdict[parcel.card.verdict], locale],
    [copy.farm, copy.farm, locale],
    [copy.simulation, copy.simulation, locale],
  ];
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AskResponse>();
  const [history, setHistory] = useState<{ question: string; answer: AskResponse }[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<"short" | "timeout" | "unavailable">();
  const request = useRef<AbortController | null>(null);
  const lastSubmission = useRef<AskSubmission | null>(null);
  const feedback = useRef<HTMLDivElement>(null);
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (pending || answer || error) feedback.current?.scrollIntoView({ block: "nearest" });
  }, [pending, answer, error]);

  async function ask(submission: AskSubmission) {
    const text = submission.question.trim();
    if (!text) return;
    request.current?.abort();
    const done = lastSubmission.current;
    if (answer && done) setHistory(items => [...items, { question: done.question, answer }]);
    const turns = [...history, ...(answer && done ? [{ question: done.question, answer }] : [])]
      .filter(turn => turn.answer.status === "answered")
      .flatMap(turn => ["Q: " + turn.question, "A: " + turn.answer.answer_text])
      .slice(-6).map(line => line.slice(0, 700));
    const controller = new AbortController();
    request.current = controller;
    lastSubmission.current = { ...submission, question: text };
    setQuestion("");
    setPending(true);
    setAnswer(undefined);
    setError(undefined);
    try {
      const clarification = submission.clarification;
      let requestText = text;
      if (clarification) {
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(6000)]);
        const candidates = await Promise.all(clarification.candidateIds.map(id =>
          id === parcel.parcel_id ? parcel : api.parcel(id, signal),
        ));
        requestText = scopeParcelReferences(text, candidates, clarification.parcelId);
        if (requestText.length > 500) {
          setError("short");
          return;
        }
      }
      const result = await api.ask(
        { question: requestText, locale: clarification?.locale ?? null, parcel_id: clarification?.parcelId ?? parcel.parcel_id, history: turns },
        AbortSignal.any([controller.signal, AbortSignal.timeout(6000)]),
      );
      if (!controller.signal.aborted) setAnswer(result);
    } catch (problem) {
      if (!controller.signal.aborted) {
        setError(problem instanceof DOMException && problem.name === "TimeoutError"
          ? "timeout" : "unavailable");
      }
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const previous = lastSubmission.current;
    void ask(previous?.question === question.trim() && !answer ? previous : { question });
  }

  function chooseParcel(option: string, response: AskResponse) {
    const submitted = lastSubmission.current;
    const resolve = (label: string) =>
      parcels.find(item => item.name_en === label || item.name_el === label || item.parcel_id === label);
    const chosen = resolve(option);
    if (!submitted || !chosen) return;
    const candidateIds = response.clarification_options.flatMap(label => {
      const match = resolve(label);
      return match ? [match.parcel_id] : [];
    });
    void ask({
      question: submitted.question,
      clarification: { parcelId: chosen.parcel_id, candidateIds: [...new Set(candidateIds)], locale: response.locale },
    });
  }

  const empty = !pending && !answer && !error;
  const form = <form className="ask-form" onSubmit={submit}>
    <label className="sr-only" htmlFor="agro-question">{copy.label}</label>
    <input id="agro-question" placeholder={copy.placeholder} value={question}
      onChange={event => setQuestion(event.target.value)} maxLength={500} required />
    <Button type="submit" disabled={!question.trim() || pending}>{copy.ask}</Button>
  </form>;
  return <div className="ask-dialog-body">
    <div className="ask-scroll">
    {empty && history.length === 0 && <div className="ask-composer">
      <p className="panel-copy">{copy.description}</p>
    </div>}
    {history.map((turn, index) => <div key={index} className="ask-turn">
      <p className="ask-bubble ask-bubble-user">{turn.question}</p>
      <div className="ask-bubble ask-bubble-ai">
        <p className="answer-text" lang={turn.answer.locale}>{turn.answer.answer_text}</p>
        <p className="ask-how"><Sparkles size={12} aria-hidden="true" /> {turn.answer.planner_mode.startsWith("llm") ? copy.aiAnswer : copy.quickAnswer}</p>
      </div>
    </div>)}
    {!empty && lastSubmission.current && <p className="ask-bubble ask-bubble-user">{lastSubmission.current.question}</p>}
    <div ref={feedback} className="ask-feedback" aria-live="polite">
      {pending && <p className="stage-note">{copy.checking}</p>}
      {error && <Card className="xray-card"><p>{copy[error]}</p><Button variant="outline" onClick={() => {
        if (lastSubmission.current) void ask(lastSubmission.current);
      }}>{copy.retry}</Button></Card>}
      {answer && <div className="ask-bubble ask-bubble-ai">
        <p className="answer-text" lang={answer.locale}>{answer.answer_text}</p>
        <p className="ask-how"><Sparkles size={12} aria-hidden="true" /> {answer.planner_mode.startsWith("llm") ? copy.aiAnswer : copy.quickAnswer}</p>
        {answer.clarification_options.length > 0 && <div className="starter-chips">
          {answer.clarification_options.map(option =>
            <Button key={option} lang={answer.locale} variant="quiet" onClick={() => chooseParcel(option, answer)}>{option}</Button>
          )}
        </div>}
        <details className="ask-details">
          <summary>{copy.details}</summary>
          {answer.tool_call && <div className="tool-trace">
            <h4>{copy.trace}</h4>
            <p>{copy.tools[answer.tool_call.name as keyof typeof copy.tools] ?? answer.tool_call.name} <code title={answer.tool_call.name}>{answer.tool_call.name}</code></p>
            {Object.keys(answer.tool_call.args).length > 0 && <p className="tool-args">
              {Object.entries(answer.tool_call.args).map(([name, value]) => name + " = " + JSON.stringify(value)).join(" · ")}
            </p>}
          </div>}
          <p className="panel-copy">{answer.planner_mode} · {Math.round(answer.elapsed_ms)} ms{answer.fallback_reason && <> · <span lang="en">{answer.fallback_reason.replaceAll("_", " ")}</span></>}</p>
          {answer.fact_ids.length > 0 && <div className="answer-facts">
            <h4>{copy.facts}</h4>
            <ul>{(answer.facts.length ? answer.facts : answer.fact_ids.flatMap(id => parcel.facts.filter(fact => fact.fact_id === id))).map(fact => <li key={fact.fact_id} title={fact.fact_id}>
              <span className="fact-label">{locale === "el" ? fact.label_el : fact.label_en}</span>
              <strong>{factValue(fact, locale)}</strong> <span className="fact-origin">{copy[fact.origin]}</span>
            </li>)}</ul>
          </div>}
        </details>
      </div>}
    </div>
    </div>
    <div className="ask-suggest" role="group" aria-label={copy.description}>
      {starters.map(([label, prompt, lang]) =>
        <Button key={label} lang={lang} variant="quiet" disabled={pending} onClick={() => { void ask({ question: prompt }); }}>{label}</Button>)}
    </div>
    {form}
  </div>;
}
