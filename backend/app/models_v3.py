"""Tables v3 : notifications, newsletter, entretiens vidéo, messagerie, disponibilités.

IMPORTANT : ces tables sont volontairement EXCLUES de la création automatique au démarrage (voir main.py : V3_TABLES).
Elles sont créées uniquement par `python -m app.migrate_v3 --apply`, après relecture du SQL (migrations/v3_notifications_entretiens.sql).
Aucune colonne n'est ajoutée aux tables existantes. Dates : UTC naïf, comme le reste de l'application.
"""
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Integer, SmallInteger, String, Text

from .database import Base
from .models import now

V3_TABLES = {"notifications", "abonnes_newsletter", "newsletter_envois", "preferences_utilisateur", "disponibilites_recurrentes", "indisponibilites",
             "entretiens", "entretien_historique", "entretien_presences", "conversations", "messages", "conversation_lectures"}


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(40), nullable=False)
    titre = Column(String(200), nullable=False)
    corps = Column(Text, nullable=False, default="")
    lien = Column(String(300), nullable=False, default="")
    cle = Column(String(80), nullable=True)               # regroupe les événements similaires (ex. messages d'une même conversation)
    compteur = Column(Integer, nullable=False, default=1)
    lu = Column(Boolean, nullable=False, default=False)
    date_creation = Column(DateTime, nullable=False, default=now)
    date_lecture = Column(DateTime, nullable=True)


class Abonne(Base):
    __tablename__ = "abonnes_newsletter"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), nullable=False, unique=True)
    confirme = Column(Boolean, nullable=False, default=False)     # double opt-in : confirmé par clic dans l'email
    actif = Column(Boolean, nullable=False, default=True)
    date_creation = Column(DateTime, nullable=False, default=now)
    date_confirmation = Column(DateTime, nullable=True)
    date_desinscription = Column(DateTime, nullable=True)


class NewsletterEnvoi(Base):
    __tablename__ = "newsletter_envois"
    id = Column(Integer, primary_key=True)
    admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sujet = Column(String(200), nullable=False)
    nb_destinataires = Column(Integer, nullable=False, default=0)
    nb_echecs = Column(Integer, nullable=False, default=0)
    date = Column(DateTime, nullable=False, default=now)


class Preference(Base):
    __tablename__ = "preferences_utilisateur"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    fuseau = Column(String(64), nullable=False, default="UTC")
    temoignage_ok = Column(Boolean, nullable=False, default=False)   # accepte d'apparaître (prénom + poste) dans les emails « ils ont été retenus »


class DisponibiliteRecurrente(Base):
    __tablename__ = "disponibilites_recurrentes"
    __table_args__ = (CheckConstraint("jour_semaine BETWEEN 0 AND 6"), CheckConstraint("debut_min BETWEEN 0 AND 1439"), CheckConstraint("fin_min BETWEEN 1 AND 1440"), CheckConstraint("fin_min > debut_min"))
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    jour_semaine = Column(SmallInteger, nullable=False)       # 0 = lundi
    debut_min = Column(SmallInteger, nullable=False)          # minutes depuis minuit, heure LOCALE de l'utilisateur
    fin_min = Column(SmallInteger, nullable=False)


class Indisponibilite(Base):
    __tablename__ = "indisponibilites"
    __table_args__ = (CheckConstraint("fin_utc > debut_utc"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    debut_utc = Column(DateTime, nullable=False)
    fin_utc = Column(DateTime, nullable=False)
    motif = Column(String(200), nullable=False, default="")


class Entretien(Base):
    __tablename__ = "entretiens"
    __table_args__ = (CheckConstraint("duree_min BETWEEN 10 AND 240"), CheckConstraint("decision IN ('retenu','rejete')"))
    id = Column(Integer, primary_key=True)
    candidature_id = Column(Integer, ForeignKey("candidatures.id", ondelete="CASCADE"), nullable=False, index=True)
    recruteur_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    second_recruteur_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    titre = Column(String(200), nullable=False)
    message = Column(Text, nullable=False, default="")
    debut_utc = Column(DateTime, nullable=False, index=True)
    duree_min = Column(Integer, nullable=False)
    fuseau_organisateur = Column(String(64), nullable=False, default="UTC")
    statut = Column(String(30), nullable=False, default="PROPOSE")
    salle = Column(String(80), nullable=False, unique=True)   # emploi-<uuid4> : imprévisible, jamais exposé comme lien Jitsi brut
    reponse_message = Column(Text, nullable=True)             # message du candidat (refus / proposition d'un autre créneau)
    creneau_propose_utc = Column(DateTime, nullable=True)
    lien_envoye_at = Column(DateTime, nullable=True)
    confirme_at = Column(DateTime, nullable=True)
    termine_at = Column(DateTime, nullable=True)
    decision = Column(String(10), nullable=True)
    decision_motif = Column(Text, nullable=True)              # INTERNE : jamais renvoyé au candidat
    decision_message = Column(Text, nullable=True)
    decision_at = Column(DateTime, nullable=True)
    decision_par = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision_verrouillee = Column(Boolean, nullable=False, default=False)
    date_creation = Column(DateTime, nullable=False, default=now)
    date_maj = Column(DateTime, nullable=False, default=now)


class EntretienHistorique(Base):
    __tablename__ = "entretien_historique"
    id = Column(Integer, primary_key=True)
    entretien_id = Column(Integer, ForeignKey("entretiens.id", ondelete="CASCADE"), nullable=False, index=True)
    de_statut = Column(String(30), nullable=True)
    vers_statut = Column(String(30), nullable=False)
    par_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    detail = Column(String(300), nullable=False, default="")
    date = Column(DateTime, nullable=False, default=now)


class EntretienPresence(Base):
    """Présence minimale (entrée / sortie) : aucune donnée audio ou vidéo, aucun enregistrement."""
    __tablename__ = "entretien_presences"
    id = Column(Integer, primary_key=True)
    entretien_id = Column(Integer, ForeignKey("entretiens.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)
    entree_at = Column(DateTime, nullable=False, default=now)
    sortie_at = Column(DateTime, nullable=True)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (CheckConstraint("statut IN ('ouverte','cloturee')"),)
    id = Column(Integer, primary_key=True)
    candidature_id = Column(Integer, ForeignKey("candidatures.id", ondelete="CASCADE"), nullable=False, unique=True)
    ouverte_par = Column(Integer, ForeignKey("users.id"), nullable=False)
    statut = Column(String(12), nullable=False, default="ouverte")
    date_creation = Column(DateTime, nullable=False, default=now)
    date_maj = Column(DateTime, nullable=False, default=now)
    dernier_email_candidat = Column(DateTime, nullable=True)      # temporisation des emails : 1 toutes les 15 minutes par conversation
    dernier_email_recruteur = Column(DateTime, nullable=True)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (CheckConstraint("role IN ('recruteur','candidat','admin')"),)
    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    auteur_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(String(12), nullable=False)
    contenu = Column(Text, nullable=False)
    date = Column(DateTime, nullable=False, default=now)
    signale = Column(Boolean, nullable=False, default=False)
    signale_par = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    signale_motif = Column(String(300), nullable=True)
    masque = Column(Boolean, nullable=False, default=False)       # modération : contenu masqué par l'administrateur


class ConversationLecture(Base):
    __tablename__ = "conversation_lectures"
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    dernier_lu_id = Column(Integer, nullable=False, default=0)
