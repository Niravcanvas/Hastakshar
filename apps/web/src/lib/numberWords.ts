type TokenKind =
  | "ZERO"
  | "UNIT"
  | "COMPOUND"
  | "TENS"
  | "HUNDRED"
  | "HUNDRED_SUFFIX"
  | "HUNDRED_MULTIPLE"
  | "CONJ";

interface NumberToken {
  kind: TokenKind;
  value: number;
}

const ZERO_WORDS = [
  // English & romanized Hindi
  "zero",
  "shunya",
  // Hindi / Marathi (Devanagari)
  "शून्य",
  "जीरो",
  // Bengali
  "শূন্য",
  // Tamil
  "பூஜ்ஜியம்",
  "சுழியம்",
  // Telugu
  "సున్నా",
  // Gujarati
  "શૂન્ય",
];

const UNIT_ENTRIES: ReadonlyArray<[string, number]> = [
  // English
  ["one", 1],
  ["two", 2],
  ["three", 3],
  ["four", 4],
  ["five", 5],
  ["six", 6],
  ["seven", 7],
  ["eight", 8],
  ["nine", 9],
  // Romanized Hindi ("do" handled conditionally when locale is not English)
  ["ek", 1],
  ["teen", 3],
  ["char", 4],
  ["chaar", 4],
  ["panch", 5],
  ["paanch", 5],
  ["chhe", 6],
  ["cheh", 6],
  ["saat", 7],
  ["aath", 8],
  ["nau", 9],
  // Hindi (Devanagari)
  ["एक", 1],
  ["दो", 2],
  ["तीन", 3],
  ["चार", 4],
  ["पांच", 5],
  ["पाँच", 5],
  ["छह", 6],
  ["छः", 6],
  ["छे", 6],
  ["सात", 7],
  ["आठ", 8],
  ["नौ", 9],
  // Marathi (Devanagari; shares एक, तीन, चार, सात, आठ)
  ["दोन", 2],
  ["पाच", 5],
  ["सहा", 6],
  ["नऊ", 9],
  // Bengali
  ["এক", 1],
  ["দুই", 2],
  ["তিন", 3],
  ["চার", 4],
  ["পাঁচ", 5],
  ["ছয়", 6],
  ["সাত", 7],
  ["আট", 8],
  ["নয়", 9],
  // Tamil
  ["ஒன்று", 1],
  ["ஒரு", 1],
  ["இரண்டு", 2],
  ["மூன்று", 3],
  ["நான்கு", 4],
  ["ஐந்து", 5],
  ["ஆறு", 6],
  ["ஏழு", 7],
  ["எட்டு", 8],
  ["ஒன்பது", 9],
  // Telugu
  ["ఒకటి", 1],
  ["ఒక", 1],
  ["రెండు", 2],
  ["మూడు", 3],
  ["నాలుగు", 4],
  ["ఐదు", 5],
  ["ఆరు", 6],
  ["ఏడు", 7],
  ["ఎనిమిది", 8],
  ["తొమ్మిది", 9],
  // Gujarati
  ["એક", 1],
  ["બે", 2],
  ["ત્રણ", 3],
  ["ચાર", 4],
  ["પાંચ", 5],
  ["છ", 6],
  ["સાત", 7],
  ["આઠ", 8],
  ["નવ", 9],
];

const TENS_ENTRIES: ReadonlyArray<[string, number]> = [
  // English
  ["twenty", 20],
  ["thirty", 30],
  ["forty", 40],
  ["fifty", 50],
  ["sixty", 60],
  ["seventy", 70],
  ["eighty", 80],
  ["ninety", 90],
  // Tamil compound tens prefixes (followed by 1..9)
  ["இருபத்தி", 20],
  ["முப்பத்தி", 30],
  ["நாற்பத்தி", 40],
  ["ஐம்பத்தி", 50],
  ["அறுபத்தி", 60],
  ["எழுபத்தி", 70],
  ["எண்பத்தி", 80],
  ["தொண்ணூற்றி", 90],
  // Telugu tens (can be standalone or followed by 1..9)
  ["ఇరవై", 20],
  ["ముప్పై", 30],
  ["నలభై", 40],
  ["యాభై", 50],
  ["అరవై", 60],
  ["డెబ్బై", 70],
  ["ఎనభై", 80],
  ["తొంభై", 90],
];

