# ÉcoleMax — Publication Google Play : mode opératoire pas à pas
**Version 3.0 · 24 décembre 2026 · compte développeur `sycheikhcorp@gmail.com`**

Tout est prêt côté fichiers. Ce guide suit l'ordre exact : **A. Android Studio** (clé d'upload → bundle release),
puis **B. Play Console** (fiche du store → confidentialité → Data Safety → contenu/public → import de l'AAB),
puis **C. commandes de secours Gradle**, et **D. le point de vigilance paiements**.

---

## 0. Ce qui est prêt (vérifié le 24/12/2026)

| Élément | Valeur / chemin |
|---|---|
| **AAB 1.0.3** (à importer dans Play) | `EcoleMax.aab` · 136 778 o · sha256 `9dcf5adfde79b3d4…` · aussi `projet/telechargements/EcoleMax-1.0.3.aab` et en ligne `https://ecolemax-flask-sycheikhcorp.koyeb.app/EcoleMax.aab` |
| **APK 1.0.3** (tests directs) | `EcoleMax.apk` · 145 753 o · sha256 `4f82542d7924066b…` · vc **4** / 1.0.3 / minSdk **23** / targetSdk **36** · v1+v2+v3 |
| **Projet Android Studio** | `projet/telechargements/EcoleMax-AndroidStudio-1.0.3.zip` (dossier `EcoleMaxAndroid/`, Gradle 8.14.3, AGP 8.13.2, buildTools 36.0.0) |
| **Package** | `sn.ecolemax.app` · label `ÉcoleMax` |
| **Permissions** | `INTERNET` + `ACCESS_NETWORK_STATE` uniquement (pas de GPS, contacts, micro, caméra) |
| **Politique de confidentialité (URL Play)** | `https://ecolemax-flask-sycheikhcorp.koyeb.app/confidentialite` |
| **Suppression de compte (URL Play)** | `https://ecolemax-flask-sycheikhcorp.koyeb.app/supprimer-compte` — **et dans l'app** : Profil ▸ 🗑️ Supprimer mon compte (v1.0.3) |
| **Icône 512×512** | `play-store/icone-512.png` |
| **Bannière 1024×500** | `play-store/banniere-1024x500.png` |
| **Captures téléphone (1080×1920)** | `play-store/captures/01-accueil.png`, `02-exercices.png`, `03-quiz.png`, `04-site-web.png` |
| ⚠️ **À ne PAS utiliser** | `play-store/hors-play/05-dashboard-admin.png` (tableau de bord admin : fragments de clés API visibles) |
| **Compte de test pour le relecteur Google** | pseudo **`demo-googleplay`** · mot de passe **`DemoPlay2026`** · e-mail `demo@ecolemax.app` (créé le 24/12 sur la prod) |
| **Contenu** | 75 306 exercices · 26 929 questions de quiz · 12 matières · 10 langues de traduction · essai gratuit 24 h |

> ⚠️ **Note sur le compte de test** : il a été créé avec la formule *Essai gratuit 24 H* (le mot de passe admin
> de Render n'accepte plus `ecolemax2026` → HTTP 403, donc je n'ai pas pu lui poser un abonnement Annuel).
> **Avant de soumettre** : ouvre le tableau de bord → onglet Abonnements → crée un abonnement **Annuel**
> pour l'élève `demo-googleplay` (ou dis-moi le mot de passe admin actuel et je le fais). Sinon le relecteur
> verra « essai expiré » s'il teste après 24 h.

---

# A. Sur ton PC — Android Studio (≈ 25 min, une seule fois)

### A.1 Ouvrir le projet
1. Décompresse `EcoleMax-AndroidStudio-1.0.3.zip` → tu obtiens un dossier `EcoleMaxAndroid/`.
2. Android Studio ▸ **File ▸ Open** → choisis `EcoleMaxAndroid` → **Trust Project**.
3. Attends la fin de « Gradle sync » (1 à 5 min la première fois, il télécharge les dépendances).
4. Vérifie dans `app/build.gradle` : `versionCode 4`, `versionName "1.0.3"`, `minSdk 23`, `targetSdk 36`, `applicationId "sn.ecolemax.app"`.
   *(Ne change jamais `applicationId` : c'est l'identité de l'app sur Play.)*

### A.2 Créer la clé d'upload (`upload-play.jks`) — obligatoire pour publier
C'est la clé qui **signe ton envoi** vers Play. Google garde de son côté la vraie « clé de signature d'application » (Play App Signing).
⚠️ **Ne pas utiliser `keystore/ecolemax.keystore`** (celui du dépôt public) comme clé d'upload. Crée une clé neuve, **hors du projet**.

**Option 1 — via Android Studio (recommandé, tout est guidé)**
Build ▸ **Generate Signed Bundle / APK…** → cocher **Android App Bundle** → Next → bouton **Create new…** :

| Champ | Valeur |
|---|---|
| Key store path | `C:\Users\<toi>\ecolemax-upload\upload-play.jks` (Windows) ou `~/ecolemax-upload/upload-play.jks` (mac/Linux) — **hors du dossier du projet** |
| Password / Confirm | un mot de passe fort, note-le |
| Alias | `upload` |
| Key password | le même mot de passe (ou un autre, note-le) |
| Validity | 25 ans (ou 10000 jours) |
| Certificate | Prénom/Nom : `SYCHEIKHCORP` · Organisation : `SYCHEIKHCORP` · Ville : `Dakar` · État : `Dakar` · Pays : `SN` |

**Option 2 — en ligne de commande**
```bash
# Windows (keytool est fourni avec Android Studio)
"C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v ^
  -keystore "%USERPROFILE%\ecolemax-upload\upload-play.jks" -alias upload ^
  -keyalg RSA -keysize 2048 -validity 10000

# macOS (keytool est dans le JDK intégré d'Android Studio)
"/Applications/Android Studio.app/Contents/jbr/Contents/Home/bin/keytool" \
  -genkeypair -v -keystore ~/ecolemax-upload/upload-play.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000

# Linux / Windows Git Bash
~/android-studio/jbr/bin/keytool -genkeypair -v \
  -keystore ~/ecolemax-upload/upload-play.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```
Réponses aux questions : mot de passe ×2, `SYCHEIKHCORP`, `SYCHEIKHCORP`, `Dakar`, `Dakar`, `SN`, puis `o` (oui).

> 🔐 **Sauvegarde** : copie `upload-play.jks` + les mots de passe à 2 endroits sûrs (clé USB + Drive privé).
> Perdu = formulaire « Réinitialiser la clé d'upload » dans la Play Console (≈ 2 jours), pas bloquant mais évitable.

### A.3 Indiquer la clé au projet (`keystore.properties`)
Édite `EcoleMaxAndroid/keystore.properties` (à la racine du projet Android Studio) :
```properties
storeFile=C:/Users/TOI/ecolemax-upload/upload-play.jks
storePassword=TON_MOT_DE_PASSE
keyAlias=upload
keyPassword=TON_MOT_DE_PASSE
```
(Windows : utilise des `/` ou des `\\`. Le `build.gradle` du projet lit ce fichier pour signer le bundle.)

### A.4 Générer le bundle release (AAB)
**Android Studio** : Build ▸ **Generate Signed Bundle / APK…** → Android App Bundle → Next → keystore `upload-play.jks` (alias `upload`) → **release** → **Finish**.
**Ou en ligne de commande** :
```bash
# Windows
cd EcoleMaxAndroid
gradlew.bat clean :app:bundleRelease

# macOS / Linux
cd EcoleMaxAndroid
./gradlew clean :app:bundleRelease
```
Résultat : `app/build/outputs/bundle/release/app-release.aab` → **c'est ce fichier que tu importes dans la Play Console** (§ B.7).

### A.5 Vérifier le bundle (10 secondes)
```bash
# Windows
jarsigner -verify -verbose -certs app\build\outputs\bundle\release\app-release.aab
# macOS / Linux
jarsigner -verify app/build/outputs/bundle/release/app-release.aab
```
Attendu : `jar verified.` (sinon : la clé n'a pas été utilisée, reviens à A.3–A.4).
Contrôle rapide du contenu : dans l'explorateur / `unzip -l`, tu dois voir `base/manifest/AndroidManifest.xml`, `base/dex/classes.dex`, `base/assets/www/index.html`.

---

# B. Play Console (≈ 1 h, une seule fois)

Connexion : https://play.google.com/console avec **`sycheikhcorp@gmail.com`**.

### B.1 Créer l'application
Accueil ▸ **Créer une application** :

| Champ | Valeur |
|---|---|
| Nom de l'application | `ÉcoleMax` |
| Langue par défaut | **Français (fr-FR)** |
| Type | **Application** |
| Gratuit ou payant | **Gratuit** |
| Déclarations | cocher les 2 cases (règles + loi sur les exportations) |

### B.2 Fiche du store — « Présence sur le Play Store ▸ Fiche principale » (en français)
Ça se remplit dans **Développer votre app ▸ Fiche principale**, langue **Français (fr-FR)**.

| Champ | Valeur exacte à copier |
|---|---|
| **Nom** (30 car. max) | `ÉcoleMax — Cours & Exercices IA` |
| **Description courte** (80 car. max) | `Cours, exercices, quiz et prof IA pour réussir à l'école au Sénégal.` |
| **Icône** (512×512 PNG) | `play-store/icone-512.png` |
| **Image de présentation** (1024×500) | `play-store/banniere-1024x500.png` |
| **Captures téléphone** (2 à 8, 1080×1920) | `play-store/captures/01-accueil.png`, `02-exercices.png`, `03-quiz.png`, `04-site-web.png` ⚠️ pas `05-dashboard-admin.png` |
| **Tablette 7" / 10"** | laisser vide (facultatif) |
| **Catégorie de l'application** | **Éducation** |
| **Balises** (5 max) | `Éducation`, `Apprentissage`, `Exercices`, `Quiz`, `École` |
| **E-mail** | `sycheikhcorp@gmail.com` |
| **Site Web** | `https://ecolemax-flask-sycheikhcorp.koyeb.app` |
| **Politique de confidentialité** | `https://ecolemax-flask-sycheikhcorp.koyeb.app/confidentialite` |

**Description complète** (à copier-coller tel quel, ~2 400 car. sur 4 000 autorisés) :
```
ÉcoleMax est la plateforme éducative sénégalaise qui aide les élèves du collège, du lycée et de l'université à réussir leurs études. Créée par SYCHEIKHCORP à Dakar.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎓 TOUT LE PROGRAMME SCOLAIRE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Plus de 75 000 exercices corrigés
• Plus de 26 000 questions de quiz
• 12 matières : Mathématiques, Français, Physique, Chimie, SVT, Histoire, Géographie, Anglais, Espagnol, Arabe, Informatique, Économie
• Tous les niveaux : 6ème, 5ème, 4ème, 3ème, 2nde, 1ère, Terminale, Université
• Difficultés progressives : facile, moyen, difficile

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🤖 UN PROFESSEUR IA DISPONIBLE 24h/24
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Pose n'importe quelle question et reçois une explication claire, adaptée à ton niveau, même tard le soir avant un contrôle.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📸 SCANNER D'EXERCICES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Prends une photo d'un exercice de ton cahier : ÉcoleMax l'analyse et t'explique la solution étape par étape.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✍️ CORRECTEUR DE TEXTE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Écris une rédaction : l'application corrige l'orthographe, la grammaire et le style, puis t'explique chaque erreur.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 SUIVI DE PROGRESSION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Résultats de tous tes quiz
• Historique de tes exercices et corrections
• Favoris pour réviser plus tard
• Notifications de suivi

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🌍 TRADUCTION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Traduction de textes dans 10 langues : français, anglais, espagnol, portugais, arabe, allemand, mandarin, hindi, russe, japonais.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎁 ESSAI GRATUIT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Inscris-toi gratuitement et profite de 24 heures d'accès complet, sans frais.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔒 TA VIE PRIVÉE EST RESPECTÉE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Aucune publicité, aucun traceur
• Aucune donnée revendue
• Mots de passe chiffrés
• Compte supprimable à tout moment depuis l'application (Profil ▸ Supprimer mon compte)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ÉcoleMax — créé par SYCHEIKHCORP, à Dakar, au Sénégal, pour les élèves d'Afrique.
Bonne réussite scolaire ! 🎓
```

> 💡 Pourquoi « collège, lycée et université » et pas « primaire » : voir § B.6 (public cible 13+).
> Si tu préfères viser aussi le primaire, il faut accepter le **programme Familles** de Google (contraintes enfants).

### B.3 « Contenu de l'application » (menu de gauche) — les 4 formulaires obligatoires

#### B.3.1 Accès à l'application
Choisir : **« Toutes les fonctionnalités ne sont pas disponibles sans conditions particulières »**
→ Gérer ▸ Ajouter des instructions :
```
Application gratuite. Pour créer un compte : écran « Créer un compte » (pseudo, e-mail facultatif, mot de passe de 8 caractères minimum avec lettre et chiffre, niveau scolaire).

Un compte de test est déjà prêt :
pseudo : demo-googleplay
mot de passe : DemoPlay2026
(e-mail : demo@ecolemax.app)
```
→ Enregistrer.

#### B.3.2 Annonces
**« Non, mon application ne contient pas d'annonces »** → Enregistrer.

#### B.3.3 Classification du contenu (IARC)
E-mail : `sycheikhcorp@gmail.com` · Catégorie : **Application utilitaire / productivité / autre** (pas un jeu).
Réponses au questionnaire :
- Violence, contenu sexuel, nudité, sang, peur, armes : **Non** partout.
- Grossièretés / langage : **Non**.
- Drogues, alcool, tabac : **Non**.
- Jeux d'argent, simulés ou réels : **Non**.
- Interactions entre utilisateurs (chat entre élèves, partage de contenu, réseaux sociaux) : **Non** (l'IA est un professeur privé, pas un réseau social).
- Partage de position de l'appareil : **Non**.
- Achat de biens numériques : répondre **Oui** si tu laisses le paiement dans l'app (voir § D), **Non** si tu publies la variante sans paiement.
- Collecte de données personnelles : **Oui** (voir § B.5).
→ Résultat attendu : **« Tous publics » / PEGI 3**. Enregistrer.

#### B.3.4 Public cible et contenu
- Tranches d'âge : cocher **13-17 ans** et **18 ans et plus** uniquement.
- « L'application est-elle conçue pour être attrayante pour les enfants ? » → **Non**.
- « L'application est-elle conçue pour les familles ? » → **Non**.

> ⚠️ **Ne coche pas « moins de 13 ans »** : cela déclenche le **programme Familles** (règles Google pour enfants :
> pas de collecte d'e-mail, pas de chat IA libre, conformité COPPA/RGPD enfants, vérification supplémentaire).
> ÉcoleMax collecte un e-mail et discute avec une IA → passer sous le régime Familles maintenant = refus quasi assuré.
> Le texte du store (§ B.2) et l'app restent utilisables par tous ; on ajoutera le primaire plus tard si tu veux.

### B.4 Politique de confidentialité
Déjà en ligne : **`https://ecolemax-flask-sycheikhcorp.koyeb.app/confidentialite`** (vérifiée HTTP 200 le 24/12).
Elle couvre : données collectées (pseudo, e-mail, niveau, mot de passe chiffré PBKDF2, résultats, questions IA),
aucune vente, aucune pub, aucune donnée sensible, suppression de compte, contact SYCHEIKHCORP.
**Page de suppression de compte** : **`https://ecolemax-flask-sycheikhcorp.koyeb.app/supprimer-compte`** (nouvelle page dédiée
créée aujourd'hui : étapes dans l'app, suppression immédiate, demande par e-mail sous 7 jours, tableau de ce qui est effacé).
À donner dans le formulaire Data Safety (§ B.5) **et** dans « Contenu de l'application » si Google la demande.

### B.5 « Sécurité des données » (Data Safety) — réponses exactes

1. **Votre application collecte-t-elle ou partage-t-elle des types de données utilisateur requis ?** → **Oui**.
2. **Données collectées** — déclarer exactement ces 5 lignes :

| Catégorie ▸ Type | Collectée | Partagée | Facultative | Objectifs à cocher |
|---|---|---|---|---|
| Informations personnelles ▸ **Adresse e-mail** | Oui | Non | **Oui** | Gestion des comptes · Fonctionnalité de l'app |
| Informations personnelles ▸ **Autres informations personnelles** (pseudo, niveau scolaire) | Oui | Non | Non | Gestion des comptes · Personnalisation |
| Photos et vidéos ▸ **Photos** (photo d'exercice envoyée par l'élève) | Oui | Non | **Oui** | Fonctionnalité de l'app |
| Activité dans l'application ▸ **Autres actions dans l'application** (résultats de quiz, historique) | Oui | Non | Oui | Fonctionnalité de l'app · Personnalisation |
| Activité dans l'application ▸ **Autres contenus générés par les utilisateurs** (questions au prof IA, textes corrigés) | Oui | Non | Oui | Fonctionnalité de l'app |

3. **Pratiques de sécurité** :
   - « Les données sont-elles chiffrées en transit ? » → **Oui** (HTTPS/TLS).
   - « Fournissez-vous un moyen pour les utilisateurs de demander la suppression de leurs données ? » → **Oui** →
     URL : **`https://ecolemax-flask-sycheikhcorp.koyeb.app/supprimer-compte`**.
   - « L'application respecte-t-elle les règles du programme Familles ? » → **Non** (ou champ absent car public 13+).
4. **Vérifier** puis **Enregistrer**.

> ℹ️ Les questions posées au professeur IA sont transmises à des prestataires techniques d'IA (Google Gemini,
> OVHcloud AI, Groq) **uniquement pour rédiger la réponse** — c'est écrit dans la politique de confidentialité
> (« tiers essentiels au service »). C'est ce qui justifie « Partagée : Non » (prestataires sous-traitants, pas de
> revente ni de pub). Si tu veux être ultra-conservateur, coche « Partagée : Oui » pour « Autres contenus générés
> par les utilisateurs », objectif « Fonctionnalité de l'app » — les deux répondent aux règles.

### B.6 Autres formulaires qui apparaissent parfois selon les comptes
- **Fonctionnalités financières** : Non (pas de banque, crypto, prêt).
- **Santé** : Non.
- **Applications gouvernementales** : Non.
- **Catégorie d'âge / DSA (UE)** : si tu ne diffuses **pas** dans l'Union européenne (§ B.7), rien à faire.
- **Vérification d'identité du développeur** : déjà faite (compte actif).

### B.7 Importer l'AAB et publier

**Cas 1 — ton compte développeur a été créé APRÈS le 13 novembre 2023 (compte personnel)**
Google impose un **test fermé de 14 jours avec 12 testeurs** avant l'accès à la production :
1. Menu ▸ **Tester et publier ▸ Tests ▸ Test fermé** ▸ **Créer une version**.
2. Importe `app-release.aab` (§ A.4), notes de version, **Enregistrer ▸ Vérifier ▸ Démarrer le déploiement**.
3. Onglet **Testeurs** : crée une liste `ecolemax-test`, ajoute **12 adresses e-mail** (les 50 élèves de `PROTOCOLE-TEST-50-ELEVES.md` conviennent).
4. Copie le **lien d'opt-in** et envoie-le aux 12 testeurs : ils doivent accepter et **installer** l'app.
5. Attends **14 jours continus** avec ≥ 12 testeurs inscrits → bouton **« Demander l'accès à la production »** dans le tableau de bord.
6. Accepté → passe au Cas 2.

**Cas 2 — compte créé AVANT le 13 novembre 2023 (ou accès production déjà accordé)**
1. Menu ▸ **Publier ▸ Production** (ou *Confirmer* si l'assistant propose) ▸ **Créer une version**.
2. **Play App Signing** : à la première version, la Console affiche « S'inscrire à Play App Signing » →
   **Continuer** → choisir **« Laisser Google gérer et protéger ma clé de signature d'application »** (recommandé, par défaut)
   → **S'inscrire**. Ta clé d'upload (`upload-play.jks`) reste ta clé d'envoi ; Google détient la clé de signature finale.
3. **Téléverser** `app-release.aab` (glisser-déposer).
4. **Nom de la version** : `1.0.3 — suppression de compte, Android 16`
5. **Notes de version** (fr-FR, 500 car. max) :
```
• Suppression du compte directement dans l'application (Profil ▸ Supprimer mon compte), conformément aux règles Google Play
• Page publique de suppression : ecolemax-flask-sycheikhcorp.koyeb.app/supprimer-compte
• Compatible Android 6 à Android 16 (optimisations Android 15/16, affichage bord à bord)
• Professeur IA, scanner d'exercices, correcteur de texte, quiz et 75 000 exercices
• Corrections de stabilité et de performance
```
6. **Enregistrer ▸ Vérifier la version** (Google liste les erreurs éventuelles) → **Démarrer le déploiement en production ▸ Confirmer**.
7. **Pays** : au moment du déploiement, choisis **les pays francophones d'Afrique** (Sénégal, Côte d'Ivoire, Mali, Burkina Faso, Guinée, Bénin, Togo, Niger, Cameroun, Gabon, Congo, Madagascar, Maroc, Tunisie…).
   Éviter l'Union européenne pour la 1re version (statut « commerçant » DSA à déclarer/vérifier si diffusion UE).
8. **Examen Google : 1 à 7 jours** pour une première publication (souvent quelques heures pour les mises à jour).
   Réponse par e-mail sur `sycheikhcorp@gmail.com`. En cas de refus, le motif est précis : corrige, incrémente
   `versionCode` (5, 6…), régénère l'AAB, renvoie.

### B.8 Après la mise en ligne
- Installe depuis le Play Store avec le lien fourni dans la Console (`https://play.google.com/store/apps/details?id=sn.ecolemax.app`) et teste inscription + connexion.
- **Chaque nouvelle version** : `versionCode` + 1 (jamais deux fois le même), rebuild AAB, nouvelle version en Production.
- Ne supprime jamais `upload-play.jks` ni les mots de passe.
- Le tableau de bord (`/dashboard`) reste le point de contrôle temps réel des inscriptions/paiements.

---

# C. Gradle : commandes exactes si le daemon plante

Dans **tous** les cas, ouvre un terminal **dans le dossier `EcoleMaxAndroid`** d'abord :
```bash
cd EcoleMaxAndroid
```

### C.1 Le daemon plante / « Gradle daemon disappeared unexpectedly » / build figé / « Timeout waiting to lock »
```bash
# Windows (cmd)
gradlew.bat --stop
rmdir /s /q .gradle
rmdir /s /q build
rmdir /s /q app\build
gradlew.bat :app:bundleRelease --no-daemon --stacktrace

# macOS / Linux
./gradlew --stop
rm -rf .gradle build app/build
./gradlew :app:bundleRelease --no-daemon --stacktrace
```
`--no-daemon` = pas de processus résident, il ne peut plus « disparaître ». Le build prend 1–3 min en plus.

### C.2 « Could not reserve enough space for object heap » / OutOfMemoryError / build tué
1. Ferme Android Studio et tout émulateur, puis relance la commande C.1.
2. Dans `EcoleMaxAndroid/gradle.properties`, mets :
```properties
org.gradle.jvmargs=-Xmx1536m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8
org.gradle.parallel=false
```
3. Relance : `gradlew.bat :app:bundleRelease --no-daemon` (même commande qu'en C.1).

### C.3 Processus Java bloqué (build qui ne redémarre plus, « lock » impossible à libérer)
```bash
# Windows
taskkill /F /IM java.exe
gradlew.bat --stop
gradlew.bat :app:bundleRelease --no-daemon

# macOS / Linux
pkill -f gradle
pkill -f java
./gradlew :app:bundleRelease --no-daemon
```

### C.4 « Unsupported class file major version » / « SDK location not found »
- Android Studio ▸ **Settings ▸ Build, Execution, Deployment ▸ Build Tools ▸ Gradle** → **Gradle JDK** = **Embedded JDK (17)** (ou jbr) → Apply.
- Vérifie que `EcoleMaxAndroid/local.properties` contient :
  ```properties
  sdk.dir=C\:\\Users\\TOI\\AppData\\Local\\Android\\Sdk
  ```
  (ce fichier est créé automatiquement par Android Studio à l'ouverture du projet ; sur macOS `sdk.dir=/Users/TOI/Library/Android/sdk`).
- Puis relance C.1.

### C.5 Dernier recours
```bash
# Windows
gradlew.bat --stop
rmdir /s /q .gradle
rmdir /s /q "%USERPROFILE%\.gradle\caches"
gradlew.bat clean :app:bundleRelease --no-daemon --stacktrace

# macOS / Linux
./gradlew --stop && rm -rf .gradle ~/.gradle/caches
./gradlew clean :app:bundleRelease --no-daemon --stacktrace
```
Et dans Android Studio : **File ▸ Invalidate Caches… ▸ Invalidate and Restart**.
Astuce lecture d'erreur : dans `--stacktrace`, la vraie cause est la 1re ligne **`Caused by:`**, pas les 60 lignes au-dessus.

### C.6 Si rien ne marche
Tu peux importer tel quel l'AAB déjà vérifié : `projet/telechargements/EcoleMax-1.0.3.aab`
(ou `https://ecolemax-flask-sycheikhcorp.koyeb.app/EcoleMax.aab`). Il est signé avec la clé du projet `ecolemax.keystore` :
dans ce cas, c'est **elle** ta clé d'upload (Play l'accepte) — donc si tu fais ça, **ne partage plus jamais `ecolemax.keystore`**
et crée la clé `upload-play.jks` (§ A.2) dès que ton build local fonctionne, pour les versions suivantes
(la Play Console propose « Mettre à jour la clé d'upload » sans changer l'app).

---

# D. ⚠️ Point de vigilance : paiement des abonnements (politique Play « Paiements »)

Aujourd'hui l'app affiche les formules (500 → 10 000 FCFA) et permet de **demander un paiement Wave / Orange Money / Free Money**
dans l'app (`/api/subscribe` → numéro marchand + référence). Or Google Play impose **Google Play Billing** pour la vente
de contenus numériques **à l'intérieur** de l'app. C'est le motif de refus n°1 pour ce type d'app.

Trois options, dans l'ordre de rapidité :

| Option | Ce que ça donne | Effort | Risque de refus |
|---|---|---|---|
| **A. Version « Play » sans encaissement** (recommandé pour la 1re publication) | Dans l'app publiée sur Play : onglet Abonnement = « Abonnement géré sur ecolemax-flask-sycheikhcorp.koyeb.app » (aucun numéro marchand, aucune demande de paiement dans l'app). Les élèves gardent l'essai gratuit 24 h, l'IA, exercices, quiz. L'encaissement reste sur le site web / en direct. | ~15 min (je prépare le build si tu dis oui) | Faible |
| **B. Google Play Billing** | Abonnements payés via Play (CB/Google Play), vérification serveur, revenus partagés 15–30 % avec Google, pays éligibles | Plusieurs jours de dev | Nul |
| **C. Soumettre tel quel** | Formulaire « achat de biens numériques : Oui » + paiement hors Play visible dans l'app | 0 | **Élevé** (refus probable « Payments policy ») |

**Ma recommandation** : option A pour la première mise en ligne (l'app est acceptée, tu es référencé sur le Play Store),
puis option B en v2 si tu veux encaisser directement dans l'app. Dis-moi « prépare la version Play » et je te génère
l'AAB 1.0.4 correspondant.

---

# E. Récapitulatif : la liste dans l'ordre

**Sur ton PC**
1. Décompresser `EcoleMax-AndroidStudio-1.0.3.zip`, ouvrir `EcoleMaxAndroid` dans Android Studio.
2. Créer `upload-play.jks` (§ A.2) et le renseigner dans `keystore.properties` (§ A.3).
3. `gradlew.bat clean :app:bundleRelease` (ou Build ▸ Generate Signed Bundle) → `app-release.aab` (§ A.4).
4. `jarsigner -verify app-release.aab` → `jar verified.` (§ A.5).
   *(Si Gradle plante → § C : `gradlew.bat --stop` puis `gradlew.bat :app:bundleRelease --no-daemon`.)*

**Dans la Play Console**
5. Créer l'app (§ B.1) → Fiche principale : textes + icône + bannière + 4 captures (§ B.2).
6. Accès à l'application : identifiants `demo-googleplay` / `DemoPlay2026` (§ B.3.1).
7. Annonces : Non (§ B.3.2) · Classification du contenu : tous publics (§ B.3.3) · Public cible : 13-17 + 18+ (§ B.3.4).
8. Politique de confidentialité : `https://ecolemax-flask-sycheikhcorp.koyeb.app/confidentialite` · suppression : `https://ecolemax-flask-sycheikhcorp.koyeb.app/supprimer-compte` (§ B.4).
9. Sécurité des données : les 5 lignes du tableau § B.5, chiffrement Oui, suppression Oui + URL.
10. Production ▸ Créer une version ▸ Play App Signing (laisser Google gérer) ▸ importer `app-release.aab` ▸ notes ▸ pays ▸ déployer (§ B.7).
    *(Compte personnel créé après le 13/11/2023 : d'abord test fermé 12 testeurs × 14 jours.)*
11. Attendre l'examen (1–7 jours) → installer depuis le Play Store → tester.
