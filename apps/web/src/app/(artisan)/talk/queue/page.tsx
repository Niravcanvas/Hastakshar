import type { Metadata } from "next";
import { TalkQueueScreen } from "@/components/artisan/TalkQueueScreen";

export const metadata: Metadata = {
  title: "Waiting to send",
};

export default function TalkQueuePage() {
  return <TalkQueueScreen />;
}
