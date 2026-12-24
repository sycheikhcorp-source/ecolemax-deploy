# Déploiement ÉcoleMax sur Koyeb (gratuit)

## Le plus simple : le bouton « Deploy to Koyeb »

Ouvrir cette URL (tous les réglages sont déjà dans le lien) :

```
https://app.koyeb.com/deploy?type=git&repository=github.com/sycheikhcorp-source/ecolemax-deploy&branch=main&builder=dockerfile&dockerfile=Dockerfile&name=ecolemax&service_type=web&region=fra&ports=8000%3Bhttp%3B%2F&env%5BADMIN_PASSWORD%5D=ecolemax2026&env%5BDB_PATH%5D=%2Fapp%2Fecolemax.db&env%5BKEEPALIVE%5D=1&env%5BWEB_CONCURRENCY%5D=1&env%5BWEB_THREADS%5D=8
```

Puis cliquer **Deploy**. L'instance **Free** (512 Mo / 0,1 vCPU / 2 Go, région Frankfurt)
suffit pour 60 élèves : 1 worker × 8 threads, appels IA en I/O.

## URL du service

- Site : `https://ecolemax-flask-sycheikhcorp.koyeb.app`
- Espace élève : `https://ecolemax-flask-sycheikhcorp.koyeb.app/app`
- Tableau de bord admin : `https://ecolemax-flask-sycheikhcorp.koyeb.app/dashboard`
- Téléchargement APK : `https://ecolemax-flask-sycheikhcorp.koyeb.app/EcoleMax.apk`
- Mot de passe admin : `ecolemax2026`

## Point de vigilance : la mise en veille

L'instance gratuite s'endort après **1 h sans trafic** et se réveille en quelques secondes.
Le thread `keepalive()` de `app.py` ping `/health` toutes les 4 minutes (il lit
`KOYEB_PUBLIC_DOMAIN`, injectée par Koyeb) → l'instance ne s'endort pas pendant la période de test.
Voir `KEEPALIVE-KOYEB.md` pour un robot GitHub Actions en secours.

## Rebuild de l'APK

```
cd android-studio
./build_apk.sh https://ecolemax-flask-sycheikhcorp.koyeb.app
```

L'APK signé (même clé que 1.0.0 → 1.0.3, donc mise à jour par-dessus sans désinstaller)
est copié à la racine : `EcoleMax-1.0.4.apk` et `EcoleMax.apk`.
