from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def now():
    return datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    nom = Column(String(255), default="")
    mot_de_passe_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="candidat")  # candidat | recruteur | admin
    actif = Column(Boolean, default=True)
    date_creation = Column(DateTime, default=now)
    # --- profil ---
    telephone = Column(String(40), nullable=True)
    titre = Column(String(120), nullable=True)
    bio = Column(Text, nullable=True)
    ville = Column(String(120), nullable=True)
    photo = Column(String(300), nullable=True)            # /media/avatars/<uuid>.<ext>
    email_verifie = Column(Boolean, nullable=True, default=False)
    notif_email = Column(Boolean, nullable=True, default=True)
    alertes_offres = Column(Boolean, nullable=True, default=True)       # emails « une offre correspond à votre profil »
    derniere_connexion = Column(DateTime, nullable=True)


class Competence(Base):
    __tablename__ = "competences"
    id = Column(Integer, primary_key=True)
    nom_normalise = Column(String(120), unique=True, nullable=False)
    categorie = Column(String(60), default="Autre")
    alias = Column(JSONType, default=list)


class OffreCompetence(Base):
    __tablename__ = "offre_competences"
    offre_id = Column(Integer, ForeignKey("offres.id", ondelete="CASCADE"), primary_key=True)
    competence_id = Column(Integer, ForeignKey("competences.id"), primary_key=True)
    obligatoire = Column(Boolean, default=True)
    competence = relationship("Competence", lazy="joined")


class Offre(Base):
    __tablename__ = "offres"
    id = Column(Integer, primary_key=True)
    recruteur_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    titre = Column(String(200), nullable=False)
    description = Column(Text, default="")
    localisation = Column(String(120), default="")
    type_contrat = Column(String(40), default="CDI")
    niveau = Column(String(40), default="confirmé")
    experience_min_annees = Column(Integer, default=0)
    statut = Column(String(20), default="brouillon")  # brouillon | publiée | clôturée
    image = Column(String(300), nullable=True)         # /media/covers/<uuid>.<ext> (sinon couverture générée côté front)
    date_creation = Column(DateTime, default=now)
    competences = relationship("OffreCompetence", cascade="all, delete-orphan", lazy="joined")
    candidatures = relationship("Candidature", cascade="all, delete-orphan", back_populates="offre")
    recruteur = relationship("User", lazy="joined")


class Candidat(Base):
    __tablename__ = "candidats"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    nom = Column(String(255), default="")
    email = Column(String(255), default="")
    consentement_at = Column(DateTime, default=now)
    cvs = relationship("CV", cascade="all, delete-orphan", back_populates="candidat")


class CV(Base):
    __tablename__ = "cvs"
    id = Column(Integer, primary_key=True)
    candidat_id = Column(Integer, ForeignKey("candidats.id", ondelete="CASCADE"), nullable=False)
    chemin_fichier = Column(String(500), default="")
    nom_fichier = Column(String(255), default="")
    texte_brut = Column(Text, default="")
    donnees_extraites = Column(JSONType, default=dict)
    methode = Column(String(30), default="")
    statut_analyse = Column(String(20), default="en_attente")  # en_attente | en_cours | terminee | erreur
    erreur = Column(Text, default="")
    date_analyse = Column(DateTime, nullable=True)
    date_creation = Column(DateTime, default=now)
    # --- bibliothèque de CV du candidat ---
    titre = Column(String(150), nullable=True)
    source = Column(String(20), nullable=True, default="upload")        # upload | builder
    builder = Column(JSONType, nullable=True)                            # contenu de l'éditeur en ligne
    photo_extraite = Column(String(300), nullable=True)                  # photo détectée dans le fichier importé (/media/avatars/...)
    dans_bibliotheque = Column(Boolean, nullable=True, default=True)     # False = retiré de la bibliothèque mais conservé pour les candidatures envoyées
    candidat = relationship("Candidat", back_populates="cvs")
    candidatures = relationship("Candidature", cascade="all, delete-orphan", back_populates="cv")


class Candidature(Base):
    __tablename__ = "candidatures"
    __table_args__ = (UniqueConstraint("offre_id", "cv_id"),)
    id = Column(Integer, primary_key=True)
    offre_id = Column(Integer, ForeignKey("offres.id", ondelete="CASCADE"), nullable=False)
    cv_id = Column(Integer, ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False)
    score = Column(Float, nullable=True)
    explication = Column(JSONType, default=dict)
    statut = Column(String(20), default="nouveau")  # nouveau | présélectionné | entretien | rejeté | embauché
    historique = Column(JSONType, default=list)
    date_candidature = Column(DateTime, default=now)
    lettre_chemin = Column(String(500), nullable=True)
    lettre_nom = Column(String(255), nullable=True)
    message = Column(Text, nullable=True)
    offre = relationship("Offre", back_populates="candidatures")
    cv = relationship("CV", back_populates="candidatures")


class AuditLog(Base):
    """Journal d'accès aux données personnelles (RGPD). Aucune donnée personnelle en clair."""
    __tablename__ = "journal"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=True)
    action = Column(String(60))
    objet = Column(String(40))
    objet_id = Column(Integer, nullable=True)
    detail = Column(String(255), default="")
    date = Column(DateTime, default=now)


class LLMCache(Base):
    __tablename__ = "llm_cache"
    hash = Column(String(64), primary_key=True)
    payload = Column(JSONType)
    date = Column(DateTime, default=now)


class Parametre(Base):
    """Paramètres de la plateforme modifiables par l'administrateur (clé / valeur JSON)."""
    __tablename__ = "parametres"
    cle = Column(String(80), primary_key=True)
    valeur = Column(JSONType)


class EmailLog(Base):
    __tablename__ = "emails"
    id = Column(Integer, primary_key=True)
    destinataire = Column(String(255))
    sujet = Column(String(255))
    type = Column(String(40))
    statut = Column(String(20))          # envoyé | simulé | échec
    erreur = Column(String(500), default="")
    date = Column(DateTime, default=now)
