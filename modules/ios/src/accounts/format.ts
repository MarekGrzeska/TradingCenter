const money = new Map<string, Intl.NumberFormat>();

/** An amount as the operator reads it: grouped, two decimals, with its currency. */
export function formatMoney(value: number, currency: string): string {
  let format = money.get(currency);
  if (format === undefined) {
    try {
      format = new Intl.NumberFormat("pl-PL", { style: "currency", currency });
    } catch {
      format = new Intl.NumberFormat("pl-PL", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }
    money.set(currency, format);
  }
  return format.format(value);
}

/** A profit or loss with its sign, so the colour is never the only thing that says which. */
export function formatPnl(value: number | null, currency: string | null): string {
  if (value === null) return "—";
  const text = formatMoney(Math.abs(value), currency ?? "USD");
  return value > 0 ? `+${text}` : value < 0 ? `−${text}` : text;
}
