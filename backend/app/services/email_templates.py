"""Emails HTML stylés (mise en page en tableaux + styles en ligne : compatible Gmail, Outlook, mobile)."""
from html import escape

from ..config import settings

INK, MUTED, BG = "#16122B", "#6B6785", "#F3F1FA"


def _button(label: str, url: str, color: str) -> str:
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" style="margin:26px 0 8px"><tr><td style="border-radius:12px;background:{color}">'
            f'<a href="{escape(url)}" style="display:inline-block;padding:14px 28px;font:700 16px Arial,Helvetica,sans-serif;color:#ffffff;text-decoration:none">{escape(label)}</a>'
            f'</td></tr></table>')


def layout(brand: str, preheader: str, badge: str, color: str, title: str, body: str, cta: tuple | None = None, signature: str = "", footer: str = "") -> str:
    button = _button(cta[0], cta[1], color) if cta else ""
    return f"""<!doctype html><html lang="fr"><body style="margin:0;padding:0;background:{BG}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(preheader)}</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:{BG};padding:32px 12px"><tr><td align="center">
 <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width:600px;width:100%;background:#ffffff;border-radius:24px;overflow:hidden;border:1px solid #E3DFF2">
  <tr><td style="background:{color};padding:28px 36px">
    <div style="font:800 24px Georgia,serif;color:#ffffff;letter-spacing:-.3px">{escape(brand)}</div>
    <div style="margin-top:14px;display:inline-block;background:rgba(255,255,255,.2);color:#ffffff;font:700 13px Arial,sans-serif;padding:6px 14px;border-radius:99px">{escape(badge)}</div>
  </td></tr>
  <tr><td style="padding:34px 36px 10px;font:400 16px/1.6 Arial,Helvetica,sans-serif;color:{INK}">
    <h1 style="margin:0 0 16px;font:800 28px/1.15 Georgia,serif;color:{INK}">{title}</h1>
    {body}{button}
  </td></tr>
  <tr><td style="padding:12px 36px 32px;font:400 15px/1.6 Arial,sans-serif;color:{INK}">{escape(signature)}</td></tr>
  <tr><td style="background:#FAF9FE;padding:18px 36px;font:400 12px/1.5 Arial,sans-serif;color:{MUTED};border-top:1px solid #E3DFF2">{footer or "Vous recevez cet email car vous avez un compte " + escape(brand) + ". Si ce n'est pas vous, ignorez ce message."}</td></tr>
 </table>
</td></tr></table></body></html>"""


def first(nom: str) -> str:
    return escape((nom or "").split(" ")[0] or "Bonjour")


def p(txt: str) -> str:
    return f'<p style="margin:0 0 14px">{txt}</p>'


def activation(brand, nom, url, hours):
    body = p(f"Bonjour {first(nom)},") + p("Merci de rejoindre " + escape(brand) + ". Un dernier geste : confirmez votre adresse email pour activer votre compte.") + p(f'<span style="color:{MUTED}">Ce lien est valable {hours} heures.</span>')
    html = layout(brand, "Activez votre compte", "Bienvenue", "#5B3DF5", "Activez votre compte", body, ("Activer mon compte", url))
    return f"Activez votre compte {brand}", html, f"Bonjour {nom},\nActivez votre compte : {url}\nLien valable {hours} heures."


def reset(brand, nom, url, minutes, invitation=False):
    if invitation:
        title, badge, intro = "Votre compte est prêt", "Invitation", f"Un compte {escape(brand)} vient d'être créé pour vous. Choisissez votre mot de passe pour commencer."
        subject = f"Votre invitation sur {brand}"
    else:
        title, badge, intro = "Choisissez un nouveau mot de passe", "Sécurité", "Vous (ou quelqu'un d'autre) avez demandé la modification de votre mot de passe."
        subject = f"Modification de votre mot de passe {brand}"
    body = p(f"Bonjour {first(nom)},") + p(intro) + p(f'<span style="color:{MUTED}">Le lien est valable {minutes} minutes et ne peut servir qu\'une fois. Si vous n\'êtes pas à l\'origine de cette demande, ignorez cet email : votre mot de passe actuel reste valide.</span>')
    html = layout(brand, title, badge, "#16122B", title, body, ("Choisir mon mot de passe", url))
    return subject, html, f"Bonjour {nom},\n{title} : {url}\nValable {minutes} minutes."


