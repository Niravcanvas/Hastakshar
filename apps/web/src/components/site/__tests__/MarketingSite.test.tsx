// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CookieClearButton } from "@/components/site/CookieClearButton";
import { NewsletterSection } from "@/components/site/NewsletterSection";
import { JOURNAL_ENTRIES, getJournalEntry } from "@/content/journal";

describe("Marketing site components", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("validates email and shows the exact prototype message on newsletter submit", () => {
    render(<NewsletterSection />);

    const input = screen.getByLabelText("Email address");
    const submit = screen.getByRole("button", { name: "Subscribe" });

    fireEvent.change(input, { target: { value: "not-an-email" } });
    fireEvent.click(submit);
    expect(screen.getByRole("alert").textContent).toContain("Enter a valid email address.");

    fireEvent.change(input, { target: { value: "weaver@example.com" } });
    fireEvent.click(submit);
    expect(screen.getByRole("status").textContent).toBe(
      "The newsletter is not open yet. Your address was not saved."
    );
  });

  describe("CookieClearButton", () => {
    beforeEach(() => {
      HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
        this.setAttribute("open", "");
      });
      HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
        this.removeAttribute("open");
      });
    });

    it("opens confirmation dialog and clears hastakshar.* localStorage keys and IndexedDB", async () => {
      window.localStorage.setItem("hastakshar.session", "token-123");
      window.localStorage.setItem("hastakshar.locale", "hi-IN");
      window.localStorage.setItem("unrelated.key", "keep");

      const deleteSpy = vi.fn(() => {
        const req = {
          onsuccess: null as null | (() => void),
          onerror: null as null | (() => void),
          onblocked: null as null | (() => void),
        };
        queueMicrotask(() => req.onsuccess?.());
        return req as unknown as IDBOpenDBRequest;
      });
      Object.defineProperty(window, "indexedDB", {
        value: { deleteDatabase: deleteSpy },
        configurable: true,
      });

      render(<CookieClearButton />);

      fireEvent.click(
        screen.getByRole("button", { name: "Clear everything stored on this device" })
      );

      expect(
        screen.getByText("You will be signed out and unsent recordings will be lost.")
      ).toBeTruthy();

      fireEvent.click(screen.getByRole("button", { name: "Clear everything" }));

      await waitFor(() => {
        expect(deleteSpy).toHaveBeenCalledWith("hastakshar-offline");
      });
      expect(window.localStorage.getItem("hastakshar.session")).toBeNull();
      expect(window.localStorage.getItem("hastakshar.locale")).toBeNull();
      expect(window.localStorage.getItem("unrelated.key")).toBe("keep");
      expect(screen.getByRole("status").textContent).toContain("cleared");
    });
  });

  it("exposes the three journal entries and returns undefined for unknown slugs", () => {
    expect(JOURNAL_ENTRIES).toHaveLength(3);
    expect(getJournalEntry("price-starts-at-your-cost")?.title).toBe(
      "Why the price starts at your cost"
    );
    expect(getJournalEntry("unknown-slug")).toBeUndefined();
  });
});
