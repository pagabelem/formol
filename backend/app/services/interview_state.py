"""Machine à états des entretiens. Les transitions sont validées côté serveur, par état ET par rôle de l'acteur."""

PROPOSE, CONFIRME, REFUSE, REPROG, LIEN, EN_COURS, TERMINE, DECISION, ANNULE, ABSENCE = (
    "PROPOSE", "CONFIRME", "REFUSE", "REPROGRAMMATION", "LIEN_ENVOYE", "EN_COURS", "TERMINE", "DECISION", "ANNULE", "ABSENCE_CANDIDAT")
ALL = (PROPOSE, CONFIRME, REFUSE, REPROG, LIEN, EN_COURS, TERMINE, DECISION, ANNULE, ABSENCE)
ACTIFS = (PROPOSE, CONFIRME, LIEN, EN_COURS)          # états qui occupent réellement le créneau (anti double réservation)
LABELS = {PROPOSE: "Proposé", CONFIRME: "Confirmé", REFUSE: "Refusé", REPROG: "Reprogrammation demandée", LIEN: "Lien envoyé", EN_COURS: "En cours",
          TERMINE: "Terminé", DECISION: "Décision prise", ANNULE: "Annulé", ABSENCE: "Absence du candidat"}

TRANSITIONS = {
    PROPOSE: {CONFIRME, REFUSE, REPROG, ANNULE, PROPOSE},
    CONFIRME: {LIEN, PROPOSE, ANNULE},
    REFUSE: {PROPOSE, ANNULE},
    REPROG: {PROPOSE, ANNULE},
    LIEN: {EN_COURS, ABSENCE, PROPOSE, ANNULE},
    EN_COURS: {TERMINE, ABSENCE},
    TERMINE: {DECISION},
    ABSENCE: {DECISION, PROPOSE},
    ANNULE: set(),
    DECISION: {TERMINE},                               # uniquement par l'administrateur (réouverture tracée)
}
ACTOR = {
    "candidat": {(PROPOSE, CONFIRME), (PROPOSE, REFUSE), (PROPOSE, REPROG), (LIEN, EN_COURS)},
    "recruteur": {(a, b) for a, bs in TRANSITIONS.items() for b in bs if a != DECISION and (a, b) not in {(PROPOSE, CONFIRME), (PROPOSE, REFUSE), (PROPOSE, REPROG)}},
    "admin": {(DECISION, TERMINE)},
}


class TransitionError(Exception):
    pass


def check(de: str, vers: str, role: str) -> None:
    if de not in ALL or vers not in ALL:
        raise TransitionError("État inconnu")
    if vers not in TRANSITIONS[de]:
        raise TransitionError(f"Transition impossible : {LABELS[de]} vers {LABELS[vers]}")
    if (de, vers) not in ACTOR.get(role, set()):
        raise TransitionError(f"Ce changement d'état n'est pas autorisé pour votre rôle ({role})")
