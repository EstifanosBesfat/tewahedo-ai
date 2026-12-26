import { errorNotice, type Notice } from "./messages";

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
  pdf_url: string;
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
  answer_text: string;
  abstained: boolean;
  abstention_code: string;
  model_name: string | null;
  citations: Citation[];
  points: AnswerPoint[];
};

type ErrorBody = { detail?: { code?: string } };

export const API_URL = "http://127.0.0.1:8000";

/** Carries only a message that is safe and clear for the reader. */
export class AskError extends Error {
  readonly notice: Notice;

  constructor(notice: Notice) {
    super(notice.title);
    this.notice = notice;
  }
}

export async function askQuestion(question: string): Promise<AnswerPayload> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/answers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
  } catch {
    throw new AskError(errorNotice(null));
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ErrorBody | null;
    throw new AskError(errorNotice(response.status, body?.detail?.code));
  }
  return (await response.json()) as AnswerPayload;
}
