import { useState, type FormEvent } from "react";
import { AskError, signIn } from "./api.ts";
import { errorNotice, type Notice } from "./messages.ts";
import { NoticeText } from "./Notice.tsx";

export function SignIn({ onDone }: { onDone: () => void }) {
  const [code, setCode] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState<Notice | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setWaiting(true);
    setError(null);
    try {
      await signIn(code);
      onDone();
    } catch (caught) {
      setError(caught instanceof AskError ? caught.notice : errorNotice(500));
      setWaiting(false);
    }
  }

  return (
    <section className="rounded-3xl border border-line bg-card p-5">
      <h2 className="text-xl font-bold text-pine-dark">የመግቢያ ኮድ</h2>
      <p className="mt-2 leading-relaxed">
        ይህ አገልግሎት ለጊዜው ለተጋበዙ ሰዎች ብቻ ነው። የተላከልዎን ኮድ ያስገቡ።
      </p>
      <form className="mt-4 flex flex-col gap-3" onSubmit={onSubmit}>
        <label className="font-semibold" htmlFor="code">
          ኮድ
        </label>
        <input
          id="code"
          value={code}
          maxLength={40}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          placeholder="XXXXX-XXXXX"
          className="w-full rounded-2xl border border-line bg-parchment px-4 py-3 text-lg tracking-widest outline-none focus:border-pine"
          onChange={(event) => setCode(event.target.value)}
        />
        <button
          type="submit"
          disabled={waiting || code.trim() === ""}
          className="min-h-11 self-start rounded-full bg-pine px-6 py-2.5 font-semibold text-parchment disabled:opacity-60"
        >
          ይግቡ
        </button>
      </form>
      <div aria-live="polite">
        {error !== null ? (
          <div className="mt-4 rounded-2xl bg-parchment px-4 py-4">
            <NoticeText notice={error} />
          </div>
        ) : null}
      </div>
    </section>
  );
}
