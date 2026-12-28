1. Démarrer Jitsi Formol
Démarre d’abord Docker Desktop et attends que le moteur soit actif.

Dans PowerShell :
Set-Location "C:\Users\lenovo\Desktop\SUPMTI\IISI5\Projet Finale Examen Logiciel Avancée et Microservice\formol-jitsi"

docker compose up -d


Vérifie que les conteneurs Jitsi sont démarrés :
docker compose ps


Jitsi devrait être accessible à :

https://192.168.11.102:9443
2. Démarrer l’application Formol
Dans le même PowerShell, exécute :
Set-Location "C:\Users\lenovo\Desktop\SUPMTI\IISI5\Projet Finale Examen Logiciel Avancée et Microservice\formol"
docker compose up -d


Vérifie les services :
docker compose ps


Ton application devrait être accessible à :
- Formol : http://localhost:3000
- API backend : http://localhost:8000/docs
3. Les commandes à retenir
À exécuter chaque fois que tu veux démarrer tes projets.
Projet	Commande
Jitsi Formol	docker compose up -d dans formol-jitsi
Formol	docker compose up -d dans formol

Tu peux utiliser un seul PowerShell, en changeant de dossier avec Set-Location.
4. Arrêter les projets quand tu as terminé
Dans le dossier formol :
docker compose stop


Puis dans formol-jitsi :
docker compose stop


stop arrête les conteneurs sans supprimer les données ni la configuration. La prochaine fois, tu pourras simplement relancer docker compose up -d.

Important : ne lance pas docker compose down -v, car l’option -v peut supprimer les volumes de données de tes services.