STATUS = {
    "nouveau": dict(color="#5B3DF5", badge="Candidature reçue", subject="Nous avons bien reçu votre candidature", title="Candidature bien reçue",
                    lines=["Merci d'avoir postulé : votre dossier est entre de bonnes mains.", "Nous analysons votre CV et un recruteur reviendra vers vous. Vous suivez chaque étape depuis votre espace."]),
    "présélectionné": dict(color="#7C3AED", badge="Présélectionné·e", subject="Bonne nouvelle : votre candidature est présélectionnée", title="Votre profil a retenu notre attention",
                           lines=["Votre candidature fait partie de la sélection pour la suite du processus.", "Nous revenons très vite vers vous pour la prochaine étape."]),
    "entretien": dict(color="#0891B2", badge="Entretien", subject="Invitation à un entretien", title="Nous aimerions échanger avec vous",
                      lines=["Votre parcours nous a convaincus : nous souhaitons vous rencontrer.", "Un membre de l'équipe vous contactera pour fixer un créneau. Préparez vos questions, c'est aussi votre moment pour nous découvrir."]),
    "rejeté": dict(color="#64748B", badge="Réponse à votre candidature", subject="Suite donnée à votre candidature", title="Merci pour votre candidature",
                   lines=["Après étude attentive, nous ne donnerons pas suite à votre candidature pour ce poste. Cette décision ne remet pas en cause la qualité de votre parcours : d'autres candidats correspondaient davantage aux critères précis recherchés.",
                          "Nous vous encourageons à consulter nos autres offres et à postuler à nouveau. Votre CV reste disponible dans votre espace."]),
    "embauché": dict(color="#059669", badge="Félicitations", subject="Félicitations, bienvenue dans l'équipe !", title="Bienvenue dans l'équipe !",
                     lines=["Nous sommes ravis de vous confirmer que votre candidature est retenue.", "L'équipe vous contactera très prochainement pour finaliser les démarches. Encore bravo !"]),
}


def status_mail(statut, nom, offre, brand, message="", signature=""):
    c = STATUS.get(statut) or STATUS["nouveau"]
    body = p(f"Bonjour {first(nom)},") + p(f'À propos de votre candidature pour <b>{escape(offre)}</b> :')
    body += "".join(p(l) for l in c["lines"])
    if message.strip():
        body += (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:18px 0"><tr>'
                 f'<td style="border-left:4px solid {c["color"]};background:#FAF9FE;padding:14px 18px;border-radius:0 12px 12px 0;font:italic 400 15px/1.6 Georgia,serif;color:{INK}">'
                 f'<div style="font:700 12px Arial,sans-serif;color:{MUTED};margin-bottom:6px;font-style:normal">Message du recruteur</div>{escape(message.strip()).replace(chr(10), "<br>")}</td></tr></table>')
    html = layout(brand, c["subject"], c["badge"], c["color"], c["title"], body, ("Suivre ma candidature", f"{settings.FRONTEND_URL}/mon-espace"), signature)
    text = f"Bonjour {nom},\n{c['title']} ({offre}).\n" + "\n".join(c["lines"]) + (f"\n\nMessage du recruteur :\n{message}" if message.strip() else "") + f"\n\n{settings.FRONTEND_URL}/mon-espace"
    return c["subject"], html, text


