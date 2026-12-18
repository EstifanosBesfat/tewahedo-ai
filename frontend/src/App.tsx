import { useState, type FormEvent } from "react";
import { API_URL, askQuestion, type AnswerPayload } from "./api";
import { books, pipeline, samples, score, scoredOn, type StageStatus } from "./progress";

const statusLabel: Record<StageStatus, string> = {
  done: "Done",
  measured: "Measured",
  later: "Later",
};

export default function App() {
  const [question, setQuestion] = useState(samples[0].question);
  const [waiting, setWaiting] = useState(false);
  const [answer, setAnswer] = useState<AnswerPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = question.trim();
    if (trimmed === "" || waiting) {
      return;
    }
    setWaiting(true);
    setAnswer(null);
    setError(null);
    try {
      setAnswer(await askQuestion(trimmed));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The answer request failed.");
    } finally {
      setWaiting(false);
    }
  }

  return (
    <div className="min-h-screen bg-parchment font-sans text-ink">
      <main className="mx-auto flex max-w-3xl flex-col gap-8 px-5 py-10">
        <header className="flex flex-col gap-3">
          <p className="text-sm font-semibold tracking-wide text-gold uppercase">
            Ethiopian Orthodox Tewahedo
          </p>
          <h1 className="text-4xl font-bold text-pine-dark">Tewahedo AI</h1>
          <p className="max-w-2xl text-lg leading-relaxed">
            A local assistant that answers from three indexed books and cites the
            passage it used. This page is a snapshot of the work so far, plus a
            box where you can ask a question.
          </p>
        </header>

        <section className="grid gap-3 sm:grid-cols-3" aria-label="Latest scores">
          <article className="rounded-2xl bg-pine px-5 py-4 text-parchment">
            <p className="text-sm text-parchment/80">Full matches</p>
            <p className="mt-1 text-3xl font-bold">
              {score.fullMatch}
              <span className="text-lg font-semibold"> / {score.scored}</span>
            </p>
            <p className="mt-2 text-sm">Scored run, {scoredOn}</p>
          </article>
          <article className="rounded-2xl border border-line bg-card px-5 py-4">
            <p className="text-sm text-ink/70">Meron</p>
            <p className="mt-1 text-3xl font-bold text-pine">{score.meron}</p>
            <p className="mt-2 text-sm">Halewotegziabher {score.halewotegziabher}</p>
          </article>
          <article className="rounded-2xl border border-line bg-card px-5 py-4">
            <p className="text-sm text-ink/70">10 Commandments</p>
            <p className="mt-2 text-base leading-snug">{score.commandments}</p>
          </article>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="text-xl font-bold text-pine-dark">What is finished</h2>
          <ul className="flex flex-col gap-3">
            {pipeline.map((stage) => (
              <li
                key={stage.title}
                className="flex items-start justify-between gap-4 rounded-2xl border border-line bg-card px-4 py-3"
              >
                <div>
                  <p className="font-semibold">{stage.title}</p>
                  <p className="mt-1 text-sm leading-relaxed text-ink/80">{stage.detail}</p>
                </div>
                <span
                  className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${
                    stage.status === "done"
                      ? "bg-pine text-parchment"
                      : stage.status === "measured"
                        ? "bg-gold text-parchment"
                        : "bg-line text-ink"
                  }`}
                >
                  {statusLabel[stage.status]}
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="text-xl font-bold text-pine-dark">Books in the index</h2>
          <ul className="grid gap-3 sm:grid-cols-3">
            {books.map((book) => (
              <li key={book.id} className="rounded-2xl border border-line bg-card px-4 py-4">
                <p className="font-semibold">{book.title}</p>
                <p className="mt-2 text-2xl font-bold text-pine">{book.units}</p>
                <p className="text-sm text-ink/70">retrieval units, exact match</p>
              </li>
            ))}
          </ul>
          <p className="text-sm leading-relaxed text-ink/80">
            {score.outOfScope}. {score.rateLimited}.
          </p>
        </section>

        <section className="rounded-3xl border border-line bg-card p-5">
          <h2 className="text-xl font-bold text-pine-dark">Ask a question</h2>
          <p className="mt-2 text-sm leading-relaxed text-ink/80">
            Answers come from the indexed books. The first question loads the local
            search model, so it can take a few minutes. Later questions are faster.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {samples.map((sample) => (
              <button
                key={sample.question}
                type="button"
                className="rounded-full border border-line bg-parchment px-3 py-1.5 text-sm hover:border-gold"
                onClick={() => setQuestion(sample.question)}
              >
                {sample.label}
              </button>
            ))}
          </div>
          <form className="mt-4 flex flex-col gap-3" onSubmit={onSubmit}>
            <label className="text-sm font-semibold" htmlFor="question">
              Question
            </label>
            <textarea
              id="question"
              name="question"
              value={question}
              maxLength={500}
              rows={3}
              className="w-full rounded-2xl border border-line bg-parchment px-4 py-3 text-lg leading-relaxed outline-none focus:border-pine"
              onChange={(event) => setQuestion(event.target.value)}
            />
            <button
              type="submit"
              disabled={waiting || question.trim() === ""}
              className="self-start rounded-full bg-pine px-5 py-2.5 font-semibold text-parchment disabled:opacity-60"
            >
              {waiting ? "Searching…" : "Ask"}
            </button>
          </form>
          <div aria-live="polite" className="mt-4">
            {waiting ? (
              <p className="rounded-2xl bg-parchment px-4 py-3 text-sm leading-relaxed">
                Searching the books. The first question also loads the local model,
                so this can take a few minutes.
              </p>
            ) : null}
            {error !== null ? (
              <p className="rounded-2xl bg-parchment px-4 py-3 text-sm leading-relaxed text-pine-dark">
                {error}
              </p>
            ) : null}
            {answer !== null ? <AnswerCard answer={answer} /> : null}
          </div>
        </section>
      </main>
    </div>
  );
}

function AnswerCard({ answer }: { answer: AnswerPayload }) {
  return (
    <article className="flex flex-col gap-3 rounded-2xl bg-parchment px-4 py-4">
      {answer.abstained ? (
        <p className="text-sm font-semibold text-gold">
          Abstained ({answer.abstention_code})
        </p>
      ) : (
        <p className="text-sm font-semibold text-pine">Answer</p>
      )}
      <p className="text-lg leading-relaxed">{answer.answer_text}</p>
      {answer.citations.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {answer.citations.map((citation) => (
            <li
              key={`${citation.parent_chunk_id}-${citation.page_start}`}
              className="rounded-xl border border-line bg-card px-3 py-2 text-sm"
            >
              <p className="font-semibold">
                {citation.document_title ?? citation.document_id} · PDF ገጽ {citation.page_start}
                {citation.page_end !== citation.page_start ? `–${citation.page_end}` : ""}
                {citation.printed_page_label !== null
                  ? ` (የመጽሐፉ ገጽ ${citation.printed_page_label})`
                  : ""}
              </p>
              <p className="mt-1 text-ink/80">{citation.excerpt}</p>
              <a
                href={`${API_URL}${citation.pdf_url}`}
                target="_blank"
                rel="noreferrer"
                className="mt-2 inline-block font-semibold text-pine underline hover:text-gold"
              >
                ምንጩን ክፈት (PDF ገጽ {citation.page_start})
              </a>
              <p className="mt-1 text-xs text-ink/60">{citation.parent_chunk_id}</p>
            </li>
          ))}
        </ul>
      ) : null}
      {answer.model_name !== null ? (
        <p className="text-xs text-ink/60">{answer.model_name}</p>
      ) : null}
    </article>
  );
}