const COMPOUND_ENTRIES: ReadonlyArray<[string, number]> = [
  // English 10..19
  ["ten", 10],
  ["eleven", 11],
  ["twelve", 12],
  ["thirteen", 13],
  ["fourteen", 14],
  ["fifteen", 15],
  ["sixteen", 16],
  ["seventeen", 17],
  ["eighteen", 18],
  ["nineteen", 19],
  // Romanized Hindi 10..90 (non-compoundable tens + common teens/25)
  ["das", 10],
  ["gyarah", 11],
  ["barah", 12],
  ["terah", 13],
  ["chaudah", 14],
  ["pandrah", 15],
  ["solah", 16],
  ["satrah", 17],
  ["atharah", 18],
  ["unnis", 19],
  ["bees", 20],
  ["pachis", 25],
  ["pachchis", 25],
  ["tees", 30],
  ["chalis", 40],
  ["chaalis", 40],
  ["pachas", 50],
  ["pachaas", 50],
  ["saath", 60],
  ["sattar", 70],
  ["assi", 80],
  ["nabbe", 90],
  // Hindi (Devanagari) 10..90
  ["दस", 10],
  ["ग्यारह", 11],
  ["बारह", 12],
  ["तेरह", 13],
  ["चौदह", 14],
  ["पंद्रह", 15],
  ["पन्द्रह", 15],
  ["सोलह", 16],
  ["सत्रह", 17],
  ["अठारह", 18],
  ["अट्ठारह", 18],
  ["उन्नीस", 19],
  ["बीस", 20],
  ["पच्चीस", 25],
  ["तीस", 30],
  ["चालीस", 40],
  ["पचास", 50],
  ["साठ", 60],
  ["सत्तर", 70],
  ["अस्सी", 80],
  ["नब्बे", 90],
  // Marathi (Devanagari) 10..90
  ["दहा", 10],
  ["अकरा", 11],
  ["बारा", 12],
  ["तेरा", 13],
  ["चौदा", 14],
  ["पंधरा", 15],
  ["सोळा", 16],
  ["सतरा", 17],
  ["अठरा", 18],
  ["एकोणीस", 19],
  ["वीस", 20],
  ["पंचवीस", 25],
  ["चाळीस", 40],
  ["पन्नास", 50],
  ["ऐंशी", 80],
  ["नव्वद", 90],
  // Bengali 10..90
  ["দশ", 10],
  ["এগারো", 11],
  ["বারো", 12],
  ["তেরো", 13],
  ["চোদ্দ", 14],
  ["পনেরো", 15],
  ["ষোলো", 16],
  ["সতেরো", 17],
  ["আঠারো", 18],
  ["উনিশ", 19],
  ["বিশ", 20],
  ["কুড়ি", 20],
  ["পঁচিশ", 25],
  ["ত্রিশ", 30],
  ["চল্লিশ", 40],
  ["পঞ্চাশ", 50],
  ["ষাট", 60],
  ["সত্তর", 70],
  ["আশি", 80],
  ["নব্বই", 90],
  // Tamil 10..90 (standalone forms)
  ["பத்து", 10],
  ["பதினொன்று", 11],
  ["பன்னிரண்டு", 12],
  ["பதிமூன்று", 13],
  ["பதிநான்கு", 14],
  ["பதினைந்து", 15],
  ["பதினாறு", 16],
  ["பதினேழு", 17],
  ["பதினெட்டு", 18],
  ["பத்தொன்பது", 19],
  ["இருபது", 20],
  ["முப்பது", 30],
  ["நாற்பது", 40],
  ["ஐம்பது", 50],
  ["அறுபது", 60],
  ["எழுபது", 70],
  ["எண்பது", 80],
  ["தொண்ணூறு", 90],
  // Telugu 10..19
  ["పది", 10],
  ["పదకొండు", 11],
  ["పన్నెండు", 12],
  ["పదమూడు", 13],
  ["పధ్నాలుగు", 14],
  ["పదిహేను", 15],
  ["పదహారు", 16],
  ["పదిహేడు", 17],
  ["పద్దెనిమిది", 18],
  ["పందొమ్మిది", 19],
  // Gujarati 10..90
  ["દસ", 10],
  ["અગિયાર", 11],
  ["બાર", 12],
  ["તેર", 13],
  ["ચૌદ", 14],
  ["પંદર", 15],
  ["સોળ", 16],
  ["સત્તર", 17],
  ["અઢાર", 18],
  ["ઓગણીસ", 19],
  ["વીસ", 20],
  ["પચીસ", 25],
  ["ત્રીસ", 30],
  ["ચાલીસ", 40],
  ["પચાસ", 50],
  ["સાઠ", 60],
  ["સિત્તેર", 70],
  ["એંસી", 80],
  ["નેવું", 90],
];