def offer_match(brand, nom, offre: dict, score: float, presentes: list, manquantes: list, offer_url: str, profile_url: str, signature=""):
    """Alerte candidat : une offre fraîchement publiée correspond à son CV."""
    color = "#059669" if score >= 75 else "#5B3DF5"
    chips = lambda items, bg, fg: "".join(f'<span style="display:inline-block;margin:0 6px 6px 0;padding:3px 11px;border-radius:99px;background:{bg};color:{fg};font:600 13px Arial,sans-serif">{escape(i)}</span>' for i in items)
    meta = " · ".join(x for x in (offre.get("type_contrat"), offre.get("localisation")) if x)
    box = (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:6px 0 18px;border:1px solid #E3DFF2;border-radius:16px"><tr><td style="padding:20px 22px">'
           f'<div style="font:700 12px Arial,sans-serif;color:{MUTED}">NOUVELLE OFFRE</div>'
           f'<div style="font:800 22px/1.2 Georgia,serif;color:{INK};margin:4px 0">{escape(offre["titre"])}</div>'
           f'<div style="font:400 14px Arial,sans-serif;color:{MUTED}">{escape(meta)}</div>'
           f'<div style="margin-top:14px;display:inline-block;background:{color};color:#fff;font:800 15px Arial,sans-serif;padding:8px 16px;border-radius:99px">Compatibilité estimée : {round(score)} %</div>'
           f'</td></tr></table>')
    body = p(f"Bonjour {first(nom)},") + p("Une offre vient d'être publiée et <b>elle semble correspondre à votre CV</b>. Vous pouvez la consulter avant les autres candidats.") + box
    if presentes:
        body += p('<b>Vos compétences qui correspondent</b>') + f'<div style="margin-bottom:10px">{chips(presentes[:8], "#E8F9B8", INK)}</div>'
    if manquantes:
        body += p('<b>À vérifier</b> : demandées mais absentes de votre CV') + f'<div>{chips(manquantes[:5], "#FFE3EC", "#9F1239")}</div>'
    body += p(f'<span style="color:{MUTED};font-size:13px">Estimation automatique à partir de votre CV : elle aide à choisir, elle ne décide pas de l\'issue d\'une candidature.</span>')
    footer = f'Vous recevez cette alerte car elle est activée dans votre profil. <a href="{escape(profile_url)}" style="color:{MUTED}">Gérer mes alertes</a>.'
    html = layout(brand, f"{offre['titre']} : {round(score)} % de compatibilité", "Offre pour vous", color, "Une offre pourrait vous plaire", body, ("Voir l'offre et postuler", offer_url), signature, footer)
    return f"Offre pour vous : {offre['titre']} ({round(score)} % de compatibilité)", html, f"Bonjour {nom},\nUne nouvelle offre correspond à votre profil : {offre['titre']} ({round(score)} %).\n{offer_url}\nGérer mes alertes : {profile_url}"


def new_application(brand, nom, offre_titre: str, numero: str, score, has_letter: bool, has_message: bool, url: str, signature=""):
    """Notification recruteur : nouvelle candidature. Le nom du candidat n'est volontairement pas dans l'email (jugement sur pièces)."""
    items = []
    if score is not None:
        items.append(f"Score de compatibilité : <b>{round(score)} / 100</b>")
    else:
        items.append("Analyse du CV en cours : le score sera visible dans quelques secondes")
    if has_letter:
        items.append("Lettre de motivation jointe")
    if has_message:
        items.append("Message du candidat")
    lis = "".join(f'<li style="margin-bottom:6px">{i}</li>' for i in items)
    body = (p(f"Bonjour {first(nom)},") + p(f"Un nouveau dossier vient d'arriver pour votre offre <b>{escape(offre_titre)}</b>.")
            + f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:6px 0 14px;background:#FAF9FE;border-radius:14px"><tr><td style="padding:16px 20px">'
              f'<div style="font:800 20px Georgia,serif;color:{INK}">Spécimen n° {escape(numero)}</div><ul style="margin:10px 0 0;padding-left:18px;font:400 15px Arial,sans-serif;color:{INK}">{lis}</ul></td></tr></table>'
            + p(f'<span style="color:{MUTED};font-size:13px">Le nom du candidat n\'apparaît pas dans cet email : vous le révélez dans l\'application si nécessaire.</span>'))
    html = layout(brand, f"Nouvelle candidature pour {offre_titre}", "Nouvelle candidature", "#5B3DF5", "Un nouveau candidat a postulé", body, ("Ouvrir le dossier", url), signature,
                  "Vous recevez cet email car vous êtes responsable de cette offre. Vous pouvez désactiver les notifications dans votre profil.")
    return f"Nouvelle candidature : {offre_titre}", html, f"Bonjour {nom},\nNouvelle candidature (spécimen n° {numero}) pour {offre_titre}.\n{url}"


