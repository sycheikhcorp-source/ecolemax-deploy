# Archives APK / AAB

Les anciennes archives (1.0.0 → 1.0.3) ont été retirées le 2026-12-24 : elles
pointaient encore vers l'ancien hébergeur (Render), qui n'est plus utilisé.

La version courante est servie directement par l'application :

- APK Android : `/EcoleMax.apk` (toujours la version la plus récente) → `EcoleMax-1.0.4.apk`
- AAB Google Play : `/EcoleMax.aab` → `EcoleMax-1.0.4.aab`

Pour reconstruire : `cd android-studio && ./build_apk.sh https://ecolemax-flask-sycheikhcorp.koyeb.app`
