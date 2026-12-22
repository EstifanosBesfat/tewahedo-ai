export type StageStatus = "done" | "measured" | "later";

export type PipelineStage = {
  title: string;
  detail: string;
  status: StageStatus;
};

export const scoredOn = "7 Nov 2026";

export const pipeline: PipelineStage[] = [
  {
    title: "PDF extract",
    detail: "PyMuPDF first, Tesseract Amharic when a page has no usable text.",
    status: "done",
  },
  {
    title: "Chunk",
    detail: "Parent chunks and retrieval units are prepared for the six books.",
    status: "done",
  },
  {
    title: "BGE-M3 index",
    detail: "974 units from six books are in the local index, live since 22 Dec 2026.",
    status: "done",
  },
  {
    title: "Cited Gemini answers",
    detail: "Live answers use Gemini Flash and can only cite retrieved passages.",
    status: "done",
  },
  {
    title: "Hybrid search",
    detail: "Measured on the review set. It is not in the live path.",
    status: "measured",
  },
  {
    title: "Postgres",
    detail: "Not started. The index still lives on this computer.",
    status: "later",
  },
];

export const books = [
  { id: "yeniseha-hiywet", title: "የንስሐ ሕይወት", units: 483 },
  { id: "semaetinet-ayamlitachu", title: "ሰማዕትነት አያምልጣችሁ እና ሌሎች", units: 278 },
  { id: "10commandments", title: "አሠርቱ ትእዛዛት", units: 182 },
  { id: "tselot-slides", title: "ጸሎት", units: 16 },
  { id: "halewotegziabher", title: "ህላዌ እግዚአብሔር", units: 9 },
  { id: "meron", title: "ምስጢረ ሜሮን", units: 6 },
];

export const score = {
  fullMatch: 14,
  scored: 18,
  meron: "5/5",
  halewotegziabher: "4/4",
  commandments: "2 full, 3 incomplete, 1 retrieval miss",
  outOfScope: "3 of 3 scored out-of-scope questions abstained",
  rateLimited: "2 questions hit the free-tier limit and are not counted as misses",
};

export const samples = [
  { label: "Meron", question: "ሜሮን ምንድን ነዉ?" },
  {
    label: "Name of God",
    question: "«አግዚአብሔር» የሚለው ስም ትርጉሙ ምንድን ነው?",
  },
  { label: "Second commandment", question: "ሁለተኛው ትእዛዝ ምን ይላል?" },
];