# ---------- v3 : entretiens vidéo, messagerie, newsletter ----------
def _card(rows: list[tuple[str, str]], color: str) -> str:
    cells = "".join(f'<tr><td style="padding:5px 0;font:700 12px Arial,sans-serif;color:{MUTED};width:110px;vertical-align:top">{escape(k)}</td><td style="padding:5px 0;font:400 15px/1.4 Arial,sans-serif;color:{INK}">{v}</td></tr>' for k, v in rows)
    return (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:10px 0 16px;border-left:4px solid {color};background:#FAF9FE;border-radius:0 14px 14px 0">'
            f'<tr><td style="padding:14px 18px"><table role="presentation" width="100%" cellspacing="0" cellpadding="0">{cells}</table></td></tr></table>')


def _quote(message: str, color: str, label: str) -> str:
    if not (message or "").strip():
        return ""
    return (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 14px"><tr><td style="border-left:4px solid {color};padding:10px 16px;font:italic 400 15px/1.6 Georgia,serif;color:{INK}">'
            f'<div style="font:700 12px Arial,sans-serif;color:{MUTED};font-style:normal;margin-bottom:4px">{escape(label)}</div>{escape(message.strip()).replace(chr(10), "<br>")}</td></tr></table>')


def interview_proposal(brand, nom, offre, titre, quand, duree, message, recruteur, url, signature=""):
    color = "#0891B2"
    body = (p(f"Bonjour {first(nom)},") + p(f"{escape(recruteur or 'Le recruteur')} vous propose un <b>entretien vidéo</b> pour votre candidature à <b>{escape(offre)}</b>.")
            + _card([("Entretien", escape(titre)), ("Quand", escape(quand)), ("Durée", f"{duree} minutes"), ("Lieu", "Visioconférence intégrée à la plateforme")], color)
            + _quote(message, color, "Message du recruteur") + p("Confirmez, refusez ou proposez un autre créneau en un clic. Le lien de la visioconférence vous sera envoyé une fois le rendez-vous confirmé."))
    html = layout(brand, f"Proposition d'entretien : {quand}", "Proposition d'entretien", color, "Un entretien vous est proposé", body, ("Répondre à la proposition", url), signature)
    return f"Proposition d'entretien : {offre}", html, f"Bonjour {nom},\nEntretien proposé pour {offre} : {quand} ({duree} min).\nRépondre : {url}"


def interview_link(brand, nom, offre, titre, quand, duree, message, url, signature=""):
    color = "#059669"
    body = (p(f"Bonjour {first(nom)},") + p(f"Votre entretien pour <b>{escape(offre)}</b> est confirmé. Voici le lien pour le rejoindre.")
            + _card([("Entretien", escape(titre)), ("Quand", escape(quand)), ("Durée", f"{duree} minutes")], color) + _quote(message, color, "Message du recruteur")
            + p(f'<span style="color:{MUTED}">La salle ouvre quelques minutes avant l\'heure prévue. Vérifiez votre caméra et votre micro, et connectez-vous depuis un endroit calme. Un fichier calendrier est joint à cet email.</span>'))
    html = layout(brand, f"Votre entretien : {quand}", "Entretien confirmé", color, "Rejoignez votre entretien", body, ("Rejoindre l'entretien", url), signature)
    return f"Votre entretien vidéo : {quand}", html, f"Bonjour {nom},\nEntretien pour {offre} : {quand} ({duree} min).\nRejoindre : {url}"


def interview_notice(brand, nom, badge, color, title, intro, rows, message, label, url, signature=""):
    """Email générique d'événement d'entretien (annulation, reprogrammation, réponse du candidat, réouverture...)."""
    body = p(f"Bonjour {first(nom)},") + p(intro) + (_card(rows, color) if rows else "") + _quote(message, color, "Message")
    html = layout(brand, title, badge, color, title, body, (label, url) if url else None, signature)
    return title, html, f"Bonjour {nom},\n{title}\n{intro}\n{url or ''}"


