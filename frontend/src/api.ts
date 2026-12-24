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

type ErrorBody = {
  detail?: {
    code?: string;
    message?: string;
  };
};

export const API_URL = "http://127.0.0.1:8000";

export async function askQuestion(question: string): Promise<AnswerPayload> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/answers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
  } catch {
    throw new Error(
      "The backend is not running. Start it from the backend folder on port 8000.",
    );
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ErrorBody | null;
    const code = body?.detail?.code;
    const message = body?.detail?.message;
    throw new Error(friendlyError(response.status, code, message));
  }

  return (await response.json()) as AnswerPayload;
}

function friendlyError(
  status: number,
  code: string | undefined,
  message: string | undefined,
): string {
  if (code === "rate_limit" || status === 429) {
    return "Gemini's free tier is limiting requests. Wait a moment and try again.";
  }
  if (code === "authentication") {
    return "The Gemini key was rejected. Check backend/.env on this computer.";
  }
  if (code === "model_unavailable") {
    return "The configured Gemini model did not respond.";
  }
  if (status === 503) {
    return message ?? "Gemini is not configured. Set GEMINI_API_KEY in backend/.env.";
  }
  if (status === 422) {
    return "Enter a question of 500 characters or fewer.";
  }
  return message ?? "The answer request failed.";
}
