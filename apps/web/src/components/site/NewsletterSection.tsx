"use client";

import { useId, useState, type FormEvent } from "react";
import { Button } from "@/components/Button";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function NewsletterSection() {
  const inputId = useId();
  const feedbackId = useId();
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<"idle" | "error" | "submitted">("idle");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = email.trim();
    if (!trimmed || !EMAIL_PATTERN.test(trimmed)) {
      setStatus("error");
      return;
    }
    setStatus("submitted");
  }

  return (
    <section
      aria-labelledby="newsletter-heading"
      className="border-t border-neutral-line bg-neutral-canvas py-14 lg:py-20"
    >
      <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
        <div className="lg:col-span-5 space-y-2">
          <h2
            id="newsletter-heading"
            className="text-[28px] sm:text-[32px] font-semibold text-neutral-ink leading-tight tracking-tight"
          >
            Notes from the loom
          </h2>
          <p className="text-base text-neutral-body">New journal entries, by email. Not often.</p>
        </div>

        <form onSubmit={handleSubmit} noValidate className="lg:col-span-7 space-y-3">
          <label
            htmlFor={inputId}
            className="block text-[13px] font-medium text-neutral-body"
          >
            Email address
          </label>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              id={inputId}
              name="email"
              type="email"
              autoComplete="email"
              inputMode="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (status !== "idle") setStatus("idle");
              }}
              aria-invalid={status === "error" ? true : undefined}
              aria-describedby={status !== "idle" ? feedbackId : undefined}
              className="flex-1 min-h-[48px] rounded border border-neutral-line-strong bg-neutral-canvas px-4 text-base text-neutral-ink placeholder:text-neutral-muted"
            />
            <Button type="submit" variant="primary" className="sm:w-auto w-full shrink-0">
              Subscribe
            </Button>
          </div>

          {status === "error" && (
            <p id={feedbackId} role="alert" className="text-sm text-status-na">
              Enter a valid email address.
            </p>
          )}
          {status === "submitted" && (
            <p id={feedbackId} role="status" className="text-sm text-neutral-body">
              The newsletter is not open yet. Your address was not saved.
            </p>
          )}
        </form>
      </div>
    </section>
  );
}
