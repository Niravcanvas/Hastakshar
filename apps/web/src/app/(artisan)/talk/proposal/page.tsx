import type { Metadata } from "next";
import { ProposalScreen } from "@/components/artisan/ProposalScreen";

export const metadata: Metadata = {
  title: "Proposal",
};

export default function TalkProposalPage() {
  return <ProposalScreen />;
}
