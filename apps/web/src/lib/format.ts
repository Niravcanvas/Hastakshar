const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export function formatRupees(n: number): string {
  if (!Number.isFinite(n)) return "₹0";
  return inrFormatter.format(Math.round(n));
}
