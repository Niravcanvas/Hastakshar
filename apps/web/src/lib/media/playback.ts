export interface PlayReplyOptions {
  audioUrl?: string | null;
  textNative: string;
  lang: string;
  degraded?: string[];
  onStart?: () => void;
  onEnd?: () => void;
  onError?: () => void;
}

export function playReplyAudio(options: PlayReplyOptions): () => void {
  if (typeof window === "undefined") {
    return () => {};
  }

  let disposed = false;
  let audioEl: HTMLAudioElement | null = null;

  const speakWithSynthesis = () => {
    if (disposed || !options.textNative) {
      options.onEnd?.();
      return;
    }
    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
      options.onEnd?.();
      return;
    }

    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(options.textNative);
      utterance.lang = options.lang;
      utterance.onstart = () => {
        if (!disposed) options.onStart?.();
      };
      utterance.onend = () => {
        if (!disposed) options.onEnd?.();
      };
      utterance.onerror = () => {
        if (!disposed) options.onError?.();
      };
      options.onStart?.();
      window.speechSynthesis.speak(utterance);
    } catch {
      if (!disposed) options.onError?.();
    }
  };

  const shouldFallbackToSpeech =
    !options.audioUrl || (options.degraded ?? []).includes("tts_fallback");

  if (options.audioUrl && !shouldFallbackToSpeech && typeof Audio !== "undefined") {
    audioEl = new Audio(options.audioUrl);
    audioEl.onplay = () => {
      if (!disposed) options.onStart?.();
    };
    audioEl.onended = () => {
      if (!disposed) options.onEnd?.();
    };
    audioEl.onerror = () => {
      if (!disposed) speakWithSynthesis();
    };
    options.onStart?.();
    void audioEl.play().catch(() => {
      if (!disposed) speakWithSynthesis();
    });
  } else {
    speakWithSynthesis();
  }

  return () => {
    disposed = true;
    if (audioEl) {
      audioEl.pause();
      audioEl.src = "";
      audioEl = null;
    }
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // Ignore cancellation failures in non-standard environments.
      }
    }
  };
}
