# ÉcoleMax — APK 1.0.2 (Android 6 → Android 16)

**24 décembre 2026** · paquet `sn.ecolemax.app` · versionCode **3** · versionName **1.0.2**

## Fichier livré

| Élément | Valeur |
|---|---|
| Fichier | `EcoleMax.apk` (racine) — copie d'archive : `projet/telechargements/EcoleMax-1.0.2.apk` — produit par `./gradlew :app:assembleRelease` dans `android-studio/` |
| Taille | 145 315 octets (142 Ko) — fichier compilé par **Gradle / Android Studio** (`:app:assembleRelease`) |
| SHA-256 | `7e8ab294619cf26ca2be3b3a1e14483abd6af4d47acb55e9f578386b29d8ca30` |
| Lien public | https://ecolemax-flask-sycheikhcorp.koyeb.app/EcoleMax.apk |

## Compatibilité (vérifiée avec `aapt2` + `apksigner`)

| Point de contrôle | Résultat |
|---|---|
| minSdk | **23** → Android 6.0 et plus (couvre Android 12, 13, 14, 15, 16) |
| targetSdk | **36** (Android 16) — niveau exigé par Google Play depuis le 31/08/2026 |
| compileSdk | 36 (build-tools 36.0.0, plateforme android-36) |
| Signature v1 (JAR) | ✅ |
| Signature v2 (APK Signature Scheme v2) | ✅ (obligatoire depuis Android 12) |
| Signature v3 | ✅ |
| Alignement ZIP (`zipalign -c 4`) | ✅ |
| Clé de signature | `CN=EcoleMax, OU=Mobile, O=EcoleMax, L=Dakar, C=SN` |
| Empreinte SHA-256 de la clé | `d032ac58744e0948b468ed621b486aac0fae708d8853a9cf3a912151bc55dd05` |

> La clé est **la même que pour 1.0.0 et 1.0.1** : les élèves déjà équipés mettent à jour
> par simple installation par-dessus, sans désinstaller et sans perdre leur compte.

## Ce qui a été amélioré dans cette version

1. **targetSdk 36** (au lieu de 34) — installable et accepté sur les Android de dernière génération.
2. **Icône adaptative** (`mipmap-anydpi-v26` + `monochrome`) — l'icône s'adapte aux masques
   ronds / carrés / « squircle » des lanceurs Android 8 → 16, et suit le thème dynamique Android 13+.
3. **Mode bord à bord** (obligatoire à partir d'Android 15) : les zones système (barre d'état,
   barre de navigation, encoche, clavier) sont gérées proprement — plus de contenu masqué.
4. **Sélecteur de photo natif** : le bouton « photo » de l'app ouvre la galerie du téléphone
   (avant : rien ne se passait, la WebView ignorait le champ fichier).
5. **Accès `file://` + CORS débloqué** dans la WebView : l'application embarquée
   (`assets/www/index.html`) peut appeler l'API `https://ecolemax-flask-sycheikhcorp.koyeb.app`.
6. **Liens externes** (WhatsApp, tel:, mailto:, autres sites) ouverts dans le navigateur du téléphone
   tandis que le site ÉcoleMax reste dans l'application.
7. **Navigateur intégré** : retour arrière Android géré, état de la page conservé (rotation, veille),
   cache et stockage local activés (session conservée entre deux ouvertures).
