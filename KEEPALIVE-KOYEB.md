# Empêcher Koyeb de s'endormir (instance gratuite : veille après 1 h sans trafic)

## Option A — le plus simple : l'application se réveille elle-même (déjà dans le code)
`app.py` lance un thread `keepalive()` qui appelle `https://<service>/health` toutes les 4 minutes
(variables `APP_URL`, `RENDER_EXTERNAL_URL`, `RENDER_SERVICE_URL` ou `KOYEB_PUBLIC_DOMAIN`).
Sur Koyeb, `KOYEB_PUBLIC_DOMAIN` est injectée automatiquement → rien à faire, l'état est visible
dans `/health` (clé `keepalive`).

## Option B — un robot GitHub qui ping toutes les 5 minutes (indépendant de l'application)
Le fichier `keepalive-koyeb.yml` (à la racine du dépôt) est prêt. GitHub refuse qu'un jeton sans
permission « workflow » crée un fichier sous `.github/workflows/` : il faut donc le créer à la main
(30 secondes) :

1. Ouvrir https://github.com/sycheikhcorp-source/ecolemax-deploy
2. **Add file ▸ Create new file**
3. Nom du fichier : `.github/workflows/keepalive.yml`
4. Coller tout le contenu de `keepalive-koyeb.yml`
5. **Commit changes**

Le robot tourne chez GitHub (aucun PC allumé) : toutes les 5 min il appelle `/health` 3 fois.
Vérification : onglet **Actions** du dépôt → « Keep-alive EcoleMax ».

## Option C — un moniteur externe gratuit
UptimeRobot / cron-job.org / Healthchecks.io : créer un monitor HTTP sur
`https://ecolemax-flask-sycheikhcorp.koyeb.app/health` toutes les 5 minutes.
