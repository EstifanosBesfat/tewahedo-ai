import { useState } from "react";
import { sendFeedback, type Verdict } from "./api.ts";

const CHOICES: { verdict: Verdict; label: string }[] = [
  { verdict: "good", label: "ትክክል ነው" },
  { verdict: "wrong", label: "ስህተት አለው" },
  { verdict: "missing", label: "የጎደለ ነገር አለ" },
];

export function Feedback({ answerId }: { answerId: string }) {
  const [chosen, setChosen] = useState<Verdict | null>(null);
  const [failed, setFailed] = useState(false);

  async function choose(verdict: Verdict) {
    const before = chosen;
    setChosen(verdict);
    setFailed(false);
    try {
      await sendFeedback(answerId, verdict);
    } catch {
      setChosen(before);
      setFailed(true);
    }
  }

  return (
    <section className="flex flex-col gap-2 border-t border-line pt-4">
      <h3 className="font-semibold text-pine-dark">ይህ መልስ እንዴት ነው?</h3>
      <div className="flex flex-wrap gap-2">
        {CHOICES.map(({ verdict, label }) => (
          <button
            key={verdict}
            type="button"
            aria-pressed={chosen === verdict}
            className={`min-h-11 rounded-full border px-4 py-2 ${
              chosen === verdict
                ? "border-pine bg-pine text-parchment"
                : "border-line bg-card hover:border-gold"
            }`}
            onClick={() => choose(verdict)}
          >
            {label}
          </button>
        ))}
      </div>
      <p aria-live="polite" className="text-sm text-ink/80">
        {failed
          ? "አስተያየትዎ አልደረሰንም፤ እንደገና ይሞክሩ።"
          : chosen !== null
            ? "እናመሰግናለን፤ አስተያየትዎ ደርሶናል። ጥያቄዎ ግን አብሮ አልተላከም።"
            : null}
      </p>
    </section>
  );
}
