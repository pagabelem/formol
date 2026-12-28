// Service d'envoi d'emails de Formol : Nodemailer + Gmail SMTP (smtp.gmail.com, 587, STARTTLS).
// Le backend FastAPI compose les emails (HTML stylé) et appelle POST /send. Ce service ne fait que les expédier.
const http = require("http");
const nodemailer = require("nodemailer");

const { GMAIL_USER, MAILER_KEY, MAIL_FROM_NAME = "Formol", PORT = 3001 } = process.env;
const GMAIL_APP_PASSWORD = (process.env.GMAIL_APP_PASSWORD || "").replace(/\s+/g, ""); // Google affiche le mot de passe d'application avec des espaces

if (!GMAIL_USER || !GMAIL_APP_PASSWORD) console.warn("[mailer] GMAIL_USER / GMAIL_APP_PASSWORD manquants : les envois échoueront.");

const transporter = nodemailer.createTransport({
  host: "smtp.gmail.com",
  port: 587,
  secure: false,      // STARTTLS : la connexion démarre en clair puis passe en TLS
  requireTLS: true,   // refuse l'envoi si le passage en TLS échoue
  auth: { user: GMAIL_USER, pass: GMAIL_APP_PASSWORD },
});

const EMAIL_RX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const send = (res, code, body) => { res.writeHead(code, { "Content-Type": "application/json" }); res.end(JSON.stringify(body)); };

http.createServer((req, res) => {
  if (req.method === "GET" && req.url === "/health") return send(res, 200, { ok: true });
  if (req.method === "GET" && req.url === "/verify") {
    return transporter.verify().then(() => send(res, 200, { ok: true })).catch((e) => send(res, 502, { ok: false, error: e.message }));
  }
  if (req.method !== "POST" || req.url !== "/send") return send(res, 404, { error: "introuvable" });
  if (req.headers["x-mailer-key"] !== MAILER_KEY) return send(res, 401, { error: "clé invalide" });
  let raw = "";
  req.on("data", (c) => { raw += c; if (raw.length > 1_500_000) req.destroy(); });
  req.on("end", async () => {
    try {
      const { to, subject, html, text, attachments } = JSON.parse(raw);
      if (!EMAIL_RX.test(to || "") || !subject || !html) return send(res, 422, { error: "to, subject et html sont requis" });
      // pièces jointes optionnelles (ex. fichier calendrier .ics) : 3 maximum, texte uniquement, 200 Ko chacune
      const files = (Array.isArray(attachments) ? attachments : []).slice(0, 3)
        .filter((a) => a && typeof a.filename === "string" && typeof a.content === "string" && a.content.length < 200000)
        .map((a) => ({ filename: a.filename.replace(/[^\w.\-]/g, "_"), content: a.content, contentType: typeof a.contentType === "string" ? a.contentType : "text/plain" }));
      const info = await transporter.sendMail({ from: `"${MAIL_FROM_NAME}" <${GMAIL_USER}>`, to, subject, html, text, attachments: files });
      send(res, 200, { ok: true, id: info.messageId });
    } catch (e) { send(res, 502, { ok: false, error: e.message }); }
  });
}).listen(PORT, () => console.log(`[mailer] prêt sur :${PORT} (Gmail SMTP, STARTTLS 587)`));
