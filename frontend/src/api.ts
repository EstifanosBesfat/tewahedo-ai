import { errorNotice, type Notice } from "./messages.ts";

/** Boxes are [left, top, right, bottom] as fractions of the page. */
export type PageView = {
  page: number;
  image_url: string;
  boxes: [number, number, number, number][];
};

export type Citation = {
  document_id: string;
  document_title: string | null;
  source_filename: string;
  parent_chunk_id: string;
  page_start: number;
  page_end: number;
  printed_page_label: string | null;
  role: string;
  excerpt: string;
  relevance: string | null;
  quotes: string[];
  page_views: PageView[];
};

/** ``citation`` is null when the point's quote was not found in the book. */
export type AnswerPoint = {
  text: string;
  citation: Citation | null;
};

export type AnswerPayload = {
  answer_id: string;
  answer_text: string;
  abstained: boolean;
  abstention_code: string;
  citations: Citation[];
  points: AnswerPoint[];
};

type ErrorBody = { detail?: { code?: string } };

export type Verdict = "good" | "wrong" | "missing";

/** The server answers under the page's own address: see vite.config.ts and app/site.py. */
export const API_URL = "/api";

/** Carries only a message that is safe and clear for the reader. */
export class AskError extends Error {
  readonly notice: Notice;

  constructor(notice: Notice) {
    super(notice.title);
    this.notice = notice;
  }
}

/** The reader has no valid sign-in, so the page asks for the code. */
export class SignInNeeded extends Error {}

async function call(path: string, body?: object): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new AskError(errorNotice(null));
  }
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as ErrorBody | null;
    if (error?.detail?.code === "sign_in") {
      throw new SignInNeeded();
    }
    throw new AskError(errorNotice(response.status, error?.detail?.code));
  }
  return response;
}

export async function askQuestion(question: string): Promise<AnswerPayload> {
  return (await call("/answers", { question })).json();
}

export async function isSignedIn(): Promise<boolean> {
  const session = (await (await call("/session")).json()) as { signed_in: boolean };
  return session.signed_in;
}

export async function signIn(code: string): Promise<void> {
  await call("/session", { code });
}

/** Only the answer's number is sent, never the question. */
export async function sendFeedback(answerId: string, verdict: Verdict): Promise<void> {
  await call("/feedback", { answer_id: answerId, verdict });
}

/** Titles of the books that can be searched. */
export async function listBooks(): Promise<string[]> {
  const books = (await (await call("/documents")).json()) as { title: string | null }[];
  return books.flatMap((book) => (book.title === null ? [] : [book.title]));
}
