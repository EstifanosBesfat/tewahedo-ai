/** What the reader sees instead of an answer. Never name settings, models or codes here. */
export type Notice = { title: string; text: string };

const LIMIT: Notice = {
  title: "አሁን ብዙ ጥያቄዎች ቀርበዋል",
  text: "ከጥቂት ደቂቃዎች በኋላ እንደገና ይሞክሩ። ጥያቄዎ አልጠፋም፤ በሳጥኑ ውስጥ አለ።",
};
const OUTAGE: Notice = {
  title: "አገልግሎቱ ለጊዜው አይሠራም",
  text: "ችግሩ ከእርስዎ አይደለም። ቆየት ብለው እንደገና ይሞክሩ።",
};
const NO_CONNECTION: Notice = {
  title: "ከአገልግሎቱ ጋር መገናኘት አልተቻለም",
  text: "የኢንተርኔት ግንኙነትዎን ያረጋግጡና እንደገና ይሞክሩ።",
};
const BAD_QUESTION: Notice = {
  title: "ጥያቄው ሊነበብ አልቻለም",
  text: "ጥያቄዎን ከ500 ፊደላት ባልበለጠ ይጻፉ።",
};

/** ``status`` is null when no reply came back at all. */
export function errorNotice(status: number | null, code?: string): Notice {
  if (status === null) {
    return NO_CONNECTION;
  }
  if (status === 429 || code === "rate_limit") {
    return LIMIT;
  }
  return status === 422 ? BAD_QUESTION : OUTAGE;
}

const DECLINED: Record<string, Notice> = {
  missing_evidence: {
    title: "በመጽሐፎቻችን ውስጥ አልተገኘም",
    text:
      "እስካሁን ባስገባናቸው መጽሐፎች ውስጥ ለዚህ ጥያቄ መልስ አላገኘንም። ይህ ማለት ጥያቄው መልስ የለውም ማለት አይደለም፤ " +
      "ካህን ወይም የቤተ ክርስቲያን መምህር ይጠይቁ።",
  },
  contradictory_evidence: {
    title: "ምንጮቹ አንድ መልስ አይሰጡም",
    text: "መጽሐፎቹ በዚህ ጥያቄ ላይ ይለያያሉ። ከታች ያሉትን ምንጮች ራስዎ ያንብቡ፤ ካህንም ይጠይቁ።",
  },
};
const UNPROVEN: Notice = {
  title: "የተረጋገጠ መልስ አላገኘንም",
  text: "የተዘጋጀው መልስ ከመጽሐፉ ቃል ጋር ስላልተመሳከረ አላሳየነውም። ጥያቄውን በሌላ አገላለጽ ይሞክሩ።",
};

/** The message for a declined question, or null when there is an answer to show. */
export function declinedNotice(code: string): Notice | null {
  return code === "none" ? null : (DECLINED[code] ?? UNPROVEN);
}
