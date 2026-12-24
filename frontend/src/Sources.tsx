import { useState, type ReactNode } from "react";
import { API_URL, type AnswerPoint, type Citation, type PageView } from "./api";

const CONTEXT = 140;

const relevanceLabel: Record<string, string> = {
  high: "ተዛማጅነት፦ ከፍተኛ",
  medium: "ተዛማጅነት፦ መካከለኛ",
};

export function Sources({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) {
    return null;
  }
  return (
    <section className="flex flex-col gap-2" lang="am">
      <h3 className="font-semibold text-pine-dark">ምንጮች</h3>
      <ol className="flex flex-col gap-3">
        {citations.map((citation, index) => (
          <SourceCard
            key={citation.parent_chunk_id}
            citation={citation}
            rank={index + 1}
          />
        ))}
      </ol>
    </section>
  );
}

/** A list answer: each point opens the place in the book where it stands. */
export function Points({ points }: { points: AnswerPoint[] }) {
  return (
    <ol className="flex flex-col gap-2" lang="am">
      {points.map((point, index) => (
        <PointRow key={`${index}-${point.text}`} point={point} rank={index + 1} />
      ))}
    </ol>
  );
}

function PointRow({ point, rank }: { point: AnswerPoint; rank: number }) {
  const [open, setOpen] = useState(false);
  const { citation } = point;
  return (
    <li className="rounded-xl border border-line bg-card px-4 py-3">
      <p className="text-lg leading-relaxed">
        {rank}. {point.text}
      </p>
      {citation === null ? (
        <p className="mt-1 text-sm text-ink/80">ለዚህ ነጥብ የተረጋገጠ ጥቅስ በመጽሐፉ ውስጥ አልተገኘም።</p>
      ) : (
        <button
          type="button"
          aria-expanded={open}
          className="mt-1 text-left text-sm font-semibold text-pine underline hover:text-gold"
          onClick={() => setOpen(!open)}
        >
          {open ? "ምንጩን ደብቅ" : "ምንጩን አሳይ"} · {sourceName(citation)}
        </button>
      )}
      {open && citation !== null ? <SourceDetails citation={citation} /> : null}
    </li>
  );
}

function sourceName(citation: Citation): string {
  const pages = citation.page_views.map((view) => view.page).join("፣ ");
  const printed =
    citation.printed_page_label !== null ? ` (የመጽሐፉ ገጽ ${citation.printed_page_label})` : "";
  return `${citation.document_title ?? citation.document_id} · PDF ገጽ ${pages}${printed}`;
}

function SourceCard({ citation, rank }: { citation: Citation; rank: number }) {
  return (
    <li className="rounded-xl border border-line bg-card px-4 py-3 text-sm">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-semibold">
          {rank}. {sourceName(citation)}
        </p>
        {citation.relevance !== null ? (
          <span
            className={`rounded-full px-3 py-0.5 text-xs font-semibold ${
              citation.relevance === "high"
                ? "bg-pine text-parchment"
                : "border border-line bg-parchment"
            }`}
          >
            {relevanceLabel[citation.relevance] ?? citation.relevance}
          </span>
        ) : null}
      </div>
      <SourceDetails citation={citation} />
    </li>
  );
}

function SourceDetails({ citation }: { citation: Citation }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="text-sm">
      <p className="mt-2 text-base leading-loose whitespace-pre-line text-ink/80">
        {markQuotes(citation.excerpt, citation.quotes)}
      </p>
      <div className="mt-2 flex flex-wrap gap-4 font-semibold text-pine">
        <button
          type="button"
          aria-expanded={open}
          className="underline hover:text-gold"
          onClick={() => setOpen(!open)}
        >
          {open ? "ገጹን ደብቅ" : "ገጹን አሳይ"}
        </button>
        <a
          href={`${API_URL}${citation.pdf_url}`}
          target="_blank"
          rel="noreferrer"
          className="underline hover:text-gold"
        >
          PDF ክፈት
        </a>
      </div>
      {open
        ? citation.page_views.map((view) => <PagePicture key={view.page} view={view} />)
        : null}
    </div>
  );
}

function PagePicture({ view }: { view: PageView }) {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return <p className="mt-3">የገጹን ምስል ማሳየት አልተቻለም።</p>;
  }
  return (
    <figure className="mt-3">
      {view.boxes.length === 0 ? (
        <figcaption className="mb-2 text-ink/80">
          ጥቅሱ በገጹ ላይ ያለበትን ትክክለኛ ቦታ ማግኘት አልተቻለም።
        </figcaption>
      ) : null}
      <div className="relative overflow-hidden rounded-lg border border-line">
        <img
          src={`${API_URL}${view.image_url}`}
          alt={`PDF ገጽ ${view.page}`}
          className="block w-full"
          onError={() => setFailed(true)}
        />
        {view.boxes.map(([left, top, right, bottom]) => (
          <span
            key={`${left}-${top}-${right}-${bottom}`}
            aria-hidden="true"
            className="absolute rounded-sm bg-yellow-300/50 mix-blend-multiply"
            style={{
              left: `${left * 100 - 0.4}%`,
              top: `${top * 100 - 0.2}%`,
              width: `${(right - left) * 100 + 0.8}%`,
              height: `${(bottom - top) * 100 + 0.4}%`,
            }}
          />
        ))}
      </div>
    </figure>
  );
}

/** The quotes marked inside the stored text, with a little text around them. */
function markQuotes(text: string, quotes: string[]): ReactNode {
  const spans = quotes
    .map((quote) => ({ start: text.indexOf(quote), end: text.indexOf(quote) + quote.length }))
    .filter((span) => span.start >= 0)
    .sort((a, b) => a.start - b.start);
  if (spans.length === 0) {
    return tidy(text);
  }
  const from = wordStart(text, spans[0].start - CONTEXT);
  const to = wordEnd(text, Math.max(...spans.map((span) => span.end)) + CONTEXT);
  const parts: ReactNode[] = [from > 0 ? "… " : ""];
  let position = from;
  for (const span of spans) {
    const start = Math.max(span.start, position);
    if (span.end <= start) {
      continue;
    }
    parts.push(tidy(text.slice(position, start)));
    parts.push(
      <mark key={start} className="rounded-sm bg-yellow-200 px-0.5 text-ink">
        {tidy(text.slice(start, span.end))}
      </mark>,
    );
    position = span.end;
  }
  parts.push(tidy(text.slice(position, to)), to < text.length ? " …" : "");
  return parts;
}

/** Blank lines between paragraphs take too much room in a card. */
function tidy(text: string): string {
  return text.replace(/\n+/g, "\n");
}

function wordStart(text: string, index: number): number {
  if (index <= 0) {
    return 0;
  }
  return text.lastIndexOf(" ", index) + 1;
}

function wordEnd(text: string, index: number): number {
  const space = text.indexOf(" ", index);
  return index >= text.length || space < 0 ? text.length : space;
}
