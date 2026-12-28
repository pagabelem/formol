export const browserTz = () => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC"; } catch { return "UTC"; } };
export const tzList = () => {
  try { return Intl.supportedValuesOf("timeZone"); } catch { return ["UTC", "Europe/Paris", "Africa/Casablanca", "Europe/London", "America/New_York", "Asia/Dubai"]; }
};
// "2026-12-15T09:00:00Z" -> "mar. 15 déc. 2026, 10:00" dans le fuseau demandé
export const fmtDT = (iso, tz) => iso ? new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: tz || undefined }).format(new Date(iso)) : "";
export const fmtTime = (iso, tz) => iso ? new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: tz || undefined }).format(new Date(iso)) : "";
// UTC -> valeur pour <input type="datetime-local"> exprimée dans le fuseau `tz`
export function toLocalInput(iso, tz) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}
export const JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];
export const ago = (iso) => { const m = Math.round((Date.now() - new Date(iso)) / 60000); return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; };
