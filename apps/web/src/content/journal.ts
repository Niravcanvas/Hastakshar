import { assetUrl } from "@/lib/assets";

export interface JournalEntry {
  slug: string;
  title: string;
  date: string;
  author: string;
  lead: string;
  image: string;
  imageAlt: string;
  paragraphs: readonly string[];
}

export const JOURNAL_ENTRIES: readonly JournalEntry[] = [
  {
    slug: "price-starts-at-your-cost",
    title: "Why the price starts at your cost",
    date: "10 December 2026",
    author: "Hastakshar team",
    lead: "Before asking what the market will pay, work out what the piece cost to make.",
    image: assetUrl("/photos/loom-still.jpg"),
    imageAlt: "Wooden handloom with patterned cloth in natural daylight",
    paragraphs: [
      "A price is usually quoted the other way round. A buyer names a figure, and the maker decides whether they can live with it. Days at the loom are rarely counted.",
      "Hastakshar adds up three things first: material, hours multiplied by an hourly wage, and overheads. That total is the cost floor. The sum is done by ordinary code, not by a language model, so the same inputs always give the same number.",
      "Only then does it look at comparable listings, and each comparable keeps its source and the date it was seen. If there are none for a craft, no market range is shown.",
      "For bulk requests the line is higher: the floor plus fifteen percent. A large order ties up looms for weeks, and a mistake costs more.",
    ],
  },
  {
    slug: "what-truth-lock-leaves-out",
    title: "What we leave off a listing",
    date: "10 December 2026",
    author: "Hastakshar team",
    lead: "A listing is only useful if the buyer can believe it.",
    image: assetUrl("/photos/dyed-yarn.jpg"),
    imageAlt: "Rows of brightly dyed yarn drying in the sun",
    paragraphs: [
      'Words like "natural dye" and "pure silk" sell. They are also easy to add. Hastakshar lists a detail only when it has something behind it: the maker\'s own words, a measurement, or a photo that shows it.',
      "If nothing supports a claim, it stays off the listing and the maker is asked. Photos are never generated or retouched to change how the cloth looks.",
      "This has limits. The system cannot test a fibre in a laboratory. It can only record who said what, and refuse to say more than that.",
    ],
  },
  {
    slug: "what-a-signed-card-proves",
    title: "What a signed story card proves, and what it does not",
    date: "10 December 2026",
    author: "Hastakshar team",
    lead: "Scan the card. Then read this.",
    image: assetUrl("/photos/woman-loom.jpg"),
    imageAlt: "Weaver seated at a wooden handloom",
    paragraphs: [
      "When a maker approves a listing, Hastakshar signs a record of it: the piece, the maker, the claims, fingerprints of the photos and the time of approval. The story page checks that signature each time it is opened.",
      "A good signature means the record came from Hastakshar and has not been changed since. If the check fails, the page says so.",
      "It does not mean the cloth was inspected. It is not a Geographical Indication mark, a Handloom Mark or any government certificate. It tells you what the maker told us, and that nobody altered it afterwards.",
    ],
  },
];

export function getJournalEntry(slug: string): JournalEntry | undefined {
  return JOURNAL_ENTRIES.find((entry) => entry.slug === slug);
}
