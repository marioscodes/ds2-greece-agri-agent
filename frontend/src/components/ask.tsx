import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import type { AskResponse, Parcel, ParcelSummary } from "../types/contracts";
import { Badge, Button, Card } from "./ui";

const starters = [
  ["Why check this sensor?", "What do the sensors say about this parcel?"],
  ["Δοκίμασε 25,5 mm", "Τι αλλάζει με 25,5 mm σε αυτό το αγροτεμάχιο;"],
  ["Which fields need attention?", "Which fields need attention?"],
] as const;

export function AskPanel({ parcel, parcels }: { parcel: Parcel; parcels: ParcelSummary[] }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AskResponse>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function ask(value: string, context = parcel.parcel_id) {
    const text = value.trim();
    if (!text) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setQuestion(text);
    setPending(true);
    setAnswer(undefined);
    setError("");
    try {
      const result = await api.ask(
        { question: text, locale: null, parcel_id: context },
        AbortSignal.any([controller.signal, AbortSignal.timeout(3000)]),
      );
      setAnswer(result);
    } catch (problem) {
      if (!controller.signal.aborted) {
        setError(problem instanceof DOMException && problem.name === "TimeoutError"
          ? "The request timed out. Try again."
          : "The agronomist service is unavailable. Try again.");
      }
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ask(question);
  }

  return <>
    <Card className="xray-card">
      <h3 className="panel-title">Ask the agronomist</h3>
      <p className="panel-copy">Ask in English or Greek about a field, sensor, or irrigation plan.</p>
      <div className="starter-chips">
        {starters.map(([label, prompt]) =>
          <Button key={label} variant="quiet" disabled={pending} onClick={() => { void ask(prompt); }}>{label}</Button>)}
      </div>
      <form className="ask-form" onSubmit={submit}>
        <label className="sr-only" htmlFor="agro-question">Question for the agronomist</label>
        <input id="agro-question" placeholder="Type a question about your fields" value={question}
          onChange={event => setQuestion(event.target.value)} maxLength={500} required />
        <Button type="submit" disabled={!question.trim() || pending}>Ask</Button>
      </form>
    </Card>
    <div aria-live="polite">
      {pending && <p className="stage-note">Checking the parcel data…</p>}
      {error && <Card className="xray-card"><p>{error}</p><Button variant="outline" onClick={() => { void ask(question); }}>Retry</Button></Card>}
      {answer && <Card className="xray-card">
        <div className="panel-heading">
          <h3>{answer.status === "answered" ? "Answer" : answer.status === "clarification" ? "Clarification" : answer.status === "refusal" ? "Question outside scope" : "Check your question"}</h3>
          <Badge>{answer.planner_mode === "llm" ? "LLM planner" : "Deterministic fallback"}</Badge>
        </div>
        <p className="answer-text" lang={answer.locale}>{answer.answer_text}</p>
        {answer.clarification_options.length > 0 && <div className="starter-chips">
          {answer.clarification_options.map(option => {
            const match = parcels.find(item => item.name_en === option || item.name_el === option || item.parcel_id === option);
            return <Button key={option} variant="quiet" onClick={() => { void ask(question + " — " + option, match?.parcel_id); }}>{option}</Button>;
          })}
        </div>}
        {answer.tool_call && <div className="tool-trace">
          <h4>Tool trace</h4>
          <p><code>{answer.tool_call.name}</code></p>
          {Object.keys(answer.tool_call.args).length > 0 && <p className="tool-args">
            {Object.entries(answer.tool_call.args).map(([name, value]) => name + " = " + JSON.stringify(value)).join(" · ")}
          </p>}
        </div>}
        <p className="panel-copy">{Math.round(answer.elapsed_ms)} ms{answer.fallback_reason ? " · " + answer.fallback_reason.replaceAll("_", " ") : ""}</p>
        {answer.fact_ids.length > 0 && <div className="answer-facts">
          <h4>Supporting facts</h4>
          <ul>{answer.fact_ids.map(id => {
            const fact = answer.facts.find(item => item.fact_id === id);
            return <li key={id}><code>{id}</code>{fact && <span> · {fact.origin}</span>}</li>;
          })}</ul>
        </div>}
      </Card>}
    </div>
  </>;
}
