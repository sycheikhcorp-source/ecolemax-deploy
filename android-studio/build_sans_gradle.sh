#!/usr/bin/env bash
# ============================================================================
#  ÉcoleMax — construction de l'APK signé SANS Gradle ni Android Studio
#  (javac + d8 + aapt2 + apksigner). Utile sur une machine sans SDK complet
#  ou quand Gradle n'est pas disponible.
#
#  Prérequis :
#    • JDK 17           (export JAVA_HOME=/chemin/jdk-17)
#    • build-tools 34   (aapt2, d8, zipalign, apksigner) → BT=/chemin/build-tools
#    • android.jar 36   (platform-36)                     → AJ=/chemin/android-36/android.jar
#
#  Usage :  BT=... AJ=... ./build_sans_gradle.sh https://ecolemax.onrender.com
#
#  L'APK produit contient :
#    • la permission android.permission.CAMERA (photo d'exercice → IA),
#    • l'activité MainActivity + le fournisseur PhotoProvider (appareil photo),
#    • les pages de l'application (assets/www) reliées à l'adresse passée en argument.
# ============================================================================
set -euo pipefail

API="${1:-https://ecolemax.onrender.com}"
: "${BT:?definir BT=/chemin/build-tools (aapt2, d8, zipalign, apksigner)}"
: "${AJ:?definir AJ=/chemin/android-36/android.jar}"
: "${JAVA_HOME:?definir JAVA_HOME (JDK 17)}"
export PATH="$JAVA_HOME/bin:$PATH"

ICI="$(cd "$(dirname "$0")" && pwd)"
SRC="$ICI/app/src/main"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "[1/6] Pages de l'application (assets/www)"
mkdir -p "$TMP/assets/www"
cp "$ICI/../projet/app.js" "$TMP/assets/www/app.js"
cp "$SRC/assets/www/"*.png "$SRC/assets/www/"*.ico "$SRC/assets/www/manifest.json" "$TMP/assets/www/" 2>/dev/null || true
python3 - "$ICI/../projet/app.html" "$TMP/assets/www/index.html" "$API" <<'PY'
import sys
src, dst, api = sys.argv[1], sys.argv[2], sys.argv[3]
h = open(src, encoding="utf-8").read()
h = h.replace('href="/static/icone-ecolemax.png"', 'href="icon-192.png"')
balise = '<script>window.__ECOLEMAX_API__ = "%s";</script>\n' % api
h = h.replace('<script src="app.js" defer></script>', balise + '<script src="app.js" defer></script>', 1)
open(dst, "w", encoding="utf-8").write(h)
PY

echo "[2/6] Adresse du serveur dans MainActivity.java"
sed -i "s|private static final String API_BASE = \"[^\"]*\"|private static final String API_BASE = \"$API\"|" \
    "$SRC/java/sn/ecolemax/app/MainActivity.java"

echo "[3/6] Ressources + manifeste (aapt2)"
mkdir -p "$TMP/gen"
"$BT/aapt2" compile --dir "$SRC/res" -o "$TMP/res.zip"
"$BT/aapt2" link -o "$TMP/base.apk" -I "$AJ" --manifest "$SRC/AndroidManifest.xml" \
    "$TMP/res.zip" --java "$TMP/gen" --min-sdk-version 23 --target-sdk-version 36

echo "[4/6] Java -> DEX"
mkdir -p "$TMP/classes" "$TMP/dex"
javac -encoding UTF-8 -source 8 -target 8 -nowarn -bootclasspath "$AJ" -classpath "$TMP/gen" \
    -d "$TMP/classes" $(find "$SRC/java" "$TMP/gen" -name "*.java")
"$BT/d8" --lib "$AJ" --min-api 23 --release --output "$TMP/dex" $(find "$TMP/classes" -name "*.class")

echo "[5/6] Assemblage de l'APK"
python3 - "$TMP" <<'PY'
import sys, os, zipfile
t = sys.argv[1]
out = os.path.join(t, "unsigned.apk")
with zipfile.ZipFile(os.path.join(t, "base.apk")) as base, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for it in base.infolist():
        zi = zipfile.ZipInfo(it.filename, date_time=(2026, 12, 24, 20, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, base.read(it.filename))
    zi = zipfile.ZipInfo("classes.dex", date_time=(2026, 12, 24, 20, 0, 0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(zi, open(os.path.join(t, "dex", "classes.dex"), "rb").read())
    for root, _d, files in os.walk(os.path.join(t, "assets")):
        for f in files:
            p = os.path.join(root, f)
            zi = zipfile.ZipInfo(p[len(t) + 1:].replace("\\", "/"), date_time=(2026, 12, 24, 20, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(p, "rb").read())
PY

echo "[6/6] Alignement + signature (même clé que les versions précédentes)"
"$BT/zipalign" -f -p 4 "$TMP/unsigned.apk" "$TMP/aligned.apk"
KS_PROPS="$ICI/keystore.properties"
lire() { grep "^$1=" "$KS_PROPS" | cut -d= -f2- ; }
"$BT/apksigner" sign \
    --ks "$ICI/$(lire storeFile)" --ks-key-alias "$(lire keyAlias)" \
    --ks-pass "pass:$(lire storePassword)" --key-pass "pass:$(lire keyPassword)" \
    --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
    --min-sdk-version 23 --out "$ICI/../EcoleMax-1.0.4.apk" "$TMP/aligned.apk"
cp "$ICI/../EcoleMax-1.0.4.apk" "$ICI/../EcoleMax.apk"

echo "--- Vérification ---"
"$BT/apksigner" verify --print-certs "$ICI/../EcoleMax-1.0.4.apk" | head -4
"$BT/aapt2" dump badging "$ICI/../EcoleMax-1.0.4.apk" | grep -E "^package|uses-permission|sdkVersion|targetSdkVersion"
echo "TERMINE : $ICI/../EcoleMax-1.0.4.apk"
