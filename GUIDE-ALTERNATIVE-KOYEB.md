# ÉcoleMax — Serveur de secours Koyeb (toujours actif, sans mise en veille)

> Render fonctionne à nouveau (Gunicorn, vérifié le 23/12/2026).
> Ce guide sert à basculer sur **Koyeb** si Render tombe, rame ou remet le service en veille.
> Le dépôt est déjà prêt : `Dockerfile` + `requirements.txt` + `koyeb.json`.

---

## 1. Pourquoi Koyeb

| Critère | Render (gratuit) | **Koyeb (gratuit)** | PythonAnywhere (gratuit) |
|---|---|---|---|
| Mise en veille | 15 min d'inactivité | **jamais** | jamais |
| Redéploiement auto (Git) | instable (a bloqué 15 j) | **fiable** | manuel |
| Internet sortant (IA Gemini/OVH) | ✅ | **✅** | ❌ (liste blanche) |
| RAM / CPU | 512 Mo / 0,1 vCPU | 512 Mo / 0,1 vCPU | 512 Mo |
| Dockerfile | ✅ | **✅** | ❌ |
| Carte bancaire | non | non | non |

➡️ Koyeb = seul candidat gratuit qui **ne dort jamais** ET **laisse parler l'IA**.

---

## 2. Déploiement en 1 clic

Ouvrir cette URL, se connecter avec GitHub, cliquer **Deploy** :

```
https://app.koyeb.com/deploy?type=git&builder=docker&repository=github.com/sycheikhcorp-source/ecolemax-deploy&branch=main&name=ecolemax&ports=8000;http;/&env[ADMIN_PASSWORD]=ecolemax2026&env[DB_PATH]=/app/ecolemax.db
```

Réglages à vérifier dans l'écran de déploiement :

- **Builder** : Dockerfile (détecté automatiquement)
- **Instance** : `Free` / `eco-nano` (0,1 vCPU · 512 Mo)
- **Port** : `8000` · protocole HTTP · health check `/health`
- **Région** : `Washington, D.C.` (iad) ou `Paris` (cdg) — la plus proche des élèves
- **Variables** : `ADMIN_PASSWORD=ecolemax2026` · `DB_PATH=/app/ecolemax.db` · `KEEPALIVE=0`

> ⚠️ Ne pas mettre `GEMINI_API_KEY` ici : la clé est déjà dans la table `reglages`
> de la base, restaurée automatiquement depuis GitHub au démarrage.

Une fois le déploiement vert, Koyeb donne une URL du type
`https://ecolemax-<tonorg>.koyeb.app`.
Tester : `https://<url>/health` doit renvoyer `200` avec `"ok": true`.

---

## 3. Ce qui se passe au démarrage (automatique)

1. `init_db()` crée la base SQLite si elle est absente (disque Koyeb = éphémère).
2. `sauvegarde.py` **restaure** la table des élèves depuis
   `sauvegarde/etat.json` du dépôt GitHub → les 228 comptes existants reviennent.
3. La boucle de sauvegarde reprend : chaque changement d'inscription est
   repoussé sur GitHub dans les 10 secondes.
4. La veille interne est **désactivée** (`KEEPALIVE=0`) : Koyeb ne dort pas,
   inutile de consommer du CPU.

Résultat : un redéploiement Koyeb **ne perd aucun élève**, exactement comme sur Render.

---

## 4. Vérification post-déploiement (à faire avant d'envoyer l'APK)

```bash
B="https://<ton-url>.koyeb.app"

curl -sI $B/health                                  # 200, x-render-origin-server: gunicorn
curl -s  $B/api/plans        | head -c 200          # 7 abonnements
curl -s  $B/api/exercises    | head -c 200          # 71 442 exercices
curl -s  $B/api/quiz         | head -c 200          # quiz
curl -s  -H "X-Admin-Password: ecolemax2026" $B/api/admin/stats
```

Puis test élève réel :

```bash
curl -s -X POST $B/api/register -H "Content-Type: application/json" \
  -d '{"pseudo":"eleve_test_01","mot_de_passe":"Test2026x","email":"t@t.com","niveau":"Terminale"}'

curl -s -X POST $B/api/ai/ask -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"question":"Explique la photosynthèse."}'
```

---

## 5. Basculer l'application Android sur Koyeb

Le fichier `android-app/` pointe vers `https://ecolemax.onrender.com`.
Pour basculer : remplacer l'URL de base par `https://<ton-url>.koyeb.app`,
reconstruire l'APK (`projet/build-apk.sh`) et redistribuer aux 60 élèves.

**Recommandation :** garder Render comme URL principale (l'APK déjà distribué
n'est pas à refaire). Utiliser Koyeb comme **secours** : si Render tombe, on
bascule le DNS ou on renvoie une nouvelle URL aux élèves.

---

## 6. Si Koyeb ne convient pas

- **Fly.io** — `fly launch` à la racine du dépôt (le `Dockerfile` est déjà là),
  `fly.toml` généré, `internal_port = 8000`, `auto_stop_machines = false`
  pour ne jamais dormir. Offre gratuite, carte bancaire demandée.
- **Railway** — déploiement Git direct, `PORT` détecté, ~5 $ de crédit offert.
- **Cloud Run (Google)** — le plus stable, mais « scale to zero » = cold start
  si on ne met pas `min-instances=1` (payant au-delà du quota gratuit).

❌ **PythonAnywhere** : à écarter, l'accès internet sortant est limité à une
liste blanche → l'IA (Gemini / OVH / Pollinations) ne fonctionnerait pas.
