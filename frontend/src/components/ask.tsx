import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import type { AskResponse, Locale, Parcel, ParcelSummary } from "../types/contracts";
import { Badge, Button, Card } from "./ui";

const words = {
  en: {
    title: "Ask the agronomist", description: "Ask in English or Greek about a field, sensor, or irrigation plan.",
    label: "Question for the agronomist", placeholder: "Type a question about your fields", ask: "Ask",
    checking: "Checking the parcel data…", short: "Shorten the question, then try again.",
    timeout: "The request timed out. Try again.", unavailable: "The agronomist service is unavailable. Try again.", retry: "Retry",
    answered: "Answer", clarification: "Clarification", refusal: "Question outside scope", error: "Check your question",
    llm: "LLM planner", fallback: "Deterministic fallback", trace: "Tool trace", facts: "Supporting facts",
    real: "real", assumed: "assumed", synthetic: "synthetic",
    starters: [
      ["Why check this sensor?", "What do the sensors say about this parcel?", "en"],
      ["Δοκίμασε 25,5 mm", "Τι αλλάζει με 25,5 mm σε αυτό το αγροτεμάχιο;", "el"],
      ["Which fields need attention?", "Which fields need attention?", "en"],
    ],
  },
  el: {
    title: "Ρώτησε τον γεωπόνο", description: "Ρώτησε στα ελληνικά ή στα αγγλικά για ένα αγροτεμάχιο, έναν αισθητήρα ή το πότισμα.",
    label: "Ερώτηση προς τον γεωπόνο", placeholder: "Γράψε μια ερώτηση για τα χωράφια σου", ask: "Ρώτησε",
    checking: "Έλεγχος των στοιχείων του αγροτεμαχίου…", short: "Συντόμευσε την ερώτηση και δοκίμασε ξανά.",
    timeout: "Ο χρόνος αναμονής έληξε. Δοκίμασε ξανά.", unavailable: "Η υπηρεσία δεν είναι διαθέσιμη. Δοκίμασε ξανά.",
    retry: "Δοκίμασε ξανά", answered: "Απάντηση", clarification: "Διευκρίνιση", refusal: "Ερώτηση εκτός θέματος",
    error: "Έλεγξε την ερώτησή σου", llm: "Σχεδιασμός με LLM", fallback: "Απάντηση βάσει κανόνων",
    trace: "Εργαλείο που χρησιμοποιήθηκε", facts: "Στοιχεία τεκμηρίωσης",
    real: "πραγματικό", assumed: "κατά παραδοχή", synthetic: "συνθετικό",
    starters: [
      ["Γιατί θέλει έλεγχο ο αισθητήρας;", "Τι λένε οι αισθητήρες για αυτό το αγροτεμάχιο;", "el"],
      ["Δοκίμασε 25,5 mm", "Τι αλλάζει με 25,5 mm σε αυτό το αγροτεμάχιο;", "el"],
      ["Ποια χωράφια θέλουν προσοχή;", "Ποια αγροτεμάχια θέλουν προσοχή;", "el"],
    ],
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
  if (!alternatives.length) return question;
  const word = "[\\p{L}\\p{M}\\p{N}_]";
  const references = new RegExp("(?<!" + word + ")(?:" + alternatives.join("|") + ")(?!" + word + ")", "giu");
  return question.normalize("NFD").replace(references, () => parcelId).normalize("NFC");
}

export function AskPanel({ parcel, parcels, locale, standalone }: {
  parcel: Parcel; parcels: ParcelSummary[]; locale: Locale; standalone?: boolean;
}) {
  const copy = words[locale];
  const Heading = standalone ? "h2" : "h3";
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AskResponse>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<"short" | "timeout" | "unavailable">();
  const request = useRef<AbortController | null>(null);
  const lastSubmission = useRef<AskSubmission | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function ask(submission: AskSubmission) {
    const text = submission.question.trim();
    if (!text) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    lastSubmission.current = { ...submission, question: text };
    setQuestion(text);
    setPending(true);
    setAnswer(undefined);
    setError(undefined);
    try {
      const clarification = submission.clarification;
      let requestText = text;
      if (clarification) {
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(3000)]);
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
        { question: requestText, locale: clarification?.locale ?? null, parcel_id: clarification?.parcelId ?? parcel.parcel_id },
        AbortSignal.any([controller.signal, AbortSignal.timeout(3000)]),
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
    void ask(previous?.question === question.trim() ? previous : { question });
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

  return <section className="ask-panel" aria-labelledby="ask-heading">
    <Card className="xray-card">
      <Heading id="ask-heading" className="panel-title">{copy.title}</Heading>
      <p className="panel-copy">{copy.description}</p>
      <div className="starter-chips">
        {copy.starters.map(([label, prompt, lang]) =>
          <Button key={label} lang={lang} variant="quiet" disabled={pending} onClick={() => { void ask({ question: prompt }); }}>{label}</Button>)}
      </div>
      <form className="ask-form" onSubmit={submit}>
        <label className="sr-only" htmlFor="agro-question">{copy.label}</label>
        <input id="agro-question" placeholder={copy.placeholder} value={question}
          onChange={event => setQuestion(event.target.value)} maxLength={500} required />
        <Button type="submit" disabled={!question.trim() || pending}>{copy.ask}</Button>
      </form>
    </Card>
    <div className="ask-feedback" aria-live="polite">
      {pending && <p className="stage-note">{copy.checking}</p>}
      {error && <Card className="xray-card"><p>{copy[error]}</p><Button variant="outline" onClick={() => {
        if (lastSubmission.current) void ask(lastSubmission.current);
      }}>{copy.retry}</Button></Card>}
      {answer && <Card className="xray-card">
        <div className="panel-heading">
          <h3>{copy[answer.status]}</h3>
          <Badge>{answer.planner_mode === "llm" ? copy.llm : copy.fallback}</Badge>
        </div>
        <p className="answer-text" lang={answer.locale}>{answer.answer_text}</p>
        {answer.clarification_options.length > 0 && <div className="starter-chips">
          {answer.clarification_options.map(option =>
            <Button key={option} lang={answer.locale} variant="quiet" onClick={() => chooseParcel(option, answer)}>{option}</Button>
          )}
        </div>}
        {answer.tool_call && <div className="tool-trace">
          <h4>{copy.trace}</h4>
          <p><code>{answer.tool_call.name}</code></p>
          {Object.keys(answer.tool_call.args).length > 0 && <p className="tool-args">
            {Object.entries(answer.tool_call.args).map(([name, value]) => name + " = " + JSON.stringify(value)).join(" · ")}
          </p>}
        </div>}
        <p className="panel-copy">{Math.round(answer.elapsed_ms)} ms{answer.fallback_reason && <> · <span lang="en">{answer.fallback_reason.replaceAll("_", " ")}</span></>}</p>
        {answer.fact_ids.length > 0 && <div className="answer-facts">
          <h4>{copy.facts}</h4>
          <ul>{answer.fact_ids.map(id => {
            const fact = answer.facts.find(item => item.fact_id === id);
            return <li key={id}><code>{id}</code>{fact && <span> · {copy[fact.origin]}</span>}</li>;
          })}</ul>
        </div>}
      </Card>}
    </div>
  </section>;
}
