import type { Metadata } from "next";
import { ApprovalsLogClient } from "@/components/admin/ApprovalsLogClient";

export const metadata: Metadata = {
  title: "Approvals log",
};

export default function ApprovalsLogPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <ApprovalsLogClient />
    </div>
  );
}
