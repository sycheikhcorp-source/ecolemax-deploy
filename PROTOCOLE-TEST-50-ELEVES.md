# PROTOCOLE FINAL — TEST DES 50 ÉLÈVES (ÉcoleMax 1.0.2)

**Date : 24 décembre 2026** · Version du serveur : 2.5.0 · APK 1.0.2 · AAB 1.0.2

Ce document dit **exactement** ce que tu dois faire, dans l'ordre, pour que 50 élèves
s'inscrivent et se connectent **en même temps**, depuis leurs téléphones (APK) **et** depuis le
site, avec **le même compte**, pendant que tu les vois apparaître dans le tableau de bord.

---

## 0. Les liens (à vérifier 2 minutes avant)

| Quoi | Lien |
|---|---|
| Site (inscription / connexion) | https://ecolemax-flask-sycheikhcorp.koyeb.app |
| Application web (élève) | https://ecolemax-flask-sycheikhcorp.koyeb.app/app.html |
| Téléchargement de l'APK | https://ecolemax-flask-sycheikhcorp.koyeb.app/telecharger.html |
| Tableau de bord (toi) | https://ecolemax-flask-sycheikhcorp.koyeb.app/dashboard |
| Santé du serveur | https://ecolemax-flask-sycheikhcorp.koyeb.app/health |

