import type { Metadata } from "next";
import { ShopClient } from "@/components/store/ShopClient";

export const metadata: Metadata = {
  title: "Shop",
};

export default function ShopPage() {
  return <ShopClient />;
}