const HUNDRED_WORDS = [
  "hundred",
  "sau",
  "सौ",
  "शंभर",
  "एकशे",
  "একশো",
  "একশ",
  "শো",
  "நூறு",
  "நூற்றி",
  "వంద",
  "నూరు",
  "સો",
];

const HUNDRED_SUFFIX_WORDS = ["వందల"];

const HUNDRED_MULTIPLE_ENTRIES: ReadonlyArray<[string, number]> = [
  // Marathi
  ["दोनशे", 200],
  ["तीनशे", 300],
  ["चारशे", 400],
  ["पाचशे", 500],
  ["सहाशे", 600],
  ["सातशे", 700],
  ["आठशे", 800],
  ["नऊशे", 900],
  // Bengali
  ["দুশো", 200],
  ["তিনশো", 300],
  ["চারশো", 400],
  ["পাঁচশো", 500],
  ["ছশো", 600],
  ["সাতশো", 700],
  ["আটশো", 800],
  ["নশো", 900],
  // Tamil
  ["இருநூறு", 200],
  ["முந்நூறு", 300],
  ["நானூறு", 400],
  ["ஐந்நூறு", 500],
  ["அறுநூறு", 600],
  ["எழுநூறு", 700],
  ["எண்ணூறு", 800],
  ["தொள்ளாயிரம்", 900],
  // Gujarati
  ["બસો", 200],
  ["ત્રણસો", 300],
  ["ચારસો", 400],
  ["પાંચસો", 500],
  ["છસો", 600],
  ["સાતસો", 700],
  ["આઠસો", 800],
  ["નવસો", 900],
];

// Larger numbers, other time units and fractions change what the number means: ask instead.
const UNSUPPORTED_WORDS = new Set(
  [
  "thousand",
  "lakh",
  "hazar",
  "hazaar",
  "हज़ार",
  "हजार",
  "लाख",
  "হাজার",
  "ஆயிரம்",
  "వెయ్యి",
  "હજાર",
  "week",
  "weeks",
  "month",
  "months",
  "hafta",
  "hafte",
  "mahina",
  "mahine",
  "हफ्ता",
  "हफ्ते",
  "महीना",
  "महीने",
  "आठवडा",
  "आठवडे",
  "महिना",
  "महिने",
  "half",
  "dedh",
  "dhai",
  "sadhe",
  "डेढ़",
  "ढाई",
  "साढ़े",
  "साडे",
  "दीड",
  "अडीच",
].map((word) => word.normalize("NFC"))
);

const LEXICON = new Map<string, NumberToken>();
for (const word of ZERO_WORDS) {
  LEXICON.set(word, { kind: "ZERO", value: 0 });
}
for (const [word, value] of UNIT_ENTRIES) {
  LEXICON.set(word, { kind: "UNIT", value });
}
for (const [word, value] of TENS_ENTRIES) {
  LEXICON.set(word, { kind: "TENS", value });
}
for (const [word, value] of COMPOUND_ENTRIES) {
  LEXICON.set(word, { kind: "COMPOUND", value });
}
for (const word of HUNDRED_WORDS) {
  LEXICON.set(word, { kind: "HUNDRED", value: 100 });
}
for (const word of HUNDRED_SUFFIX_WORDS) {
  LEXICON.set(word, { kind: "HUNDRED_SUFFIX", value: 100 });
}
for (const [word, value] of HUNDRED_MULTIPLE_ENTRIES) {
  LEXICON.set(word, { kind: "HUNDRED_MULTIPLE", value });
}

const ENGLISH_DO_PREV = new Set([
  "i",
  "you",
  "we",
  "they",
  "what",
  "how",
  "why",
  "please",
  "to",
  "can",
  "will",
  "could",
  "would",
  "should",
  "let",
  "just",
]);
const ENGLISH_DO_NEXT = new Set([
  "not",
  "you",
  "we",
  "they",
  "it",
  "this",
  "that",
  "so",
  "have",
  "need",
  "want",
  "know",
  "think",
  "make",
  "work",
]);

