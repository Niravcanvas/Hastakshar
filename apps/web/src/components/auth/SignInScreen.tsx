"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, ArrowRight, CircleAlert, Info, KeyRound, Phone } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button } from "@/components/Button";
import { ApiError, requestOtp, updateMe, verifyOtp } from "@/lib/api";
import { getChromeStrings, normalizeLocale, toHtmlLang } from "@/lib/i18n";
import { setSessionToken } from "@/lib/session";

function normalizeIndianPhone(raw: string): string | null {
  const cleaned = raw.replace(/[\s\-()]/g, "");
  if (/^\+[1-9]\d{7,14}$/.test(cleaned)) {
    return cleaned;
  }
  if (/^[6-9]\d{9}$/.test(cleaned)) {
    return `+91${cleaned}`;
  }
  if (/^0[6-9]\d{9}$/.test(cleaned)) {
    return `+91${cleaned.slice(1)}`;
  }
  return null;
}

function sanitizeNextPath(raw: string | null): string {
  if (!raw) return "/talk";
  if (raw.startsWith("/") && !raw.startsWith("//")) {
    return raw;
  }
  return "/talk";
}

interface OtpChallenge {
  challengeId: string;
  expiresIn: number;
  mock: boolean;
  phone: string;
}

export function SignInScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const localeParam = searchParams.get("locale");
  const nextPath = sanitizeNextPath(searchParams.get("next"));
  const locale = normalizeLocale(localeParam);
  const strings = getChromeStrings(locale);
  const htmlLang = toHtmlLang(locale);

  const phoneInputId = useId();
  const phoneHintId = useId();
  const phoneErrId = useId();
  const otpInputId = useId();
  const otpHintId = useId();
  const otpErrId = useId();

  const otpFormRef = useRef<HTMLFormElement>(null);
  const otpInputRef = useRef<HTMLInputElement>(null);
  const webOtpAbortRef = useRef<AbortController | null>(null);

  const [phoneInput, setPhoneInput] = useState("");
  const [otpInput, setOtpInput] = useState("");
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stopWebOtp = () => {
    if (webOtpAbortRef.current) {
      webOtpAbortRef.current.abort();
      webOtpAbortRef.current = null;
    }
  };

  useEffect(() => {
    if (!challenge) {
      stopWebOtp();
      return;
    }

    if (typeof window === "undefined" || !("OTPCredential" in window)) {
      return;
    }

    stopWebOtp();
    const ac = new AbortController();
    webOtpAbortRef.current = ac;

    const credentials = navigator.credentials as CredentialsContainer & {
      get: (opts: unknown) => Promise<{ code?: string } | null>;
    };

    void credentials
      .get({
        otp: { transport: ["sms"] },
        signal: ac.signal,
      })
      .then((cred) => {
        if (cred?.code) {
          setOtpInput(cred.code);
          if (otpInputRef.current) {
            otpInputRef.current.value = cred.code;
          }
          otpFormRef.current?.requestSubmit();
        }
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
      });

    return () => {
      ac.abort();
    };
  }, [challenge]);

  function formatApiError(err: unknown): string {
    if (err instanceof ApiError) {
      if (err.isRateLimited) {
        return err.retryAfterSeconds !== undefined
          ? `${strings.rateLimitedWait} (${err.retryAfterSeconds}s)`
          : strings.rateLimitedWait;
      }
      if (err.isUnavailable || err.isNetworkError) {
        return strings.notAvailableYet;
      }
      return err.message;
    }
    return strings.errorGeneric;
  }

  async function handleRequestOtp(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErrorMessage(null);

    const normalized = normalizeIndianPhone(phoneInput);
    if (!normalized) {
      setErrorMessage(strings.phoneHint);
      return;
    }

    setSubmitting(true);
    try {
      const res = await requestOtp(normalized);
      setChallenge({
        challengeId: res.challenge_id,
        expiresIn: res.expires_in,
        mock: res.mock,
        phone: normalized,
      });
      setOtpInput("");
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResend() {
    if (!challenge || submitting) return;
    stopWebOtp();
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const res = await requestOtp(challenge.phone);
      setChallenge({
        challengeId: res.challenge_id,
        expiresIn: res.expires_in,
        mock: res.mock,
        phone: challenge.phone,
      });
      setOtpInput("");
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!challenge) return;

    stopWebOtp();
    setErrorMessage(null);

    const cleanedCode = otpInput.replace(/\D/g, "");
    if (!/^\d{6}$/.test(cleanedCode)) {
      setErrorMessage(strings.otpHint);
      return;
    }

    setSubmitting(true);
    try {
      const res = await verifyOtp(challenge.challengeId, cleanedCode);
      setSessionToken(res.session_token, res.expires_at);
      if (localeParam && res.artisan.locale !== locale) {
        await updateMe({ locale }).catch(() => {});
      }
      router.replace(nextPath);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="w-full max-w-md mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <Link
          href="/"
          className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight"
        >
          <BrandMark size={22} />
          <span>hastakshar</span>
        </Link>
        <Link
          href="/shop"
          className="inline-flex items-center min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
        >
          Shop
        </Link>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-8 pb-safe flex flex-col justify-center gap-6 outline-none"
      >
        <div className="space-y-2">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            {strings.signInTitle}
          </h1>
          <p className="text-lg text-neutral-body leading-snug">{strings.signInSubtitle}</p>
        </div>

        {challenge?.mock ? (
          <div
            role="status"
            className="flex items-start gap-2.5 p-3.5 rounded border border-thread-indigo-line bg-thread-indigo-tint text-thread-indigo-ink text-sm font-medium"
          >
            <Info size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{strings.demoSignInNotice}</span>
          </div>
        ) : null}

        {errorMessage ? (
          <div
            id={challenge ? otpErrId : phoneErrId}
            role="alert"
            className="flex items-start gap-2.5 p-3.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
          >
            <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        ) : null}

        {!challenge ? (
          <form onSubmit={handleRequestOtp} className="space-y-5">
            <div className="space-y-1.5">
              <label htmlFor={phoneInputId} className="block text-base font-medium text-neutral-ink">
                {strings.phoneLabel}
              </label>
              <p id={phoneHintId} className="text-sm text-neutral-muted">
                {strings.phoneHint}
              </p>
              <div className="relative flex items-center">
                <Phone
                  size={18}
                  strokeWidth={1.75}
                  className="pointer-events-none absolute left-3.5 text-neutral-muted"
                  aria-hidden="true"
                />
                <input
                  id={phoneInputId}
                  name="phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  enterKeyHint="next"
                  required
                  value={phoneInput}
                  onChange={(e) => {
                    setPhoneInput(e.target.value);
                    if (errorMessage) setErrorMessage(null);
                  }}
                  aria-invalid={errorMessage ? "true" : "false"}
                  aria-describedby={errorMessage ? `${phoneHintId} ${phoneErrId}` : phoneHintId}
                  placeholder="+919876543210"
                  className="w-full min-h-[52px] pl-10 pr-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink placeholder:text-neutral-muted"
                />
              </div>
            </div>

            <Button type="submit" variant="primary" fullWidth disabled={submitting} className="min-h-[56px]">
              <span>{submitting ? strings.sendingCode : strings.sendCode}</span>
              <ArrowRight size={18} strokeWidth={1.75} aria-hidden="true" />
            </Button>
          </form>
        ) : (
          <form ref={otpFormRef} onSubmit={handleVerifyOtp} method="POST" className="space-y-5">
            <div className="flex items-center justify-between gap-2 text-sm text-neutral-muted border-b border-neutral-line pb-3">
              <span className="font-mono text-neutral-ink">{challenge.phone}</span>
              <button
                type="button"
                onClick={() => {
                  stopWebOtp();
                  setChallenge(null);
                  setErrorMessage(null);
                }}
                className="inline-flex items-center gap-1 min-h-[44px] px-2 text-thread-indigo-ink font-medium hover:underline"
              >
                <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>{strings.changePhone}</span>
              </button>
            </div>

            <div className="space-y-1.5">
              <label htmlFor={otpInputId} className="block text-base font-medium text-neutral-ink">
                {strings.otpLabel}
              </label>
              <p id={otpHintId} className="text-sm text-neutral-muted">
                {strings.otpHint}
              </p>
              <div className="relative flex items-center">
                <KeyRound
                  size={18}
                  strokeWidth={1.75}
                  className="pointer-events-none absolute left-3.5 text-neutral-muted"
                  aria-hidden="true"
                />
                <input
                  ref={otpInputRef}
                  id={otpInputId}
                  name="otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="\d{6}"
                  maxLength={6}
                  enterKeyHint="done"
                  required
                  value={otpInput}
                  onChange={(e) => {
                    setOtpInput(e.target.value.replace(/\D/g, "").slice(0, 6));
                    if (errorMessage) setErrorMessage(null);
                  }}
                  aria-invalid={errorMessage ? "true" : "false"}
                  aria-describedby={errorMessage ? `${otpHintId} ${otpErrId}` : otpHintId}
                  placeholder="123456"
                  className="w-full min-h-[52px] pl-10 pr-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas font-mono text-xl tracking-[0.25em] text-neutral-ink placeholder:text-neutral-muted placeholder:tracking-normal"
                />
              </div>
            </div>

            <div className="space-y-3">
              <Button type="submit" variant="primary" fullWidth disabled={submitting} className="min-h-[56px]">
                <span>{submitting ? strings.verifyingCode : strings.verifyCode}</span>
                <ArrowRight size={18} strokeWidth={1.75} aria-hidden="true" />
              </Button>

              <Button
                type="button"
                variant="secondary"
                fullWidth
                disabled={submitting}
                onClick={handleResend}
              >
                {strings.resendCode}
              </Button>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
