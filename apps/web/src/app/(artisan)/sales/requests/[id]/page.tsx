import type { Metadata } from "next";
import { InquiryDetailScreen } from "@/components/artisan/InquiryDetailScreen";

export const metadata: Metadata = {
  title: "Bulk order",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function InquiryDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <InquiryDetailScreen inquiryId={id} />;
}