- Mot de passe du tableau de bord : **`ecolemax2026`** (ne l'écris pas sur la fiche élève).
- Les élèves n'ont **pas** besoin du mot de passe admin.

**Contrôle de départ (30 secondes)** — ouvrir `https://ecolemax-flask-sycheikhcorp.koyeb.app/health` :

```json
{"status":"ok","version":"2.5.0","uptime_s":...,"keepalive":{"ok":true}}
```

Si `status` n'est pas `ok` ou si la page ne répond pas : attendre 60 s et réessayer
(l'offre gratuite Render met ~30 s à sortir de veille si personne n'a utilisé le site).

---

## 1. Ce que tu prépares (10 minutes)

1. **Téléphone ou ordinateur de l'admin** :
   - ouvrir le tableau de bord : https://ecolemax-flask-sycheikhcorp.koyeb.app/dashboard
   - se connecter avec le mot de passe admin
   - laisser cet onglet ouvert : il se rafraîchit **tout seul toutes les 5 s** (onglet *Vue d'ensemble* : compteurs temps réel, et *Inscriptions* : liste des nouveaux élèves).
2. **Suivi détaillé (recommandé)** : sur ton ordinateur, lancer le script de surveillance — il affiche chaque nouvel élève, son canal (app / site) et la latence du serveur, et écrit un CSV :

   ```bash
   python3 tests/suivi_inscriptions.py --intervalle 3 --csv suivi_50_eleves.csv
   ```
   (Ctrl+C à la fin → il affiche le bilan : nombre de nouveaux élèves, répartition app/site, latence moyenne/P95/max, nombre d'échecs.)
3. **Fiche élève** : envoyer le message de la section 5 (WhatsApp / SMS / au tableau).
4. **Numéros** : chaque élève reçoit un numéro de 1 à 50. Son pseudo sera **`t50-XX`**
   (ex. `t50-07`), mot de passe : **`Ecolemax2026`** (ou celui qu'il choisit, mais note-le).

---

## 2. Le test, en 4 vagues

> Pourquoi des vagues ? Un test réel l'a montré (rapport joint) : 50 inscriptions **à la même
> seconde** passent toutes (50/50) mais prennent jusqu'à **16 s** chacune sur le serveur gratuit.
> En 3 vagues de ~17 élèves espacées de 45 s, chaque élève est servi en **~1 à 3 s**. C'est le
> même test, en évitant aux élèves de croire à une panne.

| Étape | Qui | Quand | Ce que l'élève fait | Ce que tu vérifies |
|---|---|---|---|---|
| **A. Préparation** | tous | T−5 min | Installer l'APK depuis `/telecharger.html` (ou garder le site ouvert) | — |
| **B. Vague 1** | n° 01 → 17 | T+0 | Inscription avec pseudo `t50-01` … `t50-17` | 17 nouvelles lignes apparaissent dans *Inscriptions* |
| **C. Vague 2** | n° 18 → 34 | T+45 s | idem `t50-18` … `t50-34` | total ≈ 34 |
| **D. Vague 3** | n° 35 → 50 | T+90 s | idem `t50-35` … `t50-50` | total ≈ 50 |
| **E. Même compte sur l'autre support** | tous | T+3 min | **APK** → se connecter sur le site (navigateur) avec le **même pseudo**, ou l'inverse | colonne *canal* = app et *dernier canal* = site (ou l'inverse) dans la liste |
| **F. Utilisation réelle** | tous | T+5 min | 1 exercice · 1 quiz (3 questions) · 1 question au professeur IA · 1 traduction | compteurs *quiz joués*, *activité récente* du tableau de bord qui bougent |
| **G. Vérification finale** | toi | T+15 min | — | 50 comptes `t50-XX` présents, aucun bloqué, serveur toujours `ok` |

**Consigne à donner aux élèves pour l'étape E** (c'est le cœur de la synchro) :
« Connecte-toi avec le **même pseudo et le même mot de passe** sur l'APK **et** sur le site.
Tu dois retrouver exactement le même compte, le même niveau et ton historique. »

---

## 3. Ce que tu regardes pendant le test

- **Tableau de bord → Vue d'ensemble** : *Total élèves*, *Inscriptions app* / *Inscriptions site*,
  *Abonnements actifs*, *Paiements en attente*. Les chiffres bougent toutes les 5 s.
- **Tableau de bord → Inscriptions** : la liste des derniers inscrits (pseudo, canal, niveau, heure).
- **Terminal du script** `suivi_inscriptions.py` : chaque nouvelle ligne `✓ 12:41:07 #1203 t50-07 canal app`
  + la latence du serveur (`live 420 ms`).
- **`/health`** une ou deux fois : `status: ok` et `keepalive.ok: true`.

### Ce qui est normal (ne pas paniquer)

| Observation | Explication | Que faire |
|---|---|---|
| Inscription qui met 5 à 15 s quand toute la classe valide en même temps | Le serveur gratuit chiffre chaque mot de passe (PBKDF2) ; 50 en même temps = file d'attente | rien, ça aboutit ; les vagues évitent ça |
| Le tableau de bord met 3 à 7 s à afficher un nouvel élève | Il se rafraîchit toutes les 5 s + latence du serveur | attendre le rafraîchissement suivant |
| Première page lente (5-10 s) après un moment sans trafic | Réveil de l'offre gratuite Render | attendre, puis recharger |
| Élève qui voit « Erreur réseau » | Coupure mobile / wifi de l'école | **attendre 10 s et appuyer à nouveau** sur le bouton (jamais recréer un compte) |
| Message d'erreur contenant `Just a moment...` ou HTTP **429** | Protection anti-robot de Cloudflare quand **plusieurs appareils partagent la même adresse IP** (wifi de l'école) | faire patienter 30 s, ou demander à l'élève de couper le wifi et d'utiliser ses **données mobiles** |
| « Pseudo déjà utilisé » | L'élève a déjà créé son compte | **se connecter** au lieu de s'inscrire |

### Si un élève signale un vrai problème

Note dans le tableau de la section 6 : **numéro, pseudo, heure exacte, message affiché, support (APK ou site)**.
C'est tout ce dont j'ai besoin pour corriger.

---

## 4. Vérification technique automatique (facultative, 2 minutes)

Tu peux relancer à tout moment le test de charge complet **sans mobiliser les élèves** — il crée
50 comptes réels, fait tout le parcours, mesure les temps, vérifie la synchro dans le tableau de
bord, puis **supprime les 50 comptes** :

```bash
python3 tests/test_charge_finale.py --n 50 --etirement 60 --rapport rapport_charge.json --nettoyer
```

- `--etirement 0` → les 50 en même temps (test de résistance maximal).
- `--etirement 60` → 50 inscriptions étalées sur 60 s (condition réelle).
- Sans `--nettoyer`, les comptes `test50…` restent (pratique pour les voir dans le tableau de bord).

---

## 5. Message à envoyer aux élèves (copier-coller)

> **🎓 Test ÉcoleMax — 50 élèves en même temps**
>
> 1️⃣ Installe l'application : https://ecolemax-flask-sycheikhcorp.koyeb.app/telecharger.html
>    (ouvre ce lien sur ton téléphone → « Télécharger l'application » → « Installer » ;
>     si Android demande l'autorisation : *Autoriser l'installation d'applications inconnues*.)
>
> 2️⃣ Ouvre l'application → **Créer un compte** :
>    - Pseudo : **t50-XX** (XX = ton numéro, ex. `t50-07`)
>    - Mot de passe : **Ecolemax2026**
>    - Niveau : ton niveau
>    - **Note bien le CODE DE RÉCUPÉRATION** affiché après l'inscription (capture d'écran).
>
> 3️⃣ Ouvre ensuite le site **https://ecolemax-flask-sycheikhcorp.koyeb.app** dans ton navigateur et connecte-toi
>    avec **le même pseudo et le même mot de passe** → tu dois retrouver ton compte.
>
> 4️⃣ Utilise l'application : 1 exercice, 1 quiz, 1 question au professeur IA.
>
> ⏳ Si un message « Erreur réseau » apparaît : attends 10 secondes et appuie à nouveau.
> ❌ Ne crée pas un deuxième compte.
> 📸 En cas de problème : envoie-moi une capture d'écran + l'heure exacte.

---

## 6. Tableau de suivi à remplir (par toi)

| N° | Pseudo | Heure inscription | Support (APK / site) | Connexion sur l'autre support ✔ | Exercice ✔ | Quiz ✔ | IA ✔ | Incident / message exact |
|---|---|---|---|---|---|---|---|---|
| 01 | t50-01 | | | | | | | |
| 02 | t50-02 | | | | | | | |
| … | | | | | | | | |
| 50 | t50-50 | | | | | | | |

---

## 7. Après le test

1. **Bilan dans le tableau de bord** : *Total élèves*, *Inscriptions app* / *site*, *Activité récente*.
2. **Nettoyage (facultatif)** : les comptes `t50-XX` peuvent rester (utiles pour tes démos) ou être
   supprimés un par un depuis *Utilisateurs → Supprimer*. Si tu veux tout supprimer d'un coup,
   dis-le-moi : je le fais par l'API admin.
3. **Envoie-moi** : le CSV `suivi_50_eleves.csv`, le tableau de la section 6 et les captures d'erreur.
4. Les résultats mesurés côté serveur (mes tests réels du 24/12) sont dans
   **`RAPPORT-CHARGE-2026-12-24.md`**.
