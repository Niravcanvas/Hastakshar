import type { Metadata } from "next";
import { AdminAgentTraceClient } from "@/components/admin/AdminAgentTraceClient";

export const metadata: Metadata = {
  title: "Agent trace",
};

export default function AdminAgentTracePage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminAgentTraceClient />
    </div>
  );
}
