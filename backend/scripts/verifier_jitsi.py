"""Vérifie la configuration Jitsi SANS rien modifier : génère un jeton recruteur et un jeton candidat avec VOS variables d'environnement,
contrôle leurs claims, et teste l'accessibilité HTTPS de l'instance (external_api.js).

  cd backend && python -m scripts.verifier_jitsi
Ne s'attache jamais à la salle : le test des droits de modération se fait avec deux navigateurs (voir docs/ENTRETIENS_JITSI.md, étape 6).
"""
import ssl
import sys
import urllib.request
from datetime import datetime, timedelta

import jwt

from app.config import settings
from app.services import jitsi


def main() -> int:
    if not jitsi.configured():
        print("JITSI_DOMAIN / JITSI_APP_ID / JITSI_APP_SECRET ne sont pas tous définis dans l'environnement.")
        return 2
    room, end = jitsi.new_room(), datetime.utcnow() + timedelta(hours=1)
    for role, moderator in (("recruteur", True), ("candidat", False)):
        tok = jitsi.build_token(room=room, user_id=1, name=role, moderator=moderator, window_end=end)
        c = jwt.decode(tok, settings.JITSI_APP_SECRET, algorithms=["HS256"], audience=settings.JITSI_JWT_AUD or settings.JITSI_APP_ID)
        u = c["context"]["user"]
        assert c["iss"] == settings.JITSI_APP_ID and c["sub"] == settings.JITSI_JWT_SUB and c["room"] == room
        assert c["moderator"] is moderator and u["moderator"] == ("true" if moderator else "false") and u["affiliation"] == ("owner" if moderator else "member")
        print(f"[OK] jeton {role:9} : moderator={c['moderator']}, affiliation={u['affiliation']}, sub={c['sub']}, expire dans {c['exp'] - c['nbf'] - 10} s")
    url = f"https://{settings.JITSI_DOMAIN}/external_api.js"
    try:
        with urllib.request.urlopen(url, timeout=8, context=ssl.create_default_context()) as r:
            print(f"[OK] {url} accessible (HTTP {r.status})")
    except Exception as exc:
        print(f"[!!] {url} inaccessible : {exc}\n     Vérifiez que Jitsi tourne, l'IP/le port, et que son certificat (mkcert) est approuvé par CETTE machine.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
