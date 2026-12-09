"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { BrandMark } from "./BrandMark";

const BUYER_NAV = [
  { href: "/shop", label: "Shop" },
  { href: "/inquiry", label: "Bulk inquiry" },
  { href: "/story/sample-ikat", label: "Story sample" },
  { href: "/talk", label: "Artisan app" },
  { href: "/admin", label: "Admin" },
] as const;

export function StoreHeader() {
  const pathname = usePathname();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  const openMenu = () => {
    dialogRef.current?.showModal();
    setOpen(true);
  };

  const closeMenu = () => {
    dialogRef.current?.close();
    setOpen(false);
  };

  return (
    <header className="sticky top-0 z-30 bg-neutral-canvas border-b border-neutral-line pt-safe">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 min-h-[64px] flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={openMenu}
            aria-expanded={open}
            aria-controls="buyer-mobile-menu"
            className="md:hidden inline-flex items-center gap-2 min-h-[48px] px-3 -ml-2 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
          >
            <Menu size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>Menu</span>
          </button>

          <Link
            href="/shop"
            className="inline-flex items-center gap-2.5 min-h-[48px] px-1 text-neutral-ink font-semibold text-lg tracking-tight"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>
        </div>

        <nav aria-label="Primary" className="hidden md:flex items-center gap-2">
          {BUYER_NAV.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "inline-flex items-center min-h-[48px] px-3.5 rounded text-sm font-medium transition-colors",
                  active
                    ? "bg-neutral-ink text-neutral-canvas"
                    : "text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <dialog
        ref={dialogRef}
        id="buyer-mobile-menu"
        aria-label="Store navigation"
        onClose={() => setOpen(false)}
        onClick={(e) => {
          if (e.target === dialogRef.current) closeMenu();
        }}
        className="m-0 p-0 h-full max-h-none w-72 max-w-[85vw] bg-neutral-canvas border-r border-neutral-line text-neutral-body backdrop:bg-neutral-ink/30"
      >
        <div className="flex flex-col h-full">
          <div className="px-5 py-4 border-b border-neutral-line flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2 font-semibold text-neutral-ink">
              <BrandMark size={20} />
              <span>hastakshar</span>
            </span>
            <button
              type="button"
              onClick={closeMenu}
              className="inline-flex items-center gap-1.5 min-h-[48px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
            >
              <X size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Close</span>
            </button>
          </div>
          <nav aria-label="Mobile storefront" className="flex-1 p-3 space-y-1">
            {BUYER_NAV.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={closeMenu}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex items-center min-h-[48px] px-3 rounded text-base font-medium transition-colors",
                    active
                      ? "bg-neutral-ink text-neutral-canvas"
                      : "text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </dialog>
    </header>
  );
}