def chat_message(brand, nom, offre, n, url, signature=""):
    color = "#5B3DF5"
    body = p(f"Bonjour {first(nom)},") + p(f"Vous avez <b>{n} nouveau{'x' if n > 1 else ''} message{'s' if n > 1 else ''}</b> à propos de <b>{escape(offre)}</b>.") + p(f'<span style="color:{MUTED}">Pour protéger vos échanges, le contenu n\'est pas affiché dans cet email. Vous ne recevrez pas plus d\'un email toutes les 15 minutes par conversation.</span>')
    html = layout(brand, f"{n} nouveau(x) message(s)", "Nouveau message", color, "Vous avez un nouveau message", body, ("Lire le message", url), signature)
    return f"Nouveau message : {offre}", html, f"Bonjour {nom},\n{n} nouveau(x) message(s) à propos de {offre}.\n{url}"


def newsletter_confirm(brand, url):
    color = "#5B3DF5"
    body = p("Bonjour,") + p(f"Vous avez demandé à recevoir les nouveautés de <b>{escape(brand)}</b> : nouvelles offres et histoires de recrutements réussis. Confirmez votre adresse pour finaliser l'inscription.") + p(f'<span style="color:{MUTED}">Si vous n\'êtes pas à l\'origine de cette demande, ignorez cet email : vous ne recevrez rien.</span>')
    html = layout(brand, "Confirmez votre inscription", "Newsletter", color, "Confirmez votre inscription", body, ("Confirmer mon inscription", url), "", "Vous recevez cet email suite à une demande d'abonnement sur notre site.")
    return f"Confirmez votre inscription à {brand}", html, f"Confirmez votre inscription : {url}"


def newsletter(brand, sujet, intro, offres: list, succes: dict | None, offers_url: str, unsub_url: str | None, signature=""):
    color = "#5B3DF5"
    body = p(escape(intro).replace("\n", "<br>")) if intro.strip() else ""
    if offres:
        body += f'<h2 style="margin:20px 0 8px;font:800 20px Georgia,serif;color:{INK}">Nouvelles offres</h2>'
        for o in offres:
            chips = "".join(f'<span style="display:inline-block;margin:0 5px 5px 0;padding:2px 10px;border-radius:99px;background:#EFEBFF;color:#5B3DF5;font:600 12px Arial,sans-serif">{escape(c)}</span>' for c in o["competences"][:5])
            body += (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 10px;border:1px solid #E3DFF2;border-radius:14px"><tr><td style="padding:14px 18px">'
                     f'<div style="font:800 17px Georgia,serif;color:{INK}">{escape(o["titre"])}</div><div style="font:400 13px Arial,sans-serif;color:{MUTED};margin:2px 0 8px">{escape(" · ".join(x for x in (o["type_contrat"], o["localisation"]) if x))}</div>{chips}'
                     f'<div style="margin-top:8px"><a href="{escape(o["url"])}" style="font:700 14px Arial,sans-serif;color:{color};text-decoration:none">Voir l\'offre et postuler →</a></div></td></tr></table>')
    if succes and (succes["total"] or succes["temoignages"]):
        body += f'<h2 style="margin:22px 0 8px;font:800 20px Georgia,serif;color:{INK}">Ils ont été retenus</h2>'
        if succes["total"]:
            body += p(f"<b>{succes['total']} candidat{'s ont' if succes['total'] > 1 else ' a'} été retenu{'s' if succes['total'] > 1 else ''}</b> par nos recruteurs récemment" + (" : " + ", ".join(f"{n} pour {escape(t)}" for t, n in succes["par_offre"][:4]) if succes["par_offre"] else "") + ".")
        for t in succes["temoignages"]:
            body += _quote(f"{t['prenom']} a été retenu·e pour le poste « {t['offre']} ». Bravo !", "#059669", "Témoignage (avec l'accord de la personne)")
    footer = (f'Vous recevez cet email car vous êtes abonné à notre newsletter. <a href="{escape(unsub_url)}" style="color:{MUTED}">Se désabonner</a>.' if unsub_url
              else "Aperçu : le lien de désinscription sera présent dans l'email envoyé aux abonnés.")
    html = layout(brand, sujet, "Newsletter", color, escape(sujet), body, ("Voir toutes les offres", offers_url), signature, footer)
    return sujet, html, f"{sujet}\n\n{intro}\n\n" + "\n".join(f"- {o['titre']} : {o['url']}" for o in offres) + f"\n\n{offers_url}" + (f"\nSe désabonner : {unsub_url}" if unsub_url else "")
