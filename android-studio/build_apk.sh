#!/bin/sh
# ─────────────────────────────────────────────────────────────────────────────
#  Construit l'APK ÉcoleMax signé (release) avec l'adresse du serveur voulue.
#
#     ./build_apk.sh https://ecolemax-xxxx.koyeb.app
#
#  L'adresse est écrite aux DEUX endroits qui la contiennent :
#    • app/src/main/assets/www/index.html   → window.__ECOLEMAX_API__ (le JS de l'app)
#    • app/src/main/java/.../MainActivity.java → API_BASE (navigation interne WebView)
#
#  Prérequis : JAVA_HOME (JDK 17) et ANDROID_HOME (SDK avec platform 36 + build-tools 36).
#  La clé de signature est lue dans keystore.properties (même clé que 1.0.0 → 1.0.3,
#  donc les élèves installés peuvent mettre à jour par-dessus sans désinstaller).
# ─────────────────────────────────────────────────────────────────────────────
set -e

if [ -z "$1" ]; then
    echo "usage: $0 <url_api>   ex: $0 https://ecolemax-xxxx.koyeb.app" >&2
    exit 1
fi
URL="$(printf '%s' "$1" | sed 's:/*$::')"

case "$URL" in
    https://*) ;;
    *) echo "L'URL doit commencer par https:// (reçu: $URL)" >&2; exit 1 ;;
esac

ICI="$(cd "$(dirname "$0")" && pwd)"
ASSETS="$ICI/app/src/main/assets/www/index.html"
JAVA="$ICI/app/src/main/java/sn/ecolemax/app/MainActivity.java"

sed -i "s|window.__ECOLEMAX_API__ = \"[^\"]*\"|window.__ECOLEMAX_API__ = \"$URL\"|" "$ASSETS"
sed -i "s|private static final String API_BASE = \"[^\"]*\"|private static final String API_BASE = \"$URL\"|" "$JAVA"

echo "[1/3] URL injectée : $URL"
grep -n '__ECOLEMAX_API__' "$ASSETS"
grep -n 'API_BASE =' "$JAVA"

echo "[2/3] Compilation (gradle assembleRelease)..."
cd "$ICI"
: "${GRADLE_CMD:=./gradlew}"
$GRADLE_CMD assembleRelease --no-daemon

APK="$ICI/app/build/outputs/apk/release/app-release.apk"
if [ ! -f "$APK" ]; then
    echo "APK introuvable : $APK" >&2
    exit 1
fi

echo "[3/3] Copie vers la racine du dépôt"
cp "$APK" "$ICI/../EcoleMax-1.0.4.apk"
cp "$APK" "$ICI/../EcoleMax.apk"
ls -la "$ICI/../EcoleMax-1.0.4.apk" "$ICI/../EcoleMax.apk"
echo "TERMINE."
