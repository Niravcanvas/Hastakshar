export const MAX_AUDIO_SECONDS = 25;
export const MAX_AUDIO_BYTES = 2 * 1024 * 1024;

const PREFERRED_AUDIO_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4",
] as const;

export function isMediaRecorderSupported(): boolean {
  if (typeof window === "undefined") return false;
  return (
    typeof MediaRecorder !== "undefined" &&
    typeof navigator !== "undefined" &&
    typeof navigator.mediaDevices?.getUserMedia === "function"
  );
}

export function pickSupportedAudioMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  if (typeof MediaRecorder.isTypeSupported !== "function") {
    return "audio/webm";
  }
  for (const candidate of PREFERRED_AUDIO_TYPES) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate;
    }
  }
  return undefined;
}

export interface AudioCaptureSession {
  mimeType: string;
  stop: () => Promise<Blob>;
  cancel: () => void;
}

export interface StartAudioCaptureOptions {
  maxSeconds?: number;
  onTick?: (elapsedSeconds: number) => void;
  onAutoStop?: (blob: Blob) => void;
  onError?: (err: unknown) => void;
}

export async function startAudioCapture(
  options: StartAudioCaptureOptions = {}
): Promise<AudioCaptureSession> {
  if (!isMediaRecorderSupported()) {
    throw new Error("MediaRecorder is not supported in this browser");
  }

  const maxSeconds = options.maxSeconds ?? MAX_AUDIO_SECONDS;
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

  const chosenType = pickSupportedAudioMimeType();
  let recorder: MediaRecorder;
  try {
    recorder = chosenType
      ? new MediaRecorder(stream, { mimeType: chosenType })
      : new MediaRecorder(stream);
  } catch {
    recorder = new MediaRecorder(stream);
  }

  const effectiveMimeType = recorder.mimeType || chosenType || "audio/webm";
  const chunks: Blob[] = [];
  let finished = false;
  let cancelled = false;
  let autoStopped = false;
  let elapsed = 0;

  let stopResolve: ((blob: Blob) => void) | null = null;
  let stopReject: ((err: unknown) => void) | null = null;

  const cleanup = () => {
    clearInterval(tickTimer);
    clearTimeout(limitTimer);
    for (const track of stream.getTracks()) {
      track.stop();
    }
  };

  recorder.ondataavailable = (event: BlobEvent) => {
    if (event.data && event.data.size > 0) {
      chunks.push(event.data);
    }
  };

  recorder.onerror = (event: Event) => {
    if (finished) return;
    finished = true;
    cleanup();
    const error = (event as { error?: unknown }).error ?? new Error("Recording failed");
    stopReject?.(error);
    options.onError?.(error);
  };

  recorder.onstop = () => {
    if (finished) return;
    finished = true;
    cleanup();
    if (cancelled) {
      stopReject?.(new Error("Recording cancelled"));
      return;
    }
    const blob = new Blob(chunks, { type: effectiveMimeType });
    if (autoStopped) {
      options.onAutoStop?.(blob);
    }
    stopResolve?.(blob);
  };

  const tickTimer = setInterval(() => {
    elapsed += 1;
    options.onTick?.(elapsed);
  }, 1000);

  const limitTimer = setTimeout(() => {
    if (finished || recorder.state === "inactive") return;
    autoStopped = true;
    recorder.stop();
  }, maxSeconds * 1000);

  recorder.start();

  return {
    mimeType: effectiveMimeType,
    stop: () => {
      if (finished) {
        return Promise.resolve(new Blob(chunks, { type: effectiveMimeType }));
      }
      return new Promise<Blob>((resolve, reject) => {
        stopResolve = resolve;
        stopReject = reject;
        if (recorder.state !== "inactive") {
          recorder.stop();
        } else {
          finished = true;
          cleanup();
          resolve(new Blob(chunks, { type: effectiveMimeType }));
        }
      });
    },
    cancel: () => {
      if (finished) return;
      cancelled = true;
      cleanup();
      if (recorder.state !== "inactive") {
        try {
          recorder.stop();
        } catch {
          finished = true;
        }
      } else {
        finished = true;
      }
    },
  };
}
