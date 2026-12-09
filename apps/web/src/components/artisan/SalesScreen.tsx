"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { Check, CircleAlert, Handshake } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { formatRupees } from "@/lib/format";
import { cn } from "@/lib/utils";

type SalesTabKey = "orders" | "inquiries";

export interface SalesScreenProps {
  onAcceptOrder?: () => void;
  onHaan?: () => void;
  onNa?: () => void;
}

const ORDER_STEPS = [
  { label: "स्वीकार", done: true },
  { label: "भेजें", done: false },
  { label: "पहुँचा", done: false },
] as const;

export function SalesScreen({ onAcceptOrder, onHaan, onNa }: SalesScreenProps) {
  const [activeTab, setActiveTab] = useState<SalesTabKey>("orders");
  const ordersTabRef = useRef<HTMLButtonElement>(null);
  const inquiriesTabRef = useRef<HTMLButtonElement>(null);

  function selectAndFocusTab(tab: SalesTabKey) {
    setActiveTab(tab);
    if (tab === "orders") {
      ordersTabRef.current?.focus();
    } else {
      inquiriesTabRef.current?.focus();
    }
  }

  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      selectAndFocusTab(activeTab === "orders" ? "inquiries" : "orders");
    } else if (event.key === "Home") {
      event.preventDefault();
      selectAndFocusTab("orders");
    } else if (event.key === "End") {
      event.preventDefault();
      selectAndFocusTab("inquiries");
    }
  }

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="text-[13px] font-medium text-neutral-muted">Sales</span>
          <DemoDataPill />
        </div>
        <h1
          lang="hi"
          className="text-[28px] font-semibold text-neutral-ink leading-tight"
        >
          बिक्री
        </h1>
      </header>

      <div
        role="tablist"
        aria-label="बिक्री अनुभाग"
        className="flex items-stretch border-b border-neutral-line gap-6"
      >
        <button
          ref={ordersTabRef}
          id="sales-tab-orders"
          type="button"
          role="tab"
          aria-selected={activeTab === "orders"}
          tabIndex={activeTab === "orders" ? 0 : -1}
          onClick={() => setActiveTab("orders")}
          onKeyDown={handleTabKeyDown}
          className={cn(
            "relative min-h-[48px] px-1 py-2.5 inline-flex items-center gap-2 text-base font-medium transition-colors",
            activeTab === "orders"
              ? "text-neutral-ink after:content-[''] after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-neutral-ink"
              : "text-neutral-muted hover:text-neutral-ink"
          )}
        >
          <span lang="hi">ऑर्डर</span>
        </button>

        <button
          ref={inquiriesTabRef}
          id="sales-tab-inquiries"
          type="button"
          role="tab"
          aria-selected={activeTab === "inquiries"}
          tabIndex={activeTab === "inquiries" ? 0 : -1}
          onClick={() => setActiveTab("inquiries")}
          onKeyDown={handleTabKeyDown}
          className={cn(
            "relative min-h-[48px] px-1 py-2.5 inline-flex items-center gap-2 text-base font-medium transition-colors",
            activeTab === "inquiries"
              ? "text-neutral-ink after:content-[''] after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-neutral-ink"
              : "text-neutral-muted hover:text-neutral-ink"
          )}
        >
          <span lang="hi">थोक पूछताछ</span>
          <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-neutral-ink text-neutral-canvas text-xs font-semibold tabular-nums">
            1
          </span>
        </button>
      </div>

      <div
        role="tabpanel"
        aria-labelledby="sales-tab-orders"
        hidden={activeTab !== "orders"}
      >
        <section
          aria-label="Order"
          className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
        >
          <div className="flex items-baseline justify-between gap-3">
            <h2
              lang="hi"
              className="text-xl font-semibold text-neutral-ink leading-snug"
            >
              इकत दुपट्टा
            </h2>
            <span className="text-xl font-semibold text-neutral-ink tabular-nums shrink-0">
              {formatRupees(2600)}
            </span>
          </div>

          <p lang="hi" className="text-lg text-neutral-body">
            ख़रीदार: मीरा, पुणे · UPI (टेस्ट)
          </p>

          <div className="border-t border-neutral-line pt-4">
            <ol aria-label="ऑर्डर के चरण" className="grid grid-cols-3 gap-2">
              {ORDER_STEPS.map((step, index) => (
                <li
                  key={step.label}
                  className="flex flex-col items-center text-center gap-1.5"
                >
                  <div className="flex items-center w-full">
                    <div
                      className={cn(
                        "h-px flex-1",
                        index === 0 ? "bg-transparent" : "bg-neutral-line"
                      )}
                      aria-hidden="true"
                    />
                    <span
                      className={cn(
                        "w-6 h-6 rounded-full inline-flex items-center justify-center shrink-0",
                        step.done
                          ? "bg-neutral-ink text-neutral-canvas"
                          : "border border-neutral-line-strong bg-neutral-canvas"
                      )}
                      aria-hidden="true"
                    >
                      {step.done ? <Check size={14} strokeWidth={2.25} /> : null}
                    </span>
                    <div
                      className={cn(
                        "h-px flex-1",
                        index === ORDER_STEPS.length - 1
                          ? "bg-transparent"
                          : "bg-neutral-line"
                      )}
                      aria-hidden="true"
                    />
                  </div>
                  <span
                    lang="hi"
                    className={cn(
                      "text-sm",
                      step.done
                        ? "font-medium text-neutral-ink"
                        : "text-neutral-muted"
                    )}
                  >
                    {step.label}
                    {step.done ? (
                      <span className="visually-hidden"> (completed)</span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ol>
          </div>

          <div className="pt-1 border-t border-neutral-line">
            <Button variant="primary" fullWidth onClick={onAcceptOrder} className="mt-3">
              <Check size={20} strokeWidth={1.75} aria-hidden="true" />
              <span lang="hi">ऑर्डर स्वीकार करें</span>
            </Button>
          </div>
        </section>
      </div>

      <div
        role="tabpanel"
        aria-labelledby="sales-tab-inquiries"
        hidden={activeTab !== "inquiries"}
      >
        <section
          aria-label="Bulk inquiry"
          className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
        >
          <div className="inline-flex items-center gap-2 text-sm font-medium text-neutral-muted">
            <Handshake size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>
              Saudā · <span lang="hi">थोक पूछताछ</span>
            </span>
          </div>

          <h2
            lang="hi"
            className="text-lg font-medium text-neutral-ink leading-snug"
          >
            बुटीक: 40 दुपट्टे, 15 दिन में, ₹1,200 प्रति
          </h2>

          <div className="flex items-start gap-2.5 p-3 rounded border border-neutral-line bg-neutral-canvas text-lg text-neutral-body">
            <CircleAlert
              size={20}
              strokeWidth={1.75}
              className="shrink-0 mt-0.5 text-neutral-ink"
              aria-hidden="true"
            />
            <p lang="hi">
              आपकी क्षमता: 15 दिन में 8 टुकड़े। ₹1,200 आपकी सीमा (₹1,450 × 1.15) से
              कम है।
            </p>
          </div>

          <div className="p-4 rounded border border-neutral-line bg-neutral-surface">
            <p
              lang="hi"
              className="text-lg font-medium text-neutral-ink tabular-nums"
            >
              जवाबी प्रस्ताव · 12 टुकड़े · 20 दिन · ₹1,650
            </p>
          </div>

          <HaanNaButtons
            lang="hi"
            onHaan={onHaan}
            onNa={onNa}
            labels={{
              haan: "हाँ",
              haanSub: "haan",
              na: "ना",
              naSub: "na",
            }}
            className="[&>button]:min-h-[56px]"
          />
        </section>
      </div>
    </div>
  );
}
