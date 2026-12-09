import type { ApprovalStatus } from "@/components/StatusPill";

export interface AdminMetric {
  value: string;
  label: string;
}

export interface AdminApprovalRow {
  id: string;
  time: string;
  artisan: string;
  proposal: string;
  termsHash: string;
  decision: ApprovalStatus;
  channel: string;
  utterance: string;
  utteranceLang: string;
}

export interface AgentTraceStep {
  id: "coordinator" | "stt" | "mol" | "truth-lock" | "tts";
  agent: string;
  shortLabel: string;
  ms: number;
}

export const ADMIN_METRICS: AdminMetric[] = [
  {
    value: "128 / 128",
    label: "Proposals approved before execution",
  },
  {
    value: "0",
    label: "Actions executed without a matching haan",
  },
  {
    value: "3",
    label: "Below-floor quotes blocked",
  },
  {
    value: "1.8 s",
    label: "Median time to reply",
  },
];

export const ADMIN_APPROVALS: AdminApprovalRow[] = [
  {
    id: "apr-101",
    time: "10:42",
    artisan: "Lakshmi",
    proposal: "Price ₹2,600 · ikat dupatta",
    termsHash: "#9f3c1a",
    decision: "haan",
    channel: "Voice · PWA",
    utterance: "అవును, ₹2,600 సరైనదే",
    utteranceLang: "te",
  },
  {
    id: "apr-102",
    time: "10:44",
    artisan: "Lakshmi",
    proposal: "Price ₹2,800 · ikat dupatta",
    termsHash: "#a71e02",
    decision: "na",
    channel: "Voice · PWA",
    utterance: "వద్దు, మునుపటి ధర ఉంచండి",
    utteranceLang: "te",
  },
  {
    id: "apr-103",
    time: "10:44",
    artisan: "Lakshmi",
    proposal: "Price ₹2,800 (new terms)",
    termsHash: "#b83d90",
    decision: "haan",
    channel: "Haan button",
    utterance: "సరే, ఈ నిబంధనలు అంగీకారం",
    utteranceLang: "te",
  },
  {
    id: "apr-104",
    time: "11:05",
    artisan: "Rina",
    proposal: "Publish · kantha stole",
    termsHash: "#c0aa17",
    decision: "haan",
    channel: "Voice · WhatsApp",
    utterance: "হ্যাঁ, প্রকাশ করুন",
    utteranceLang: "bn",
  },
  {
    id: "apr-105",
    time: "11:20",
    artisan: "Rina",
    proposal: "Counter-offer · 12 pcs, 20 days",
    termsHash: "#d14e6b",
    decision: "waiting",
    channel: "WhatsApp",
    utterance: "অপেক্ষায় আছে",
    utteranceLang: "bn",
  },
  {
    id: "apr-106",
    time: "11:31",
    artisan: "Abdul",
    proposal: "Price ₹9,400 · jamdani saree",
    termsHash: "#e5a113",
    decision: "haan",
    channel: "Voice · PWA",
    utterance: "হ্যাঁ, ঠিক আছে",
    utteranceLang: "bn",
  },
];

export const AGENT_TRACE_STEPS: AgentTraceStep[] = [
  {
    id: "coordinator",
    agent: "Coordinator",
    shortLabel: "Intent & state route",
    ms: 40,
  },
  {
    id: "stt",
    agent: "STT · Sarvam",
    shortLabel: "Speech transcript",
    ms: 620,
  },
  {
    id: "mol",
    agent: "Mol",
    shortLabel: "Floor & market band",
    ms: 310,
  },
  {
    id: "truth-lock",
    agent: "Truth-Lock",
    shortLabel: "Evidence verification",
    ms: 90,
  },
  {
    id: "tts",
    agent: "TTS",
    shortLabel: "Voice reply audio",
    ms: 480,
  },
];

export interface DemoArtisanSummary {
  id: string;
  name: string;
  cluster: string;
  craft: string;
  language: string;
  approvedCount: number;
}

export const DEMO_ARTISANS: DemoArtisanSummary[] = [
  {
    id: "lakshmi",
    name: "Lakshmi",
    cluster: "Pochampally, Telangana",
    craft: "Ikat",
    language: "Telugu",
    approvedCount: 42,
  },
  {
    id: "rina",
    name: "Rina",
    cluster: "Birbhum, West Bengal",
    craft: "Kantha",
    language: "Bengali",
    approvedCount: 31,
  },
  {
    id: "abdul",
    name: "Abdul",
    cluster: "Dhaka-Tangail",
    craft: "Jamdani",
    language: "Bengali",
    approvedCount: 28,
  },
  {
    id: "hema",
    name: "Hema",
    cluster: "Kutch, Gujarat",
    craft: "Bandhani",
    language: "Gujarati",
    approvedCount: 15,
  },
  {
    id: "narsimha",
    name: "Narsimha",
    cluster: "Pochampally, Telangana",
    craft: "Ikat",
    language: "Telugu",
    approvedCount: 7,
  },
  {
    id: "mahesh",
    name: "Mahesh",
    cluster: "Patan, Gujarat",
    craft: "Patola",
    language: "Gujarati",
    approvedCount: 5,
  },
];
