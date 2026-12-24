# Veille ÉcoleMax — garder le site éveillé (Render gratuit)

Render (offre gratuite) met un service en veille après ~15 minutes **sans trafic**.
ÉcoleMax est protégé par **deux niveaux** :

## 1. Veille interne (déjà active, rien à faire) ✅
Le serveur se ping lui-même **toutes les 3 minutes** sur son adresse publique
(`KEEPALIVE=1` dans `render.yaml`, variable `RENDER_EXTERNAL_URL` fournie par Render).
Chaque ping est une requête entrante pour Render : le service ne s'endort donc jamais.

Preuve en ligne : `https://ecolemax.onrender.com/health` →

```json
"keepalive": {"actif": true, "cible": "https://ecolemax.onrender.com/health",
              "dernier": "…", "http": 200, "ms": 205, "ok": true}
```

`uptime_h` continue de grimper : c'est la preuve que l'instance ne s'est pas rendormie.
3 tentatives à 20 s d'intervalle sont faites avant de déclarer un échec.

**Mesure réelle** : après un déploiement, `uptime_s` continue de grimper pendant
plus de 20 minutes sans aucune visite extérieure (vérifié le 24/12/2026) — l'instance
ne se rendort donc pas.

## 2. Veille externe de secours (GitHub Actions) — 1 clic à activer
Le fichier `veille/keepalive-github-actions.yml` pingue le site toutes les 5 minutes
depuis les serveurs de GitHub. Il suffit de le déplacer dans `.github/workflows/` :

- **Par l'interface GitHub** : ouvrir `veille/keepalive-github-actions.yml` → crayon
  « Edit » → changer le chemin du fichier en `.github/workflows/keepalive.yml` →
  « Commit changes » (une branche puis une Pull Request, ou directement sur `main`).
- **Par git** (avec un jeton ayant la permission `workflow`) :
  ```bash
  mkdir -p .github/workflows
  git mv veille/keepalive-github-actions.yml .github/workflows/keepalive.yml
  git commit -m "veille : GitHub Actions toutes les 5 min"
  git push
  ```

> Le jeton GitHub utilisé par l'agent (`repo`, `gist`, `read:org`) n'a pas la permission
> `workflow` : GitHub refuse qu'il crée lui-même un fichier dans `.github/workflows/`.
> C'est la seule raison pour laquelle ce fichier est livré ici plutôt qu'activé.

Le dépôt étant **public**, les minutes GitHub Actions sont illimitées et gratuites.
Une fois activé, on peut vérifier dans l'onglet **Actions** du dépôt : le workflow
« Veille EcoleMax » doit passer au vert toutes les 5 minutes.
