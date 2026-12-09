const inrWholeFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

const inrDecimalFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

export function parseRupeeNumber(value: number | string | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const num = typeof value === "number" ? value : Number(value);
  return Number.isFinite(num) ? num : null;
}

export function formatRupees(value: number | string): string {
  const num = parseRupeeNumber(value);
  if (num === null) return "₹0";
  if (Number.isInteger(num)) {
    return inrWholeFormatter.format(num);
  }
  return inrDecimalFormatter.format(num);
}

export function formatOptionalRupees(value: number | string | null | undefined): string {
  const num = parseRupeeNumber(value);
  if (num === null) return "—";
  return formatRupees(num);
}

export function formatTimeShort(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
}