8. **Agent utilisateur** enrichi (`EcoleMaxApp/1.0.2`) pour identifier les connexions venant de l'app.
9. **Thème système clair/sombre des barres** géré (icônes de barre d'état lisibles).

## Comment reconstruire (reproductible)

```bash
# Outils : JDK 17 + build-tools 36.0.0 + plateforme android-36
cd apk-build && bash construire-apk.sh   # aapt2 -> javac -> d8 -> zipalign -> apksigner v1+v2+v3
```

Le script `apk-build/construire-apk.sh` refait l'APK de bout en bout et réimprime les
vérifications de signature et d'alignement.


## Build Gradle vs build aapt2 (24/12/2026 — 12h45 UTC)

L'APK publié sur `/EcoleMax.apk` est désormais celui **compilé par Gradle / Android Studio**
(`android-studio/app/build/outputs/apk/release/app-release.apk`, 145 315 octets, SHA-256
`7e8ab294…d8ca30`). Il remplace le build aapt2 précédent (149 377 octets, SHA-256 `00bd28b5…b9b36b5`),
avec exactement le même contenu applicatif :

| Contrôle | Résultat |
|---|---|
| Code Java | identique (`MainActivity.java` + `SystemBars.java`) |
| Assets web (`assets/www/*`) | **identiques octet pour octet** (md5 comparés fichier par fichier) |
| Métadonnées | `sn.ecolemax.app` · versionCode 3 · versionName 1.0.2 · minSdk 23 · targetSdk 36 |
| Signature | v1 + v2 + v3 · clé ÉcoleMax `d032ac58…` (même clé → mise à jour sans désinstallation) |
| Alignement ZIP | `zipalign -c 4` OK |
| Icône adaptative | présente (`res/mipmap-anydpi-v26/ic_launcher.xml` → `res/BW.xml` après compilation) |

## Vérifications faites en ligne (24/12/2026, 11h45 UTC)

| Contrôle | Résultat |
|---|---|
| `GET /EcoleMax.apk` | ✅ 200 · 145 315 octets · SHA-256 identique au fichier construit par Gradle |
| Signature du fichier **téléchargé depuis Render** | ✅ v1 + v2 + v3 · même clé (empreinte `d032ac58…`) |
| Alignement du fichier téléchargé | ✅ `zipalign -c 4` |
| Manifeste du fichier téléchargé | ✅ `sn.ecolemax.app` 1.0.2 (code 3) · minSdk 23 · targetSdk 36 |
| Assets embarqués | ✅ `index.html` + `app.js` (syntaxe vérifiée) + API injectée `https://ecolemax-flask-sycheikhcorp.koyeb.app` |
| Site, app élève, dashboard, page de téléchargement | ✅ HTTP 200 |
| Inscription réelle (canal « app ») puis connexion du **même compte** sur le site | ✅ compte créé, visible immédiatement dans le dashboard admin (canal *app*, dernière activité *site*) |
| Dashboard admin : stats, liste utilisateurs, suppression | ✅ (les 2 comptes de test créés pour la vérification ont été supprimés) |
| Professeur IA (`/api/ai/ask`) | ✅ 200 (moteur local ÉcoleMax, 0,8 s) |
| `/health` | ✅ version 2.5.0 · build v4-2026-12-24 |

> **Incident corrigé au passage** : un APK périmé (1.0.1, targetSdk 34) réapparaissait sur
> `/EcoleMax.apk` après chaque démarrage du serveur. La route sert désormais en priorité un
> fichier versionné (`EcoleMax-1.0.2.apk`), ce qui rend le téléchargement déterministe.

## Bundle Google Play (AAB) — `EcoleMax.aab`

| Élément | Valeur |
|---|---|
| Fichier | `EcoleMax.aab` (racine) · `/EcoleMax.aab` · archive `projet/telechargements/EcoleMax-1.0.2.aab` |
| Taille | 136 327 octets |
| SHA-256 | `f26600de10ef010fa4bd75dcb6c9091539e53d0e617fa71cdc2408dd563048b4` |
| Construction | **Gradle `:app:bundleRelease`** (plugin Android 8.13.2, Gradle 8.14.3, JDK 17) |
| Manifeste vérifié (`bundletool dump manifest`) | `sn.ecolemax.app` · versionCode **3** · versionName **1.0.2** · minSdk **23** · targetSdk **36** · compileSdk **36** |
| Signature | JAR SHA-256 vérifiée (`jarsigner -verify` → *jar verified*), clé ÉcoleMax `d032ac58…` |
| Validation | `bundletool validate` → OK (module `base`, 7 assets, 1 dex, 6 densités d'icônes) |
| Envoi Play Console | Production ▸ Créer une version ▸ Importer `EcoleMax.aab` (c'est le seul format accepté pour une nouvelle app depuis 2021) |

## Projet Android Studio — `EcoleMaxAndroid-1.0.2.zip`

| Élément | Valeur |
|---|---|
| Téléchargement | https://ecolemax-flask-sycheikhcorp.koyeb.app/telechargements/EcoleMax-AndroidStudio-1.0.2.zip (198 083 octets) |
| Dossier source dans le dépôt | `android-studio/` |
| Contenu | `settings.gradle`, `build.gradle`, `gradle.properties`, `keystore.properties`, `gradlew`/`gradlew.bat` (wrapper 8.14.3), `keystore/ecolemax.keystore`, `app/build.gradle`, `app/src/main/{AndroidManifest.xml,java,res,assets}`, `README.md` |
| Variant à choisir | **release** (panneau *Build Variants*) — signé automatiquement par la clé ÉcoleMax |
| Vérifié | `gradle :app:bundleRelease` + `:app:assembleRelease` exécutés dans le dossier → AAB + APK signés v1+v2+v3, mêmes métadonnées que l'APK publié |
| Clés du keystore | `keystore/ecolemax.keystore` · alias `ecolemax` · storepass/keypass `ecolemax2026` (détaillé dans `keystore/INFOS.txt` et `README.md`) |


## Disponibilité observée le 24/12 après-midi

| Heure (UTC) | Constat |
|---|---|
| 12:46 | Déploiement du build Gradle : `/EcoleMax.apk` = 145 315 octets, SHA-256 `7e8ab294…` ✅ |
| 12:51 → 12:57 | **~5 minutes sans réponse** (HTTP 000 / timeouts) sur tout le site — instance Render indisponible, sans action de ma part (nouveau démarrage à 12:58, données intactes : aucun compte perdu) |
| 12:58 → 13:12 | Service stable : 6/6 appels `/health` en 200, 0,6 à 2,1 s |
| 13:03 | Commit `5fc3500` poussé (page de téléchargement dynamique) — **pas encore pris en compte par Render** au moment du rapport (uptime inchangé) |

> À surveiller avant le test : si Render coupe le service quelques minutes (free tier), prévenir les
> élèves d'attendre et réessayer. La page `telecharger.html` en ligne affiche encore « 146 Ko » (ancien
> APK aapt2) alors que le fichier servi est le build Gradle (142 Ko) : sans conséquence sur le
> téléchargement, le lien `/EcoleMax.apk` sert bien la version Gradle signée.

## Installation sur un téléphone

1. Ouvrir https://ecolemax-flask-sycheikhcorp.koyeb.app/telecharger.html sur le téléphone (ou scanner le QR du site).
2. Télécharger l'APK, puis « Installer » (autoriser « Installer des applications inconnues » pour le navigateur).
3. Se connecter avec le compte créé sur le site : **le même compte fonctionne sur le site, dans l'app et dans le dashboard**.

⚠️ Les élèves qui avaient installé l'ancienne application `com.ecolemax.app` (v2.4.x, signée avec une
autre clé) doivent la désinstaller : la nouvelle porte l'identifiant `sn.ecolemax.app`.
