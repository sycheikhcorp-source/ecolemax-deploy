# ÉcoleMax — projet Android Studio (1.0.2)

Projet Gradle complet, prêt à ouvrir dans Android Studio. Il compile **exactement** l'application
publiée (même code Java, mêmes ressources, mêmes assets web, même clé de signature).

---

## 1. Ouvrir le projet

1. Décompresser `EcoleMaxAndroid.zip` (par ex. dans `Documents/EcoleMaxAndroid`).
2. Android Studio → **File ▸ Open…** → choisir le dossier `EcoleMaxAndroid` (celui qui contient
   `settings.gradle`, `build.gradle` et le dossier `app/`).
3. Attendre la fin de la synchronisation Gradle (« Gradle sync »). Android Studio télécharge
   Gradle 8.14.3 et le plugin Android 8.13.2 automatiquement (connexion Internet requise la 1re fois).
4. Si Android Studio demande le SDK : accepter **Android 16 (API 36)** et **Build-Tools 36.0.0**.

> JDK : Android Studio embarque le JDK 17 nécessaire. Réglage conseillé :
> **Settings ▸ Build, Execution, Deployment ▸ Build Tools ▸ Gradle ▸ Gradle JDK : 17 (embarqué)**.

## 2. Quel build variant choisir ?

Dans le panneau **Build Variants** (menu **View ▸ Tool Windows ▸ Build Variants**), choisir :

| Variant | À quoi il sert | Signature |
|---|---|---|
| **release** ✅ | **CELUI À CHOISIR** pour Google Play (AAB) et pour l'APK distribué aux élèves | clé ÉcoleMax (`keystore/ecolemax.keystore`) |
| debug | uniquement pour tester sur un téléphone pendant le développement | clé de débogage d'Android Studio (non publiable) |

Le variant `release` est déjà configuré pour signer tout seul grâce au fichier
`keystore.properties` placé à la racine du projet : **aucune saisie de mot de passe à refaire**.

## 3. Où sont les clés du keystore ?

| Élément | Valeur |
|---|---|
| Fichier | `keystore/ecolemax.keystore` (dans ce projet **et** dans `apk-build/ecolemax.keystore` du dépôt GitHub) |
| Type | JKS |
| Alias | `ecolemax` |
| Mot de passe du keystore | `ecolemax2026` |
| Mot de passe de la clé | `ecolemax2026` |
| DN du certificat | `CN=EcoleMax, OU=Mobile, O=EcoleMax, L=Dakar, C=SN` |
| Empreinte SHA-256 | `d032ac58744e0948b468ed621b486aac0fae708d8853a9cf3a912151bc55dd05` |

Ces valeurs sont aussi dans `keystore.properties` (relu automatiquement par `app/build.gradle`).
**Sauvegardez `ecolemax.keystore`** : c'est lui qui permet de mettre à jour l'application sans
désinstaller.

Générer un nouveau keystore (facultatif, par ex. une clé d'upload dédiée à Google Play) :

```bash
keytool -genkeypair -v -keystore upload-play.jks -storetype JKS \
  -alias ecolemax -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass MOT_DE_PASSE -keypass MOT_DE_PASSE \
  -dname "CN=EcoleMax, OU=Mobile, O=EcoleMax, L=Dakar, C=SN"
```
puis mettre à jour `keystore.properties` (`storeFile`, `storePassword`, `keyAlias`, `keyPassword`).

## 4. Générer l'AAB (Google Play)

**En ligne de commande :**

```bash
cd EcoleMaxAndroid
./gradlew bundleRelease          # Windows : gradlew.bat bundleRelease
# → app/build/outputs/bundle/release/app-release.aab
```

**Dans Android Studio :** menu **Build ▸ Generate Signed App Bundle / APK… ▸ Android App Bundle ▸
Release ▸ Finish**. Le fichier arrive dans `app/release/`.

**APK de test (même signature que l'APK publié) :**

```bash
./gradlew assembleRelease
# → app/build/outputs/apk/release/app-release.apk
```

## 5. Avant chaque nouvelle publication

Dans `app/build.gradle`, augmenter :

```groovy
versionCode 4          // +1 à chaque envoi sur Google Play (obligatoire, jamais deux fois le même)
versionName "1.0.3"    // nom affiché
```

## 6. Structure du projet

```
EcoleMaxAndroid/
├── settings.gradle            dépôts + nom du projet
├── build.gradle               plugin Android 8.13.2
├── gradle.properties
├── keystore.properties        identifiants de signature (relus par app/build.gradle)
├── keystore/ecolemax.keystore clé de signature ÉcoleMax
├── gradlew / gradlew.bat      lanceur Gradle (wrapper 8.14.3)
└── app/
    ├── build.gradle           compileSdk 36 · minSdk 23 · targetSdk 36 · versionCode 3
    └── src/main/
        ├── AndroidManifest.xml
        ├── java/sn/ecolemax/app/MainActivity.java   WebView + sélecteur de photo + liens
        ├── java/sn/ecolemax/app/SystemBars.java     mode bord à bord Android 15/16
        ├── res/                  icône adaptative + monochrome, nom de l'app
        └── assets/www/           l'interface élève embarquée (index.html, app.js, icônes)
```

## 7. Mettre à jour l'interface web embarquée

L'interface est dans `app/src/main/assets/www/`. Elle est copiée depuis le site
(`app.html` → `index.html` avec l'adresse de l'API injectée, `app.js`, icônes). Après modification,
relancer `./gradlew bundleRelease`.

## 8. Notes Google Play

- Cible : **targetSdk 36 (Android 16)** — niveau exigé par Google Play.
- Compatible **Android 6 → Android 16** (minSdk 23).
- Package : `sn.ecolemax.app`.
- Signer avec la clé fournie ou, mieux, activer **Play App Signing** (recommandé par Google) et
  garder le keystore comme *upload key*.
