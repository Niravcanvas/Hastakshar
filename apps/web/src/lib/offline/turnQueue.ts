import { openDB, type IDBPDatabase } from "idb";
import {
  ApiError,
  createIdempotencyKey,
  postAudioTurn,
  postButtonDecision,
  postTextTurn,
  type TurnResponse,
} from "@/lib/api";

const DB_NAME = "hastakshar-offline";
const DB_VERSION = 1;
const STORE_NAME = "turn_queue";

export interface QueuedAudioTurn {
  seq?: number;
  idempotencyKey: string;
  kind: "audio";
  audioBytes: ArrayBuffer;
  audioMimeType: string;
  pieceId?: string;
  lang?: string;
  createdAt: string;
}

export interface QueuedTextTurn {
  seq?: number;
  idempotencyKey: string;
  kind: "text";
  text: string;
  pieceId?: string;
  lang?: string;
  createdAt: string;
}

export interface QueuedButtonTurn {
  seq?: number;
  idempotencyKey: string;
  kind: "button";
  proposalId: string;
  decision: "HAAN" | "NA";
  createdAt: string;
}

export type QueuedTurn = QueuedAudioTurn | QueuedTextTurn | QueuedButtonTurn;

export type EnqueueTurnInput =
  | {
      kind: "audio";
      audio: Blob;
      pieceId?: string;
      lang?: string;
      idempotencyKey?: string;
    }
  | {
      kind: "text";
      text: string;
      pieceId?: string;
      lang?: string;
      idempotencyKey?: string;
    }
  | {
      kind: "button";
      proposalId: string;
      decision: "HAAN" | "NA";
      idempotencyKey?: string;
    };

export type TurnSender = (item: QueuedTurn) => Promise<TurnResponse>;

export interface FlushCallbacks {
  onItemSent?: (item: QueuedTurn, response: TurnResponse) => void;
  onItemError?: (item: QueuedTurn, error: unknown) => void;
}

export interface FlushResult {
  sent: number;
  remaining: number;
  stoppedReason?: "offline" | "auth" | "retryable";
}

type QueueListener = (count: number) => void;

const listeners = new Set<QueueListener>();
let activeFlush: Promise<FlushResult> | null = null;
let cachedCount = 0;

function hasIndexedDb(): boolean {
  return typeof globalThis !== "undefined" && typeof globalThis.indexedDB !== "undefined";
}

async function getDb(): Promise<IDBPDatabase> {
  return openDB(DB_NAME, DB_VERSION, {
    upgrade(db) {
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "seq", autoIncrement: true });
      }
    },
  });
}

async function blobToArrayBuffer(blob: Blob): Promise<ArrayBuffer> {
  if (typeof blob.arrayBuffer === "function") {
    return blob.arrayBuffer();
  }
  return new Response(blob).arrayBuffer();
}

async function emitCount(): Promise<number> {
  const count = await getQueueCount();
  cachedCount = count;
  for (const listener of listeners) {
    listener(count);
  }
  return count;
}

export function getCachedQueueCount(): number {
  return cachedCount;
}

export async function getQueueCount(): Promise<number> {
  if (!hasIndexedDb()) return 0;
  const db = await getDb();
  try {
    const count = await db.count(STORE_NAME);
    cachedCount = count;
    return count;
  } finally {
    db.close();
  }
}

export async function listQueuedTurns(): Promise<QueuedTurn[]> {
  if (!hasIndexedDb()) return [];
  const db = await getDb();
  try {
    const items = (await db.getAll(STORE_NAME)) as QueuedTurn[];
    return items.sort((a, b) => (a.seq ?? 0) - (b.seq ?? 0));
  } finally {
    db.close();
  }
}

