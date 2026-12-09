import type { ThreadName } from "@/components/CraftTag";

export type CraftName = "Ikat" | "Jamdani" | "Kantha" | "Bandhani" | "Patola";

export type ClusterFilter = "Pochampally" | "Birbhum" | "Kutch" | "Dhaka-Tangail";

export type PriceBucketId = "under-2000" | "2000-5000" | "over-5000";

export interface DemoProduct {
  id: string;
  title: string;
  craft: CraftName;
  thread: ThreadName;
  secondaryTag: { label: string; thread: ThreadName };
  makerName: string;
  clusterShort: string;
  clusterFull: string;
  priceInr: number;
  voiceHeadline: string;
  voiceSubtitle: string;
  pronounPossessive: "her" | "his";
  materialNote: string;
  evidenceClaims: string[];
  signatureKeyShort: string;
  approvalProposalRef: string;
}

export const DEMO_PRODUCTS: DemoProduct[] = [
  {
    id: "ikat-dupatta",
    title: "Ikat dupatta",
    craft: "Ikat",
    thread: "indigo",
    secondaryTag: { label: "handwoven", thread: "neem" },
    makerName: "Lakshmi",
    clusterShort: "Pochampally",
    clusterFull: "Pochampally, Telangana",
    priceInr: 2600,
    voiceHeadline: "Hear her in her own words",
    voiceSubtitle: "“I learned this pattern from my mother…” (sample subtitle)",
    pronounPossessive: "her",
    materialNote: "Hand-dyed cotton warp and weft · pit loom weave (demo metadata)",
    evidenceClaims: [
      "Double-ikat resist pattern observed in 3 maker photos",
      "Natural indigo and handloom weave confirmed in voice transcript",
      "Listing price ₹2,600 approved by Lakshmi before publishing",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#9f3c1a",
  },
  {
    id: "kantha-stole",
    title: "Kantha stole",
    craft: "Kantha",
    thread: "neem",
    secondaryTag: { label: "hand-stitched", thread: "indigo" },
    makerName: "Rina",
    clusterShort: "Birbhum",
    clusterFull: "Birbhum, West Bengal",
    priceInr: 3200,
    voiceHeadline: "Hear her in her own words",
    voiceSubtitle: "“Each running stitch follows the river motifs we draw freehand…” (sample subtitle)",
    pronounPossessive: "her",
    materialNote: "Hand-embroidered cotton stole · running stitch kantha (demo metadata)",
    evidenceClaims: [
      "Hand-stitched kantha border observed in close-up loom photo",
      "Stitch hours and fabric origin confirmed in voice note",
      "Publish proposal approved by Rina (#c0aa17)",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#c0aa17",
  },
  {
    id: "jamdani-saree",
    title: "Jamdani saree",
    craft: "Jamdani",
    thread: "turmeric",
    secondaryTag: { label: "handwoven", thread: "neem" },
    makerName: "Abdul",
    clusterShort: "Dhaka-Tangail",
    clusterFull: "Dhaka-Tangail",
    priceInr: 9400,
    voiceHeadline: "Hear his story in his own words",
    voiceSubtitle: "“Two weavers insert each extra weft motif by hand…” (sample subtitle)",
    pronounPossessive: "his",
    materialNote: "Fine handspun cotton jamdani · supplementary weft motifs (demo metadata)",
    evidenceClaims: [
      "Discontinuous supplementary weft verified in back-side weave photo",
      "Loom duration stated in Abdul's recorded interview",
      "Price ₹9,400 approved by Abdul (#e5a113)",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#e5a113",
  },
  {
    id: "bandhani-dupatta",
    title: "Bandhani dupatta",
    craft: "Bandhani",
    thread: "rose",
    secondaryTag: { label: "hand-tied", thread: "indigo" },
    makerName: "Hema",
    clusterShort: "Kutch",
    clusterFull: "Kutch, Gujarat",
    priceInr: 1950,
    voiceHeadline: "Hear her in her own words",
    voiceSubtitle: "“We tie every tiny knot with cotton thread before dyeing…” (sample subtitle)",
    pronounPossessive: "her",
    materialNote: "Hand-tied resist dots on soft modal cotton (demo metadata)",
    evidenceClaims: [
      "Irregular hand-tied resist rings verified across close-up photos",
      "Natural madder dye notes confirmed by Hema",
      "Price approved within cluster market band",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#4d2a81",
  },
  {
    id: "ikat-stole",
    title: "Ikat stole",
    craft: "Ikat",
    thread: "indigo",
    secondaryTag: { label: "handwoven", thread: "neem" },
    makerName: "Narsimha",
    clusterShort: "Pochampally",
    clusterFull: "Pochampally, Telangana",
    priceInr: 2100,
    voiceHeadline: "Hear his story in his own words",
    voiceSubtitle: "“We align the dyed warp threads carefully on the loom…” (sample subtitle)",
    pronounPossessive: "his",
    materialNote: "Single-ikat mercerised cotton stole · pit loom (demo metadata)",
    evidenceClaims: [
      "Feather-edge resist dye transition confirmed in detail photo",
      "Loom setup described in Narsimha's Telugu voice note",
      "Price approved above calculated cost floor",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#58b21f",
  },
  {
    id: "patola-scarf",
    title: "Patola scarf",
    craft: "Patola",
    thread: "lac",
    secondaryTag: { label: "handwoven", thread: "neem" },
    makerName: "Mahesh",
    clusterShort: "Patan",
    clusterFull: "Patan, Gujarat",
    priceInr: 6800,
    voiceHeadline: "Hear his story in his own words",
    voiceSubtitle: "“Both warp and weft are resist-dyed before weaving begins…” (sample subtitle)",
    pronounPossessive: "his",
    materialNote: "Double-ikat silk patola scarf · reversible weave (demo metadata)",
    evidenceClaims: [
      "Reversible double-ikat alignment verified in front and reverse photos",
      "Silk yarn weight confirmed in Mahesh's voice note",
      "Price approved above cluster floor",
    ],
    signatureKeyShort: "7c2e…",
    approvalProposalRef: "#81c409",
  },
];

export const CRAFT_FILTER_OPTIONS: CraftName[] = [
  "Ikat",
  "Jamdani",
  "Kantha",
  "Bandhani",
  "Patola",
];

export const CLUSTER_FILTER_OPTIONS: ClusterFilter[] = [
  "Pochampally",
  "Birbhum",
  "Kutch",
  "Dhaka-Tangail",
];

export const PRICE_FILTER_OPTIONS: {
  id: PriceBucketId;
  label: string;
  matches: (priceInr: number) => boolean;
}[] = [
  { id: "under-2000", label: "Under ₹2,000", matches: (p) => p < 2000 },
  { id: "2000-5000", label: "₹2,000 – ₹5,000", matches: (p) => p >= 2000 && p <= 5000 },
  { id: "over-5000", label: "Over ₹5,000", matches: (p) => p > 5000 },
];

export const MOBILE_CRAFT_CHIPS: {
  craft: CraftName;
  label: string;
  thread: ThreadName;
}[] = [
  { craft: "Ikat", label: "ikat", thread: "indigo" },
  { craft: "Jamdani", label: "jamdani", thread: "turmeric" },
  { craft: "Kantha", label: "kantha", thread: "neem" },
];

export function getDemoProduct(id: string): DemoProduct {
  if (id === "sample-ikat") {
    return DEMO_PRODUCTS[0];
  }
  return DEMO_PRODUCTS.find((item) => item.id === id) ?? DEMO_PRODUCTS[0];
}
