import type { Metadata } from "next";
import { OrderDetailScreen } from "@/components/artisan/OrderDetailScreen";

export const metadata: Metadata = {
  title: "Order",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function OrderDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <OrderDetailScreen orderId={id} />;
}
