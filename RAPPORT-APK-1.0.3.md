# Rapport — APK / AAB ÉcoleMax 1.0.3 (24 décembre 2026)

## Ce qui a changé depuis 1.0.2
- **Suppression du compte dans l'application** (exigence Google Play) : Profil ▸ 🗑️ Supprimer mon compte
  (double confirmation → `POST /api/account/delete`). Le bouton n'existait pas dans 1.0.2 (l'API existait déjà).
- **Page publique** `/supprimer-compte` (`projet/supprimer-compte.html`) : étapes dans l'app, suppression immédiate,
  demande par e-mail sous 7 jours, tableau de ce qui est effacé. Servie par `app.py` (avant : redirigeait vers la politique de confidentialité).
- `versionCode` **4**, `versionName` **1.0.3** ; `minSdk 23` (Android 6), `targetSdk 36` (Android 16).
- `telecharger.html` : « Version 1.0.3 · 142 Ko · Android 6 → Android 16 (signature v1+v2+v3, build Gradle) ».
- `APK_CANDIDATS` : 1.0.3 → 1.0.2 → `EcoleMax.apk`.
- Captures Play : `05-dashboard.png` déplacée dans `play-store/hors-play/` (tableau de bord admin + fragments de clés API).

## Fichiers produits (build Gradle, même clé `ecolemax.keystore`)
| Fichier | Taille | SHA-256 |
|---|---|---|
| `EcoleMax.aab` = `EcoleMax-1.0.3.aab` = `projet/telechargements/EcoleMax-1.0.3.aab` | 136 778 o | `9dcf5adfde79b3d4181aed018b472b1c8f17f32bc8932d6d1ac5ae91c7457b52` |
| `EcoleMax.apk` = `EcoleMax-1.0.3.apk` = `projet/telechargements/EcoleMax-1.0.3.apk` | 145 753 o | `4f82542d7924066b48d7036ea47e81457fc422e45c3c9249add75fc40bb7b994` |
| `projet/telechargements/EcoleMax-AndroidStudio-1.0.3.zip` | 196 193 o | projet Android Studio (sans clé privée ni build) |

## Vérifications réelles
- `apksigner verify` : v1 ✔ v2 ✔ v3 ✔ — cert `d032ac58…55dd05` (CN=EcoleMax).
- `aapt2 dump badging` : `sn.ecolemax.app` · versionCode 4 · versionName 1.0.3 · targetSdk 36 · minSdk 23.
- `jarsigner -verify` sur l'AAB : vérifié. `bundletool validate` : bundle valide.
- Assets embarqués : `index.html` et `app.js` contiennent bien `supprimerMonCompte`.
- Test local port 8000 : `/supprimer-compte` 200 (nouvelle page), `/telecharger.html` « Version 1.0.3 », APK/AAB servis avec les bons SHA-256.
- Cycle réel testé : inscription → `POST /api/account/delete` (Bearer) → 200 `ok` → connexion refusée ensuite.
- Compte de test Play créé sur la prod : `demo-googleplay` / `DemoPlay2026` (id 1110, essai gratuit 24 h).

## Guide de publication
`GUIDE-PUBLICATION-GOOGLE-PLAY.md` (v3.0) : clé d'upload, Play App Signing, bundle release, fiche du store,
data safety, public cible, import AAB, commandes Gradle de secours, point de vigilance paiements.
