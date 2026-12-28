"""Alertes par email : quand une offre est publiée, les candidats dont le CV correspond sont prévenus."""
from ..config import settings
from ..database import SessionLocal
from ..models import CV, Candidat, Offre, User
from . import email_templates, emailer, matching, notifier, settings_store

MAX_ALERTS = 500          # garde-fou par publication


def notify_offer_published(offre_id: int) -> int:
    """À lancer dans un thread : calcule la compatibilité avec le dernier CV analysé de chaque candidat et envoie l'alerte au-dessus du seuil."""
    db = SessionLocal()
    sent = 0
    try:
        offre = db.get(Offre, offre_id)
        cfg = settings_store.all_settings(db)
        if not offre or offre.statut != "publiée" or not cfg["alertes_offres_actives"]:
            return 0
        weights, threshold = settings_store.weights(db), cfg["seuil_alerte_offre"]
        info = {"titre": offre.titre, "type_contrat": offre.type_contrat, "localisation": offre.localisation}
        users = db.query(User).filter(User.role == "candidat", User.actif.is_(True)).all()
        for u in users:
            if sent >= MAX_ALERTS:
                break
            if u.email_verifie is False or u.alertes_offres is False:
                continue
            cand = db.query(Candidat).filter(Candidat.user_id == u.id).first()
            if not cand:
                continue
            cv = (db.query(CV).filter(CV.candidat_id == cand.id, CV.dans_bibliotheque.is_(True), CV.statut_analyse == "terminee")
                  .order_by(CV.date_creation.desc(), CV.id.desc()).first())
            if not cv or not cv.donnees_extraites:
                continue
            r = matching.compute(cv.donnees_extraites, offre, weights)
            if r["score"] < threshold:
                continue
            notifier.notify(u.id, "offre_compatible", f"Offre pour vous : {offre.titre}", f"Compatibilité estimée {round(r['score'])} %", f"/offres/{offre.id}", cle=f"offre:{offre.id}")
            if u.notif_email is False:        # la notification interne est envoyée, l'email respecte la préférence du candidat
                sent += 1
                continue
            subject, html, text = email_templates.offer_match(
                cfg["nom_site"], u.nom, info, r["score"], r["competences_presentes"], r["competences_manquantes"],
                f"{settings.FRONTEND_URL}/offres/{offre.id}", f"{settings.FRONTEND_URL}/profil", cfg["signature_email"])
            emailer.send_sync(u.email, subject, html, text, "alerte_offre")
            sent += 1
        return sent
    finally:
        db.close()
