import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  AskError,
  askQuestion,
  isSignedIn,
  listBooks,
  SignInNeeded,
  type AnswerPayload,
} from "./api.ts";
import { Feedback } from "./Feedback.tsx";
import { declinedNotice, errorNotice, type Notice } from "./messages.ts";
import { NoticeText } from "./Notice.tsx";
import { SignIn } from "./SignIn.tsx";
import { Points, Sources } from "./Sources.tsx";

const EXAMPLES = ["ሜሮን ምንድን ነው?", "ጸሎት ማለት ምን ማለት ነው?", "ሁለተኛው ትእዛዝ ምን ይላል?"];

export default function App() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [error, setError] = useState<Notice | null>(null);

  useEffect(() => {
    isSignedIn()
      .then(setSignedIn)
      .catch((caught) => setError(caught instanceof AskError ? caught.notice : errorNotice(500)));
  }, []);

  let content: ReactNode = null;
  if (error !== null) {
    content = (
      <div className="rounded-2xl border border-line bg-card px-4 py-4">
        <NoticeText notice={error} />
      </div>
    );
  } else if (signedIn === true) {
    content = <Ask onSignInNeeded={() => setSignedIn(false)} />;
  } else if (signedIn === false) {
    content = <SignIn onDone={() => setSignedIn(true)} />;
  }

  return (
    <div className="min-h-screen bg-parchment font-sans text-ink">
      <main className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8 sm:px-5 sm:py-10">
        <header className="flex flex-col gap-3">
          <p className="font-semibold text-gold">የኢትዮጵያ ኦርቶዶክስ ተዋሕዶ</p>
          <h1 className="text-3xl leading-snug font-bold text-pine-dark sm:text-4xl sm:leading-snug">
            ከቤተ ክርስቲያን መጽሐፎች መልስ ከነምንጩ
          </h1>
          <p className="text-lg leading-relaxed">
            ጥያቄዎን በአማርኛ ይጻፉ። መልሱ የሚዘጋጀው ከመጽሐፎቹ ብቻ ነው፤ የተወሰደበትን ገጽም ያሳያል።
          </p>
        </header>
        {content}
      </main>
    </div>
  );
}

function Ask({ onSignInNeeded }: { onSignInNeeded: () => void }) {
  const [question, setQuestion] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [answer, setAnswer] = useState<AnswerPayload | null>(null);
  const [error, setError] = useState<Notice | null>(null);
  const [books, setBooks] = useState<string[]>([]);

  useEffect(() => {
    // The list is only information, so the page works without it.
    listBooks().then(setBooks).catch(() => {});
  }, []);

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
      if (caught instanceof SignInNeeded) {
        onSignInNeeded();
        return;
      }
      setError(caught instanceof AskError ? caught.notice : errorNotice(500));
    } finally {
      setWaiting(false);
    }
  }

  return (
    <>
      <section className="rounded-3xl border border-line bg-card p-4 sm:p-5">
        <form className="flex flex-col gap-3" onSubmit={onSubmit}>
          <label className="text-xl font-bold text-pine-dark" htmlFor="question">
            ጥያቄዎ
          </label>
          <textarea
            id="question"
            name="question"
            value={question}
            maxLength={500}
            rows={3}
            placeholder="ለምሳሌ፦ ሜሮን ምንድን ነው?"
            className="w-full rounded-2xl border border-line bg-parchment px-4 py-3 text-lg leading-relaxed outline-none focus:border-pine"
            onChange={(event) => setQuestion(event.target.value)}
          />
          <button
            type="submit"
            disabled={waiting || question.trim() === ""}
            className="min-h-11 self-start rounded-full bg-pine px-6 py-2.5 font-semibold text-parchment disabled:opacity-60"
          >
            {waiting ? "በመፈለግ ላይ…" : "ይጠይቁ"}
          </button>
        </form>
        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              className="min-h-11 rounded-full border border-line bg-parchment px-4 py-2 text-left hover:border-gold"
              onClick={() => setQuestion(example)}
            >
              {example}
            </button>
          ))}
        </div>
        <p className="mt-4 text-sm leading-relaxed text-ink/80">
          ጥያቄዎን እኛ አናስቀምጥም። መልሱን ለማዘጋጀት ግን ወደ ጉግል ይላካል። ጉግል አገልግሎቱን ለማሻሻል ሊጠቀምበት፣ ሰዎችም ሊያነቡት ይችላሉ። ስለዚህ ስምዎንና የግል ምስጢርዎን አይጻፉ።
        </p>
      </section>
      <div aria-live="polite" className="empty:hidden">
        {waiting ? (
          <p className="rounded-2xl border border-line bg-card px-4 py-4 leading-relaxed">
            መጽሐፎቹን እየፈለግን ነው። መልሱ እስከ አንድ ደቂቃ ሊወስድ ይችላል።
          </p>
        ) : null}
        {error !== null ? (
          <div className="rounded-2xl border border-line bg-card px-4 py-4">
            <NoticeText notice={error} />
          </div>
        ) : null}
        {answer !== null ? <AnswerCard key={answer.answer_id} answer={answer} /> : null}
      </div>
      {books.length > 0 ? (
        <section className="flex flex-col gap-2">
          <h2 className="text-lg font-bold text-pine-dark">መልስ የሚገኝባቸው መጽሐፎች</h2>
          <ul className="flex flex-wrap gap-2">
            {books.map((book) => (
              <li key={book} className="rounded-xl border border-line bg-card px-3 py-2">
                {book}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}

function AnswerCard({ answer }: { answer: AnswerPayload }) {
  const declined = answer.abstained ? declinedNotice(answer.abstention_code) : null;
  if (declined !== null) {
    return (
      <article className="flex flex-col gap-3 rounded-2xl border border-line bg-card px-4 py-4">
        <NoticeText notice={declined} />
        <Sources citations={answer.citations} />
      </article>
    );
  }
  return (
    <article className="flex flex-col gap-4 rounded-2xl border border-line bg-card px-4 py-4">
      <h2 className="text-xl font-bold text-pine-dark">መልስ</h2>
      {answer.points.length > 0 ? (
        <>
          <p className="text-lg leading-relaxed">{answer.answer_text.split("\n- ")[0]}</p>
          <Points points={answer.points} />
        </>
      ) : (
        <>
          <p className="text-lg leading-relaxed whitespace-pre-line">{answer.answer_text}</p>
          <Sources citations={answer.citations} />
        </>
      )}
      <p className="text-sm leading-relaxed text-ink/80">
        መልሱን ያዘጋጀው ኮምፒውተር ስለሆነ ሊሳሳት ይችላል። ከመጽሐፉ ገጽ ጋር ያመሳክሩት።
      </p>
      <Feedback answerId={answer.answer_id} />
    </article>
  );
}
