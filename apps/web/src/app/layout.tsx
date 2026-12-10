import type { Metadata, Viewport } from "next";
import {
  Google_Sans_Flex,
  Noto_Sans_Bengali,
  Noto_Sans_Devanagari,
  Noto_Sans_Tamil,
} from "next/font/google";
import { ServiceWorkerRegistrar } from "@/components/ServiceWorkerRegistrar";
import "./globals.css";

const latinFont = Google_Sans_Flex({
  subsets: ["latin"],
  weight: "variable",
  variable: "--font-latin",
  display: "swap",
  fallback: ["Inter", "system-ui", "sans-serif"],
});

const devanagariFont = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  weight: "variable",
  variable: "--font-devanagari",
  display: "swap",
});

const tamilFont = Noto_Sans_Tamil({
  subsets: ["tamil"],
  weight: "variable",
  variable: "--font-tamil",
  display: "swap",
});

const bengaliFont = Noto_Sans_Bengali({
  subsets: ["bengali"],
  weight: "variable",
  variable: "--font-bengali",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "hastakshar",
    template: "%s · hastakshar",
  },
  description: "The maker's signature, carried all the way to the buyer.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#ffffff",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${latinFont.variable} ${devanagariFont.variable} ${tamilFont.variable} ${bengaliFont.variable} h-full antialiased`}
    >
      <body className="min-h-dvh bg-neutral-canvas text-neutral-body font-sans flex flex-col">
        <ServiceWorkerRegistrar />
        {children}
      </body>
    </html>
  );
}
