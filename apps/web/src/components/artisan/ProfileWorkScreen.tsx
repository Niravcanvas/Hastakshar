"use client";

import { useId, useState } from "react";
import { Check, CircleAlert } from "lucide-react";
import { Button } from "@/components/Button";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { ApiError, updateMe, type Artisan } from "@/lib/api";
import type { ChromeStrings } from "@/lib/i18n";

function ProfileWorkForm({
  artisan,
  strings,
  onSaved,
}: {
  artisan: Artisan;
  strings: ChromeStrings;
  onSaved: (updated: Artisan) => void;
}) {
  const nameId = useId();
  const villageId = useId();
  const craftId = useId();
  const loomsId = useId();
  const daysId = useId();
  const wageId = useId();

  const [nameNative, setNameNative] = useState(
    () => artisan.name_native ?? artisan.name_en ?? ""
  );
  const [village, setVillage] = useState(() => artisan.village ?? artisan.cluster ?? "");
  const [craft, setCraft] = useState(() => artisan.craft ?? "");
  const [looms, setLooms] = useState(() =>
    artisan.looms !== null && artisan.looms !== undefined ? String(artisan.looms) : ""
  );
  const [daysPerPiece, setDaysPerPiece] = useState(() =>
    artisan.days_per_piece_default !== null && artisan.days_per_piece_default !== undefined
      ? String(artisan.days_per_piece_default)
      : ""
  );
  const [wageRate, setWageRate] = useState(() =>
    artisan.wage_rate_inr_hr ? String(artisan.wage_rate_inr_hr) : ""
  );

  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSave(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (saving) return;

    setSaving(true);
    setSavedNotice(false);
    setErrorMsg(null);

    try {
      const parsedLooms = looms.trim() ? Number.parseInt(looms.trim(), 10) : undefined;
      const parsedDays = daysPerPiece.trim() ? Number.parseInt(daysPerPiece.trim(), 10) : undefined;

      const updated = await updateMe({
        name_native: nameNative.trim() || null,
        village: village.trim() || null,
        craft: craft.trim() || null,
        ...(parsedLooms !== undefined && !Number.isNaN(parsedLooms) ? { looms: parsedLooms } : {}),
        ...(parsedDays !== undefined && !Number.isNaN(parsedDays)
          ? { days_per_piece_default: parsedDays }
          : {}),
        ...(wageRate.trim() ? { wage_rate_inr_hr: wageRate.trim() } : {}),
      });
      onSaved(updated);
      setSavedNotice(true);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={(e) => void handleSave(e)} className="space-y-4">
      <div className="space-y-1.5">
        <label htmlFor={nameId} className="block text-sm font-medium text-neutral-muted">
          {strings.nameLabel}
        </label>
        <input
          id={nameId}
          name="name"
          type="text"
          autoComplete="name"
          value={nameNative}
          onChange={(e) => {
            setNameNative(e.target.value);
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={villageId} className="block text-sm font-medium text-neutral-muted">
          {strings.villageLabel}
        </label>
        <input
          id={villageId}
          name="village"
          type="text"
          value={village}
          onChange={(e) => {
            setVillage(e.target.value);
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={craftId} className="block text-sm font-medium text-neutral-muted">
          {strings.craftLabel}
        </label>
        <input
          id={craftId}
          name="craft"
          type="text"
          value={craft}
          onChange={(e) => {
            setCraft(e.target.value);
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={loomsId} className="block text-sm font-medium text-neutral-muted">
          {strings.loomsLabel}
        </label>
        <input
          id={loomsId}
          name="looms"
          type="text"
          inputMode="numeric"
          value={looms}
          onChange={(e) => {
            setLooms(e.target.value.replace(/[^\d]/g, ""));
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink tabular-nums"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={daysId} className="block text-sm font-medium text-neutral-muted">
          {strings.daysPerPieceLabel}
        </label>
        <input
          id={daysId}
          name="days_per_piece_default"
          type="text"
          inputMode="numeric"
          value={daysPerPiece}
          onChange={(e) => {
            setDaysPerPiece(e.target.value.replace(/[^\d]/g, ""));
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink tabular-nums"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={wageId} className="block text-sm font-medium text-neutral-muted">
          {strings.hourlyWageLabel}
        </label>
        <input
          id={wageId}
          name="wage_rate_inr_hr"
          type="text"
          inputMode="decimal"
          value={wageRate}
          onChange={(e) => {
            setWageRate(e.target.value.replace(/[^\d.]/g, ""));
            setSavedNotice(false);
          }}
          className="w-full min-h-[52px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink tabular-nums"
        />
      </div>

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      {savedNotice ? (
        <div
          role="status"
          className="flex items-center gap-2 p-3 rounded border border-status-haan/30 bg-status-haan-tint text-status-haan text-sm font-medium"
        >
          <Check size={18} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.savedSuccess}</span>
        </div>
      ) : null}

      <Button type="submit" variant="primary" fullWidth disabled={saving} className="min-h-[56px]">
        {saving ? strings.loading : strings.save}
      </Button>
    </form>
  );
}

export function ProfileWorkScreen() {
  const { artisan, loading, strings, htmlLang, setArtisanState } = useArtisanSession();

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/profile"
        backLabel={strings.back}
        title={strings.myWorkTitle}
      />

      {loading && !artisan ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : artisan ? (
        <ProfileWorkForm
          key={artisan.id}
          artisan={artisan}
          strings={strings}
          onSaved={setArtisanState}
        />
      ) : null}
    </div>
  );
}
