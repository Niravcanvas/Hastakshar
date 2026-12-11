"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, CircleAlert, Globe, Info } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button } from "@/components/Button";
import { LanguagePicker } from "@/components/artisan/LanguagePicker";
import { ApiError, demoLogin, requestOtp, updateMe, verifyOtp } from "@/lib/api";
import {
  getChromeStrings,
  getLanguageOption,
  getStoredLocale,
  LOCALE_STORAGE_KEY,
  normalizeLocale,
  setStoredLocale,
  toHtmlLang,
  type SupportedLocale,
} from "@/lib/i18n";
import { hasSession, setSessionToken } from "@/lib/session";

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

function sanitizeNextPath(raw: string | null): string | null {
  if (!raw) return null;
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

const emptySubscribe = () => () => {};
function subscribeStorage(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const onStorage = (event: StorageEvent) => {
    if (event.key === LOCALE_STORAGE_KEY) callback();
  };
  window.addEventListener("storage", onStorage);
  return () => window.removeEventListener("storage", onStorage);
}

const QUICK_DEMO_ACCOUNTS = [
  { label: "Admin (Meera Devi)", phone: "+910000000001", dest: "/admin" },
  { label: "Meera Devi · Ikat (Odisha)", phone: "+910000000001", dest: "/talk" },
  { label: "Rafiq Ansari · Paithani", phone: "+910000000002", dest: "/talk" },
  { label: "Kamla Devi · Banarasi", phone: "+910000000003", dest: "/talk" },
  { label: "Ismail Khatri · Ajrakh", phone: "+910000000004", dest: "/talk" },
  { label: "Ananya Das · Bengal", phone: "+910000000005", dest: "/talk" },
  { label: "Ramesh Kumhar · Jaipur", phone: "+910000000006", dest: "/talk" },
] as const;

export function SignInScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const localeParam = searchParams.get("locale");
  const nextPath = sanitizeNextPath(searchParams.get("next"));
  const autoPhoneParam = searchParams.get("auto_phone");

  useEffect(() => {
    if (autoPhoneParam) {
      const normalized = normalizeIndianPhone(autoPhoneParam);
      if (normalized) {
        let cancelled = false;
        void demoLogin(normalized)
          .then((res) => {
            if (cancelled) return;
            setSessionToken(res.session_token, res.expires_at);
            if (res.artisan.locale) {
              setStoredLocale(normalizeLocale(res.artisan.locale));
            }
            const dest =
              nextPath ?? (res.artisan.onboarded ? "/talk" : "/onboarding");
            router.replace(dest);
          })
          .catch(() => {
            // Fall back to manual OTP form if demo-login is unavailable.
          });
        return () => {
          cancelled = true;
        };
      }
    }
    if (hasSession()) {
      router.replace(nextPath ?? "/talk");
    }
  }, [autoPhoneParam, nextPath, router]);
  const explicitNext = sanitizeNextPath(searchParams.get("next"));

  const isClient = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
  const storedLocale = useSyncExternalStore(
    subscribeStorage,
    () => getStoredLocale(),
    () => null
  );

  const [manualLocale, setManualLocale] = useState<SupportedLocale | null>(null);
  const [pickingLanguage, setPickingLanguage] = useState(false);

  const resolvedLocale: SupportedLocale | null = localeParam
    ? normalizeLocale(localeParam)
    : manualLocale ?? storedLocale;
  const needsLanguage = pickingLanguage || (isClient && resolvedLocale === null);
  const activeLocale = resolvedLocale ?? "hi-IN";

  const strings = getChromeStrings(activeLocale);
  const htmlLang = toHtmlLang(activeLocale);
  const langOption = getLanguageOption(activeLocale);

  const phoneInputId = useId();
  const phoneHintId = useId();
  const phoneErrId = useId();
  const otpInputId = useId();
  const otpHintId = useId();
  const otpErrId = useId();

  const otpFormRef = useRef<HTMLFormElement>(null);
  const otpInputRef = useRef<HTMLInputElement>(null);
  const webOtpAbortRef = useRef<AbortController | null>(null);

  const [phoneInput, setPhoneInput] = useState("+91 ");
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
      setStoredLocale(activeLocale);
      if (res.artisan.locale !== activeLocale) {
        await updateMe({ locale: activeLocale }).catch(() => {});
      }
      const destination =
        explicitNext ?? (!res.artisan.onboarded ? "/onboarding" : "/talk");
      router.replace(destination);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickLogin(phone: string, dest: string) {
    setErrorMessage(null);
    setSubmitting(true);
    try {
      const res = await demoLogin(phone);
      setSessionToken(res.session_token, res.expires_at);
      if (res.artisan.locale) {
        setStoredLocale(normalizeLocale(res.artisan.locale));
      }
      router.replace(dest);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (!isClient) {
    return (
      <div className="min-h-dvh flex items-center justify-center bg-neutral-canvas text-neutral-muted text-base">
        {strings.loading}
      </div>
    );
  }

  if (needsLanguage) {
    return (
      <LanguagePicker
        mode="signin"
        initialLocale={activeLocale}
        onSelectLocale={(code) => {
          setStoredLocale(code);
          setManualLocale(code);
          setPickingLanguage(false);
        }}
      />
    );
  }

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="w-full max-w-md sm:max-w-lg mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <Link
          href="/"
          className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight"
        >
          <BrandMark size={22} />
          <span>hastakshar</span>
        </Link>
        {!challenge ? (
          <button
            type="button"
            onClick={() => setPickingLanguage(true)}
            className="inline-flex items-center gap-1.5 min-h-[48px] px-3 rounded border border-neutral-line text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
          >
            <Globe size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{langOption.nativeName}</span>
          </button>
        ) : null}
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md sm:max-w-lg mx-auto px-4 py-8 pb-safe flex flex-col justify-center gap-6 outline-none"
      >
        <div className="space-y-2">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            {challenge ? strings.otpTitle : strings.signInTitle}
          </h1>
          {!challenge ? (
            <p className="text-lg text-neutral-body leading-snug">{strings.signInSubtitle}</p>
          ) : null}
        </div>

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
              <label htmlFor={phoneInputId} className="block text-sm font-medium text-neutral-muted">
                {strings.phoneLabel}
              </label>
              <p id={phoneHintId} className="visually-hidden">
                {strings.phoneHint}
              </p>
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
                placeholder="+91"
                className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink placeholder:text-neutral-muted"
              />
            </div>

            <Button type="submit" variant="primary" fullWidth disabled={submitting} className="min-h-[56px]">
              <span>{submitting ? strings.sendingCode : strings.sendCode}</span>
              <ArrowRight size={18} strokeWidth={1.75} aria-hidden="true" />
            </Button>
          </form>
        ) : (
          <form ref={otpFormRef} onSubmit={handleVerifyOtp} method="POST" className="space-y-5">
            <div className="space-y-1.5">
              <label htmlFor={otpInputId} className="block text-sm font-medium text-neutral-muted">
                {strings.otpLabel}
              </label>
              <p id={otpHintId} className="text-sm text-neutral-muted">
                {strings.otpHint} · <span className="font-mono text-neutral-ink">{challenge.phone}</span>
              </p>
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
                placeholder="• • • • • •"
                className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas font-mono text-xl tracking-[0.25em] text-neutral-ink placeholder:text-neutral-muted placeholder:tracking-normal"
              />
            </div>

            {challenge.mock ? (
              <div
                role="status"
                className="flex items-start gap-2.5 p-3.5 rounded border border-thread-turmeric-line bg-thread-turmeric-tint text-neutral-ink text-sm font-medium"
              >
                <Info size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                <span>{strings.demoSignInNotice}</span>
              </div>
            ) : null}

            <div className="space-y-3">
              <Button type="submit" variant="primary" fullWidth disabled={submitting} className="min-h-[56px]">
                <span>{submitting ? strings.verifyingCode : strings.verifyCode}</span>
              </Button>

              <Button
                type="button"
                variant="secondary"
                fullWidth
                disabled={submitting}
                onClick={() => {
                  stopWebOtp();
                  setChallenge(null);
                  setErrorMessage(null);
                }}
              >
                {strings.changePhone}
              </Button>

              <button
                type="button"
                disabled={submitting}
                onClick={handleResend}
                className="w-full min-h-[48px] text-sm font-medium text-neutral-muted hover:text-neutral-ink underline"
              >
                {strings.resendCode}
              </button>
            </div>
          </form>
        )}

        <section aria-label="Quick demo sign-in" className="pt-4 border-t border-neutral-line space-y-2.5">
          <p className="text-xs font-medium text-neutral-muted uppercase tracking-wide">
            Quick 1-click demo login
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {QUICK_DEMO_ACCOUNTS.map((acct) => (
              <Button
                key={acct.label}
                type="button"
                variant="secondary"
                disabled={submitting}
                onClick={() => void handleQuickLogin(acct.phone, acct.dest)}
                className="justify-start text-left text-sm min-h-[44px] px-3 py-2"
              >
                {acct.label}
              </Button>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