export async function enqueueTurn(input: EnqueueTurnInput): Promise<QueuedTurn> {
  if (!hasIndexedDb()) {
    throw new Error("IndexedDB is unavailable in this environment");
  }

  const createdAt = new Date().toISOString();
  const idempotencyKey = input.idempotencyKey ?? createIdempotencyKey();

  let record: QueuedTurn;
  if (input.kind === "audio") {
    const audioBytes = await blobToArrayBuffer(input.audio);
    record = {
      idempotencyKey,
      kind: "audio",
      audioBytes,
      audioMimeType: input.audio.type || "audio/webm",
      pieceId: input.pieceId,
      lang: input.lang,
      createdAt,
    };
  } else if (input.kind === "text") {
    record = {
      idempotencyKey,
      kind: "text",
      text: input.text,
      pieceId: input.pieceId,
      lang: input.lang,
      createdAt,
    };
  } else {
    record = {
      idempotencyKey,
      kind: "button",
      proposalId: input.proposalId,
      decision: input.decision,
      createdAt,
    };
  }

  const db = await getDb();
  try {
    const seq = (await db.add(STORE_NAME, record)) as number;
    await emitCount();
    return { ...record, seq };
  } finally {
    db.close();
  }
}

export async function clearTurnQueue(): Promise<void> {
  if (!hasIndexedDb()) return;
  const db = await getDb();
  try {
    await db.clear(STORE_NAME);
  } finally {
    db.close();
  }
  await emitCount();
}

export function subscribeQueueCount(listener: QueueListener): () => void {
  listeners.add(listener);
  void emitCount().catch(() => {});
  return () => {
    listeners.delete(listener);
  };
}

export async function defaultTurnSender(item: QueuedTurn): Promise<TurnResponse> {
  if (item.kind === "audio") {
    const blob = new Blob([item.audioBytes], { type: item.audioMimeType });
    return postAudioTurn({
      audio: blob,
      pieceId: item.pieceId,
      lang: item.lang,
      idempotencyKey: item.idempotencyKey,
    });
  }
  if (item.kind === "text") {
    return postTextTurn({
      text: item.text,
      pieceId: item.pieceId,
      lang: item.lang,
      idempotencyKey: item.idempotencyKey,
    });
  }
  return postButtonDecision({
    proposalId: item.proposalId,
    decision: item.decision,
    idempotencyKey: item.idempotencyKey,
  });
}

function isRetryableStop(error: unknown): "auth" | "retryable" | null {
  if (error instanceof ApiError) {
    if (error.status === 401) return "auth";
    if (error.isNetworkError || error.status === 429 || error.status >= 500) {
      return "retryable";
    }
    return null;
  }
  return "retryable";
}

export async function flushTurnQueue(
  sender: TurnSender = defaultTurnSender,
  callbacks?: FlushCallbacks
): Promise<FlushResult> {
  if (!hasIndexedDb()) {
    return { sent: 0, remaining: 0 };
  }
  if (typeof navigator !== "undefined" && navigator.onLine === false) {
    const remaining = await getQueueCount();
    return { sent: 0, remaining, stoppedReason: "offline" };
  }

  if (activeFlush) {
    return activeFlush;
  }

  activeFlush = (async () => {
    const items = await listQueuedTurns();
    let sent = 0;

    for (const item of items) {
      if (typeof navigator !== "undefined" && navigator.onLine === false) {
        const remaining = await emitCount();
        return { sent, remaining, stoppedReason: "offline" };
      }

      try {
        const response = await sender(item);
        if (item.seq !== undefined) {
          const db = await getDb();
          try {
            await db.delete(STORE_NAME, item.seq);
          } finally {
            db.close();
          }
        }
        sent += 1;
        await emitCount();
        callbacks?.onItemSent?.(item, response);
      } catch (err) {
        const stopReason = isRetryableStop(err);
        if (stopReason) {
          const remaining = await emitCount();
          return { sent, remaining, stoppedReason: stopReason };
        }
        // Permanent 4xx rejection (e.g. invalid/expired proposal): drop head item so queue doesn't wedge.
        if (item.seq !== undefined) {
          const db = await getDb();
          try {
            await db.delete(STORE_NAME, item.seq);
          } finally {
            db.close();
          }
        }
        await emitCount();
        callbacks?.onItemError?.(item, err);
      }
    }

    const remaining = await emitCount();
    return { sent, remaining };
  })();

  try {
    return await activeFlush;
  } finally {
    activeFlush = null;
  }
}
