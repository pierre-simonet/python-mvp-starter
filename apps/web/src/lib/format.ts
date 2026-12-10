// Display formats shared by the pages: one place, so two tabs never show the same value in two
// ways. Display only: compute with the API's values, never with these strings.

const LOCALE = "en-GB";

const DATE_TIME = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" });
// A calendar day has no time zone: format it in UTC, where `YYYY-MM-DD` midnight was parsed.
const DAY = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeZone: "UTC" });

/** An amount in minor units (as `MoneySchema` sends it), in its currency. */
export function formatMoney(value: Readonly<{ amountMinor: number; currency: string }>): string {
  const format = new Intl.NumberFormat(LOCALE, { style: "currency", currency: value.currency });
  const digits = format.resolvedOptions().maximumFractionDigits ?? 2;
  return format.format(value.amountMinor / 10 ** digits);
}

/** A calendar day sent as `YYYY-MM-DD` (`z.iso.date()`). */
export function formatDay(day: string): string {
  return DAY.format(new Date(`${day}T00:00:00.000Z`));
}

/** An ISO timestamp (`z.iso.datetime()`), in the browser's time zone. */
export function formatDateTime(iso: string): string {
  return DATE_TIME.format(new Date(iso));
}