function lookupWord(
  words: string[],
  index: number
): NumberToken | null {
  const word = words[index];
  if (word === "do") {
    const prev = index > 0 ? words[index - 1] : "";
    const next = index + 1 < words.length ? words[index + 1] : "";
    if (ENGLISH_DO_PREV.has(prev) || ENGLISH_DO_NEXT.has(next)) {
      return null;
    }
    return { kind: "UNIT", value: 2 };
  }
  return LEXICON.get(word) ?? null;
}

function parseSub100(tokens: NumberToken[]): number | null {
  if (tokens.length === 1) {
    const [t] = tokens;
    if (t.kind === "UNIT" || t.kind === "COMPOUND" || t.kind === "TENS") {
      return t.value;
    }
    return null;
  }
  if (tokens.length === 2) {
    const [first, second] = tokens;
    if (first.kind === "TENS" && second.kind === "UNIT") {
      return first.value + second.value;
    }
    return null;
  }
  return null;
}

function parseSpan(span: NumberToken[]): number | null {
  if (span.length === 0) return null;
  if (span.length === 1 && span[0].kind === "ZERO") {
    return 0;
  }

  let hundreds = 0;
  let restStart = 0;

  const first = span[0];
  const second = span[1];

  if (
    first.kind === "UNIT" &&
    second &&
    (second.kind === "HUNDRED" || second.kind === "HUNDRED_SUFFIX")
  ) {
    hundreds = first.value * 100;
    restStart = 2;
  } else if (first.kind === "HUNDRED") {
    hundreds = 100;
    restStart = 1;
  } else if (first.kind === "HUNDRED_MULTIPLE") {
    hundreds = first.value;
    restStart = 1;
  }

  if (restStart > 0) {
    let rest = span.slice(restStart);
    if (rest.length === 0) return hundreds;
    if (rest[0].kind === "CONJ") {
      rest = rest.slice(1);
      if (rest.length === 0) return null;
    }
    const sub = parseSub100(rest);
    return sub === null ? null : hundreds + sub;
  }

  return parseSub100(span);
}

function isHundredLike(token: NumberToken | undefined): boolean {
  return (
    token !== undefined &&
    (token.kind === "HUNDRED" ||
      token.kind === "HUNDRED_SUFFIX" ||
      token.kind === "HUNDRED_MULTIPLE")
  );
}

function isSub100Start(token: NumberToken | null): boolean {
  return (
    token !== null &&
    (token.kind === "UNIT" || token.kind === "COMPOUND" || token.kind === "TENS")
  );
}

/**
 * Strictly parses a single spoken number from 0 to 999 in English, Hindi (native + common romanized),
 * Marathi, Bengali, Tamil, Telugu, or Gujarati.
 * Returns null if no number is found, if multiple numbers appear, or if the phrase is ambiguous.
 */
export function parseSpokenNumber(raw: string): number | null {
  const cleaned = raw
    .trim()
    .toLowerCase()
    .replace(/[,.–—\-/।?!:;"'()]/g, " ");
  if (!cleaned) return null;

  const words = cleaned.split(/\s+/u).filter(Boolean);
  if (words.length === 0) return null;
  // NFC so that composed and decomposed spellings (such as ढ़) compare equal.
  if (words.some((word) => UNSUPPORTED_WORDS.has(word.normalize("NFC")))) return null;

  const spans: NumberToken[][] = [];
  let current: NumberToken[] = [];

  for (let i = 0; i < words.length; i++) {
    const word = words[i];
    if (
      word === "and" &&
      current.length > 0 &&
      isHundredLike(current[current.length - 1]) &&
      i + 1 < words.length &&
      isSub100Start(lookupWord(words, i + 1))
    ) {
      current.push({ kind: "CONJ", value: 0 });
      continue;
    }

    const token = lookupWord(words, i);
    if (token) {
      current.push(token);
    } else if (current.length > 0) {
      spans.push(current);
      current = [];
    }
  }
  if (current.length > 0) {
    spans.push(current);
  }

  if (spans.length !== 1) {
    return null;
  }

  return parseSpan(spans[0]);
}
