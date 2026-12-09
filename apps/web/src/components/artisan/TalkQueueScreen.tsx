"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, CircleAlert, Mic, Pencil } from "lucide-react";
import { Button } from "@/components/Button";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { formatTimeShort } from "@/lib/format";
import { listQueuedTurns, type QueuedTurn } from "@/lib/offline/turnQueue";

export function TalkQueueScreen() {
  const { strings, htmlLang, online, flushQueueNow, queueCount } = useArtisanSession();
  const [items, setItems] = useState<QueuedTurn[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadItems = useCallback(async () => {
    try {
      const queued = await listQueuedTurns();
      setItems(queued);
    } catch {
      setErrorMsg(strings.errorGeneric);
    } finally {
      setLoading(false);
    }
  }, [strings.errorGeneric]);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void loadItems();
    });
    return () => {
      active = false;
    };
  }, [loadItems, queueCount]);

  async function handleFlush() {
    if (sending || !online || items.length === 0) return;
    setErrorMsg(null);
    setSending(true);
    try {
      const result = await flushQueueNow();
      await loadItems();
      if (result.stoppedReason === "offline") {
        setErrorMsg(strings.noInternetTitle);
      } else if (result.stoppedReason === "retryable") {
        setErrorMsg(strings.errorGeneric);
      }
    } catch {
      setErrorMsg(strings.errorGeneric);
    } finally {
      setSending(false);
    }
  }

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/talk"
        backLabel={strings.back}
        title={strings.waitingToSendTitle}
      />

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : items.length === 0 ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5">
          <p className="text-base text-neutral-ink">{strings.waitingToSendEmpty}</p>
        </div>
      ) : (
        <div className="space-y-6">
          <ul className="divide-y divide-neutral-line border-b border-neutral-line">
            {items.map((item) => {
              const Icon =
                item.kind === "audio" ? Mic : item.kind === "text" ? Pencil : Check;
              const title =
                item.kind === "audio"
                  ? strings.voiceClipLabel
                  : item.kind === "text"
                    ? `${strings.textNoteShort} · ${item.text}`
                    : `${strings.answerLabel} · ${item.decision}`;

              return (
                <li
                  key={item.idempotencyKey}
                  className="py-4 flex items-center gap-3.5 min-h-[64px]"
                >
                  <Icon
                    size={20}
                    strokeWidth={1.75}
                    className="shrink-0 text-neutral-ink"
                    aria-hidden="true"
                  />
                  <div className="min-w-0 flex-1">
                    <p className="text-lg font-medium text-neutral-ink truncate">{title}</p>
                    <p className="text-sm text-neutral-muted tabular-nums">
                      {formatTimeShort(item.createdAt)} · {strings.savedAtLabel}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>

          {errorMsg ? (
            <div
              role="alert"
              className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
            >
              <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          ) : null}

          <Button
            type="button"
            variant="primary"
            fullWidth
            disabled={!online || sending || items.length === 0}
            onClick={() => void handleFlush()}
            className="min-h-[56px]"
          >
            {sending ? strings.sendingTurn : strings.sendNow}
          </Button>
        </div>
      )}
    </div>
  );
}
