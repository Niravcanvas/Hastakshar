import { describe, expect, it, vi } from "vitest";
import { ApiError, type TurnResponse } from "@/lib/api";
import {
  clearTurnQueue,
  enqueueTurn,
  flushTurnQueue,
  getQueueCount,
  listQueuedTurns,
  subscribeQueueCount,
} from "@/lib/offline/turnQueue";

function makeTurnResponse(turnId: string): TurnResponse {
  return {
    turn_id: turnId,
    transcript: null,
    reply: {
      text_native: `Reply ${turnId}`,
      text_en: `Reply ${turnId}`,
      audio_url: null,
      lang: "hi-IN",
    },
    proposal: null,
    piece: null,
    needs: null,
    degraded: [],
  };
}

describe("IndexedDB offline turn queue", () => {
  it("enqueues turns in FIFO order, reports live count, and flushes in order with persisted idempotency keys", async () => {
    await clearTurnQueue();
    const counts: number[] = [];
    const unsubscribe = subscribeQueueCount((c) => counts.push(c));

    const t1 = await enqueueTurn({
      kind: "text",
      text: "first turn",
      idempotencyKey: "idem-1",
    });
    const t2 = await enqueueTurn({
      kind: "audio",
      audio: new Blob(["opus-bytes"], { type: "audio/webm;codecs=opus" }),
      pieceId: "piece-9",
      lang: "mr-IN",
      idempotencyKey: "idem-2",
    });
    const t3 = await enqueueTurn({
      kind: "button",
      proposalId: "prop-7",
      decision: "HAAN",
      idempotencyKey: "idem-3",
    });

    expect(t1.seq).toBeLessThan(t2.seq!);
    expect(t2.seq).toBeLessThan(t3.seq!);
    expect(await getQueueCount()).toBe(3);

    const queued = await listQueuedTurns();
    expect(queued.map((q) => q.idempotencyKey)).toEqual(["idem-1", "idem-2", "idem-3"]);

    const sentKeys: string[] = [];
    const sender = vi
      .fn()
      .mockImplementationOnce(async (item) => {
        sentKeys.push(item.idempotencyKey);
        return makeTurnResponse("turn-1");
      })
      .mockImplementationOnce(async (item) => {
        sentKeys.push(item.idempotencyKey);
        throw new ApiError("Offline", 0, "network_error");
      });

    const firstFlush = await flushTurnQueue(sender);
    expect(firstFlush).toEqual({
      sent: 1,
      remaining: 2,
      stoppedReason: "retryable",
    });
    expect(sentKeys).toEqual(["idem-1", "idem-2"]);

    const remainingAfterPartial = await listQueuedTurns();
    expect(remainingAfterPartial.map((q) => q.idempotencyKey)).toEqual(["idem-2", "idem-3"]);

    const resumeKeys: string[] = [];
    const secondFlush = await flushTurnQueue(async (item) => {
      resumeKeys.push(item.idempotencyKey);
      return makeTurnResponse(`turn-${item.idempotencyKey}`);
    });

    expect(secondFlush).toEqual({ sent: 2, remaining: 0 });
    expect(resumeKeys).toEqual(["idem-2", "idem-3"]);
    expect(await getQueueCount()).toBe(0);
    expect(counts[counts.length - 1]).toBe(0);

    unsubscribe();
  });
});
