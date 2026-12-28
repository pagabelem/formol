export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const KEY = "formol_auth";

export function getAuth() {
  if (typeof window === "undefined") return null;
  try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; }
}
export function setAuth(a) { localStorage.setItem(KEY, JSON.stringify(a)); window.dispatchEvent(new Event("formol-auth")); }
export function logout() { localStorage.removeItem(KEY); window.dispatchEvent(new Event("formol-auth")); }

export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const auth = getAuth();
  if (auth?.access_token) headers.Authorization = `Bearer ${auth.access_token}`;
  if (body) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(`${API}${path}`, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) });
  } catch {
    throw new Error("Le serveur ne répond pas. Vérifiez que le backend tourne sur " + API);
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? j.detail.map((d) => d.msg).join(", ") : msg;
    } catch {}
    if (res.status === 401 && auth) logout();
    throw new Error(msg);
  }
  return res.status === 204 ? null : res.json();
}

export async function download(path, filename) {
  const auth = getAuth();
  const res = await fetch(`${API}${path}`, { headers: { Authorization: `Bearer ${auth?.access_token}` } });
  if (!res.ok) throw new Error("Téléchargement impossible");
  const url = URL.createObjectURL(await res.blob());
  Object.assign(document.createElement("a"), { href: url, download: filename }).click();
  URL.revokeObjectURL(url);
}

// Variante qui renvoie aussi les champs supplémentaires d'une erreur (ex. ouverture_utc d'une salle, vérification de créneau) au lieu de lever une exception.
export async function apiRaw(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const auth = getAuth();
  if (auth?.access_token) headers.Authorization = `Bearer ${auth.access_token}`;
  if (body) headers["Content-Type"] = "application/json";
  try {
    const res = await fetch(`${API}${path}`, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) });
    let data = null;
    try { data = await res.json(); } catch {}
    return { ok: res.ok, status: res.status, data, message: data && typeof data.detail === "string" ? data.detail : res.ok ? "" : res.statusText };
  } catch {
    return { ok: false, status: 0, data: null, message: "Le serveur ne répond pas." };
  }
}
