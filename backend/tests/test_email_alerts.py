from app.services import email_templates as t


def test_alerte_offre_contient_score_et_competences():
    subject, html, text = t.offer_match("Formol", "Sara Benali", {"titre": "Dev Python", "type_contrat": "CDI", "localisation": "Rabat"}, 78.4,
                                        ["Python", "Docker"], ["Redis"], "http://x/offres/1", "http://x/profil")
    assert "Dev Python" in subject and "78 %" in subject
    assert "Python" in html and "Redis" in html and "http://x/offres/1" in html and "Gérer mes alertes" in html


def test_email_recruteur_sans_nom_du_candidat():
    subject, html, text = t.new_application("Formol", "Nadia", "Dev Python", "0042", 81.2, True, True, "http://x/r/42")
    assert "0042" in html and "81 / 100" in html and "Lettre de motivation jointe" in html and "Message du candidat" in html
    assert "Sara" not in html and "Sara" not in text          # jugement sur pièces : pas de nom dans l'email


def test_contenu_utilisateur_echappe_dans_les_emails():
    _, html, _ = t.new_application("Formol", "<script>x</script>", "<b>Offre</b>", "1", None, False, False, "http://x")
    assert "<script>x</script>" not in html and "&lt;b&gt;Offre" in html


def test_seuil_dalerte_borne():
    from app.services import settings_store
    assert settings_store._coerce("seuil_alerte_offre", 250) == 100
    assert settings_store._coerce("seuil_alerte_offre", -5) == 0
    assert settings_store._coerce("alertes_offres_actives", 0) is False
