# PROTOCOLE DE TEST — 50 ÉLÈVES SUR ANDROID 11+ (ÉcoleMax)

**Date : 24 décembre 2026** · Plateforme : `https://ecolemax.onrender.com` (GitHub → Render)
**APK distribué :** `EcoleMax.apk` (**v1.0.6**, 173 842 octets, signé v1+v2+v3 avec la même clé que les versions précédentes → mise à jour par-dessus sans désinstaller, **minSdk 23 = Android 6.0 et plus** → Android 11, 12, 13, 14, 15, 16 couverts ; icône et interface **bleu/blanc/violet**)

> Aucun tunnel, aucun Cloudflare, aucune adresse temporaire : tout passe par **GitHub + Render**.

---

## 0. Les liens publics (à ouvrir 2 minutes avant le test)

| Quoi | Lien |
|---|---|
| Site public | https://ecolemax.onrender.com |
| Espace élève (web) | https://ecolemax.onrender.com/app.html |
| **Téléchargement de l'APK** | **https://ecolemax.onrender.com/EcoleMax.apk** |
| Page de téléchargement (mode d'emploi) | https://ecolemax.onrender.com/telecharger.html |
| Tableau de bord (admin) | https://ecolemax.onrender.com/dashboard.html |
| Santé du serveur | https://ecolemax.onrender.com/health |
| Catalogue SYCHEIKHCORP | https://ecolemax.onrender.com/catalogue |

- Mot de passe du tableau de bord : **communiqué séparément** par l'administrateur (il a été changé le 24/12 : `ecolemax2026` n'ouvre plus le dashboard). À ne jamais écrire sur la fiche élève.
- Les élèves n'ont pas besoin de ce mot de passe.

**Contrôle de départ (30 s)** — ouvrir `https://ecolemax.onrender.com/health` : la réponse doit contenir
`"status":"ok"`. Si le service sort de veille (offre gratuite), attendre 30 à 60 s et réessayer.

---

## 1. Préparatifs (10 minutes, côté organisateur)

1. **Ouvrir le dashboard** sur un ordinateur ou une tablette : https://ecolemax.onrender.com/dashboard.html
   - se connecter avec le mot de passe administrateur (communiqué séparément) ;
   - laisser l'onglet ouvert : il se rafraîchit **tout seul toutes les 5 secondes**.
2. **Onglet « Inscriptions »** : c'est là que tout se voit en direct.
   - Bouton **📱 Depuis l'APK** : n'affiche que les élèves inscrits depuis l'application Android.
   - Colonnes visibles pour chaque élève : **canal (APK / Site)**, niveau, heure d'inscription, **dernière activité**,
     **résultats** (exercices faits + bonnes réponses, quiz joués), **activité** (questions IA, photos scannées, corrections).
   - Bouton **« Voir »** sur chaque ligne : ouvre la **fiche complète de l'élève** (résultats détaillés, quiz,
     corrections, activité par jour, journal du compte, abonnement).
   - Un nouvel inscrit clignote avec le badge **NOUVEAU** pendant 2 minutes et déclenche une notification à l'écran
     (« 🎓 Nouvel élève : pseudo — 📱 depuis l'APK »).
3. **Fiche élève à distribuer** (WhatsApp / SMS / tableau) :

   > **ÉcoleMax — test 50 élèves**
   > 1) Télécharge l'application : https://ecolemax.onrender.com/EcoleMax.apk
   > 2) Ouvre le fichier téléchargé → « Installer » (autorise les applications inconnues si Android le demande)
   > 3) Ouvre **ÉcoleMax** → « S'inscrire — Essai 48 H gratuit »
   > 4) Pseudo : **t50-XX** (XX = ton numéro de 1 à 50) · Email : ton email · Mot de passe : **Test2026!** (8 caractères minimum, lettres + chiffres)
   > 5) Note le **code de récupération** affiché à l'inscription.
   > 6) Une fois connecté : pose une question à l'IA, fais 1 quiz et 1 exercice.
   > 7) Puis ouvre https://ecolemax.onrender.com/app.html sur ton navigateur et connecte-toi avec le même compte.

4. **Numérotation** : chaque élève reçoit un numéro de 1 à 50 → pseudo `t50-01` … `t50-50`.
   (Chaque pseudo doit être unique ; ajouter une lettre en cas de collision, ex. `t50-07b`.)

---

## 2. Déroulé du test (4 vagues, ~15 minutes)

> L'offre gratuite Render encaisse 50 inscriptions simultanées (testé : 50/50) mais chaque requête peut alors
> prendre plusieurs secondes. En vagues de ~12 élèves espacées de 60 s, tout le monde est servi en 1 à 3 s.

