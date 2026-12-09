"use client";

import { useId, useRef, useState } from "react";
import { Button } from "@/components/Button";

const OFFLINE_DB_NAME = "hastakshar-offline";

function deleteOfflineDatabase(): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !("indexedDB" in window)) {
      resolve();
      return;
    }
    try {
      const request = window.indexedDB.deleteDatabase(OFFLINE_DB_NAME);
      request.onsuccess = () => resolve();
      request.onerror = () => resolve();
      request.onblocked = () => resolve();
    } catch {
      resolve();
    }
  });
}

function clearPrefixedLocalStorage(): void {
  if (typeof window === "undefined") return;
  try {
    const keysToRemove: string[] = [];
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const key = window.localStorage.key(i);
      if (key && key.startsWith("hastakshar.")) {
        keysToRemove.push(key);
      }
    }
    for (const key of keysToRemove) {
      window.localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

export function CookieClearButton() {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descId = useId();
  const [clearing, setClearing] = useState(false);
  const [cleared, setCleared] = useState(false);

  function openConfirmDialog() {
    setCleared(false);
    dialogRef.current?.showModal();
  }

  function closeConfirmDialog() {
    dialogRef.current?.close();
  }

  async function handleConfirmClear() {
    setClearing(true);
    clearPrefixedLocalStorage();
    await deleteOfflineDatabase();
    setClearing(false);
    setCleared(true);
    dialogRef.current?.close();
  }

  return (
    <div className="space-y-4">
      <Button type="button" variant="secondary" onClick={openConfirmDialog}>
        Clear everything stored on this device
      </Button>

      {cleared && (
        <p role="status" className="text-sm text-neutral-body">
          All Hastakshar data stored on this device has been cleared.
        </p>
      )}

      <dialog
        ref={dialogRef}
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="m-auto w-[calc(100%-2.5rem)] max-w-md rounded border border-neutral-line bg-neutral-canvas p-6 text-neutral-body"
      >
        <div className="space-y-4">
          <h2 id={titleId} className="text-lg font-semibold text-neutral-ink">
            Clear everything stored on this device?
          </h2>
          <p id={descId} className="text-sm text-neutral-body leading-relaxed">
            You will be signed out and unsent recordings will be lost.
          </p>
          <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 pt-2">
            <Button
              type="button"
              variant="secondary"
              autoFocus
              onClick={closeConfirmDialog}
              disabled={clearing}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="primary"
              onClick={handleConfirmClear}
              disabled={clearing}
            >
              {clearing ? "Clearing..." : "Clear everything"}
            </Button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
