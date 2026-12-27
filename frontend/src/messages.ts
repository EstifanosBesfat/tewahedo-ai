/** What the reader sees instead of an answer. Never name settings, models or codes here. */
export type Notice = { title: string; text: string };

const LIMIT: Notice = {
  title: "አሁን ብዙ ጥያቄዎች ቀርበዋል",
  text: "ከጥቂት ደቂቃዎች በኋላ እንደገና ይሞክሩ። ጥያቄዎ አልጠፋም፤ በሳጥኑ ውስጥ አለ።",
};
const PERSONAL_LIMIT: Notice = {
  title: "የዛሬ ጥያቄዎችዎ አልቀዋል",
  text: "ለአንድ ሰው በቀን የተፈቀደው የጥያቄ ብዛት ተሟልቷል። ነገ እንደገና መጠየቅ ይችላሉ።",
};
const DAILY_LIMIT: Notice = {
  title: "የዛሬው የጥያቄ መጠን ተሟልቷል",
  text: "ለሁሉም ተጠቃሚዎች ለዛሬ የተመደበው የጥያቄ መጠን አልቋል። ነገ እንደገና ይሞክሩ።",
};
const WRONG_CODE: Notice = {
  title: "ኮዱ ትክክል አይደለም",
  text: "የተላከልዎን ኮድ እንደገና አይተው ያስገቡ።",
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
  if (code !== undefined && code in BY_CODE) {
    return BY_CODE[code];
  }
  if (status === 429) {
    return LIMIT;
  }
  return status === 422 ? BAD_QUESTION : OUTAGE;
}

const BY_CODE: Record<string, Notice> = {
  rate_limit: LIMIT,
  personal_limit: PERSONAL_LIMIT,
  daily_limit: DAILY_LIMIT,
  wrong_code: WRONG_CODE,
};

const DECLINED: Record<string, Notice> = {
  missing_evidence: {
    title: "በመጽሐፎቻችን ውስጥ አልተገኘም",
    text:
      "እስካሁን ባስገባናቸው መጽሐፎች ውስጥ ለዚህ ጥያቄ መልስ አላገኘንም። ይህ ማለት ጥያቄው መልስ የለውም ማለት አይደለም፤ " +
      "ካህን ወይም የቤተ ክርስቲያን መምህር ይጠይቁ።",
  },
  contradictory_evidence: {
    title: "ምንጮቹ አንድ መልስ አይሰጡም",
    text: "መጽሐፎቹ በዚህ ጥያቄ ላይ ይለያያሉ። ከታች ያሉትን ምንጮች ራስዎ ያንብቡ።",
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