| Étape | Qui | Quand | Ce que l'élève fait | Ce que l'organisateur vérifie dans le dashboard |
|---|---|---|---|---|
| 1 | Élèves 01–12 | T+0 | Installent l'APK et s'inscrivent | 12 lignes **📱 APK** avec badge NOUVEAU, compteur « Inscrits — Application » qui monte |
| 2 | Élèves 13–25 | T+2 min | Idem | 25 inscrits APK, aucun doublon de pseudo |
| 3 | Élèves 26–38 | T+4 min | Idem | 38 inscrits APK |
| 4 | Élèves 39–50 | T+6 min | Idem | **50 inscrits APK** |
| 5 | Tous | T+8 min | IA : « Explique le théorème de Pythagore » · 1 quiz · 1 exercice | Fiche « Voir » de chaque élève : questions IA ≥ 1, quiz ≥ 1, exercices ≥ 1 |
| 6 | Tous | T+10 min | Ouvrent https://ecolemax.onrender.com/app.html et se connectent avec le même compte | Colonne « dernière activité » mise à jour ; « dernier : site » sous le badge APK |
| 7 | 5 volontaires | T+12 min | Traduction d'une phrase + correction d'un texte | Compteurs IA / corrections qui montent dans la fiche |

**Critères de réussite**

- ✅ 50 / 50 comptes créés depuis l'APK, visibles dans l'onglet **Inscriptions → 📱 Depuis l'APK**
- ✅ 0 erreur bloquante signalée par les élèves (installation, inscription, connexion)
- ✅ Chaque élève a au moins 1 question IA, 1 quiz et 1 exercice visibles dans sa fiche
- ✅ Connexion au même compte depuis le navigateur (site) fonctionnelle pour les 50
- ✅ Latence perçue < 3 s par action en vagues de 12

**En cas de problème**

| Symptôme | Cause probable | Action |
|---|---|---|
| « Application non installée » | Autorisation « sources inconnues » refusée | Réessayer l'installation, accepter l'autorisation |
| Page blanche au 1er lancement | Service Render en veille | Attendre 30 s, tirer vers le bas pour recharger |
| « Ce pseudo est déjà pris » | Numéro déjà utilisé | Ajouter une lettre : `t50-07b` |
| Ralentissement général | 50 requêtes simultanées | Continuer en vagues, ne pas relancer |
| Élève absent de la liste | Inscription faite sur le site, pas l'APK | Vérifier le filtre « Tous » ; sa colonne canal indique 💻 Site |

---

## 3. Vérifications techniques à faire avant de lancer (5 minutes)

```bash
# 1. Santé du serveur
curl -s https://ecolemax.onrender.com/health

# 2. APK disponible et de la bonne taille (~145 Ko)
curl -sI https://ecolemax.onrender.com/EcoleMax.apk | grep -i "content-length\|http/"

# 3. Les pages répondent
for p in / /app.html /dashboard.html /catalogue; do
  curl -s -o /dev/null -w "$p -> %{http_code}\n" https://ecolemax.onrender.com$p
done
```

Résultat attendu : `"status":"ok"`, `content-length: 145753`, et `200` pour les quatre pages.

---

## 4. Après le test (bilan)

1. Dashboard → onglet **Inscriptions** → filtrer **📱 Depuis l'APK** → vérifier 50 lignes.
2. Pour chaque élève, bouton **Voir** → noter : exercices faits, bonnes réponses, quiz joués, questions IA, corrections.
3. Export : bouton d'export CSV du dashboard (onglet Utilisateurs) pour archiver la liste des 50 comptes.
4. Signaler tout écart dans le rapport de test (élève, heure, message d'erreur exact).

---

## 5. Ce qui est déjà validé techniquement (24/12/2026)

- APK v1.0.6 : signé v1+v2+v3 (même certificat que v1.0.3 → 1.0.5), 173 842 octets, **minSdk 23 (Android 6.0+)**, targetSdk 36, URL `https://ecolemax.onrender.com` (vérifiée dans le binaire), icônes et pages **bleu/violet** (vérifié dans l'APK).
- Inscription, connexion, IA (Gemini), traduction (DeepL), correction de texte, exercices, quiz, historique, notifications, support : testés et fonctionnels sur la version en ligne.
- Détection du canal : l'APK envoie l'identifiant `EcoleMaxApp/<version>` dans son User-Agent, le serveur enregistre l'inscription avec `canal = app` (visible dans le dashboard).
- Le dashboard se met à jour toutes les 5 s et affiche la fiche détaillée d'un élève (résultats + activité).

**Limites connues à connaître avant le test**

- **Paiements** : l'activation d'un abonnement reste manuelle (vérification Wave / Orange Money par l'administrateur). Les élèves restent sur l'essai gratuit 48 H pendant le test.
- **SMS** : le compte opérateur est en mode test ; le code de récupération est affiché à l'écran.
- **Offre Render gratuite** : un réveil peut prendre jusqu'à ~30 s après une longue inactivité — lancer le contrôle de la section 3 avant le test pour « réveiller » le service.
- **Apparence de l'APK** : icône de lanceur, écran de démarrage et interface interne sont **bleu/blanc/violet** (v1.0.6).
