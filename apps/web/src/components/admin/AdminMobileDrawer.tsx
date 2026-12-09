"use client";

import { useRef, useState } from "react";
import { Menu, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { AdminNav } from "./AdminNav";

export function AdminMobileDrawer() {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  const openDrawer = () => {
    dialogRef.current?.showModal();
    setOpen(true);
  };

  const closeDrawer = () => {
    dialogRef.current?.close();
    setOpen(false);
  };

  return (
    <>
      <button
        type="button"
        onClick={openDrawer}
        aria-expanded={open}
        aria-controls="admin-mobile-drawer"
        className="inline-flex items-center gap-2 min-h-[48px] px-3 -ml-1 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
      >
        <Menu size={20} strokeWidth={1.75} aria-hidden="true" />
        <span>Menu</span>
      </button>

      <dialog
        ref={dialogRef}
        id="admin-mobile-drawer"
        aria-label="Admin navigation"
        onClose={() => setOpen(false)}
        onClick={(e) => {
          if (e.target === dialogRef.current) closeDrawer();
        }}
        className="m-0 p-0 h-full max-h-none w-72 max-w-[85vw] bg-neutral-canvas border-r border-neutral-line text-neutral-body backdrop:bg-neutral-ink/30"
      >
        <div className="flex flex-col h-full">
          <div className="px-5 py-4 border-b border-neutral-line flex items-center justify-between gap-2">
            <div>
              <div className="inline-flex items-center gap-2 font-semibold text-neutral-ink">
                <BrandMark size={20} />
                <span>hastakshar</span>
              </div>
              <div className="text-[13px] text-neutral-muted">Demo console</div>
            </div>
            <button
              type="button"
              onClick={closeDrawer}
              className="inline-flex items-center gap-1.5 min-h-[48px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
            >
              <X size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Close</span>
            </button>
          </div>
          <div className="flex-1 overflow-y-auto px-3 py-4">
            <AdminNav onNavigate={closeDrawer} />
          </div>
          <div className="border-t border-neutral-line px-5 py-4 text-[13px] text-neutral-muted">
            Demo data · static preview
          </div>
        </div>
      </dialog>
    </>
  );
}
