# ÉcoleMax — Déploiement Fly.io (la machine ne s'endort jamais)

Tout est prêt dans le dépôt : `Dockerfile`, `start.sh`, `fly.toml`.

> ⚠️ **L'agent ne peut pas lancer `fly deploy` lui-même** : l'API Fly.io exige
> un jeton de compte (`fly auth login`), et il n'y en a aucun dans ce dépôt.
> Les 3 commandes ci-dessous prennent ~2 minutes, à lancer depuis ton
> ordinateur. Une fois l'URL obtenue, colle-la au chat : la batterie de tests
> complète (60 élèves, IA, quiz, inscriptions) est rejouée dessus.

## 1. Installer flyctl et se connecter

```bash
curl -L https://fly.io/install.sh | sh
export PATH="$HOME/.fly/bin:$PATH"
fly auth login          # ouvre le navigateur, connexion GitHub
```

## 2. Créer l'application et le disque persistant

```bash
fly launch --no-deploy                              # lit fly.toml
fly volumes create ecolemax_data --size 1 --region cdg
```

Le volume `/data` est **indispensable** : c'est lui qui fait survivre les
inscriptions (et les mots de passe) aux redéploiements.
Au premier démarrage, `start.sh` y copie automatiquement la base livrée
dans l'image (71 442 exercices, 10 formules, 228 élèves), puis les 20 élèves
récupérés de Render sont restaurés depuis GitHub → **248 élèves**.

## 3. Déployer

```bash
fly deploy
fly status
fly logs
```

L'URL publique sera `https://ecolemax.fly.dev` (ou le nom que tu as choisi).

## 4. Vérifier (à faire aussi de mon côté)

```bash
B="https://ecolemax.fly.dev"
curl -sI $B/health | head -3
curl -s  $B/api/plans                        # 10
curl -s  $B/api/exercises | head -c 200      # total 71442
curl -s  -H "X-Admin-Password: ecolemax2026" $B/api/admin/stats   # 248 élèves
```

## Ce qui garantit que la machine ne dort jamais

`fly.toml` :

```toml
auto_stop_machines = false
min_machines_running = 1
```

## Sauvegarde de sécurité (en plus du disque)

Les inscriptions sont **aussi** repoussées vers GitHub
(`sauvegarde/etat.json`) dès qu'un élève s'inscrit. Pour activer cette
deuxième ceinture, ajoute un secret Fly :

```bash
fly secrets set GITHUB_TOKEN=...   # jeton fine-grained, Contents: read & write sur ecolemax-deploy
```

(optionnel : sans lui, le disque `/data` suffit déjà.)

## Si un jour il faut revenir en arrière

L'état complet des élèves est dans `sauvegarde/etat.json` (248 comptes,
daté du 23/12/2026). N'importe quel hôte (Koyeb, Render, Fly, un simple VPS)
restaure tout au démarrage à partir de ce fichier.
