#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
ANDROID="$ROOT/android"
AJ="$ROOT/build-tools-dl/platform36/android-36/android.jar"
PLATFORM23_JAR="/usr/lib/android-sdk/platforms/android-23/android.jar"
R8_JAR="$ROOT/build-tools-dl/r8.jar"
OUT="$ROOT/dist"

cd "$ROOT"
python3 build_html.py
cp "$ROOT/dist/index.html" "$ANDROID/assets/index.html"

cd "$ANDROID"
rm -rf build
mkdir -p build/classes build/dex
aapt2 compile --dir res -o build/res.zip
# aapt2 from Debian is old (2.19) and cannot read the API 36 framework resource
# table, so resources are linked against API 23 while Java/dex target API 36.
aapt2 link -o build/base.apk \
  -I "$PLATFORM23_JAR" \
  --manifest AndroidManifest.xml \
  -R build/res.zip -A assets --auto-add-overlay

javac --release 8 -classpath "$AJ" -d build/classes \
  $(find src -name '*.java')
java -cp "$R8_JAR" com.android.tools.r8.D8 --release --min-api 26 --lib "$AJ" \
  --output build/dex $(find build/classes -name '*.class')

python3 - <<'PY'
import zipfile
with zipfile.ZipFile('build/base.apk') as zin, zipfile.ZipFile('build/withdex.apk', 'w') as zout:
    for info in zin.infolist():
        zout.writestr(info, zin.read(info.filename))
    zout.write('build/dex/classes.dex', 'classes.dex', compress_type=zipfile.ZIP_DEFLATED)
PY

if [ ! -f debug.keystore ]; then
  keytool -genkeypair -v -keystore debug.keystore \
    -storepass android -keypass android -alias androiddebugkey \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1
fi

zipalign -f -p 4 build/withdex.apk build/aligned.apk
apksigner sign --ks debug.keystore --ks-pass pass:android \
  --ks-key-alias androiddebugkey --key-pass pass:android \
  --out build/earth-globe-preview.apk build/aligned.apk

mkdir -p "$OUT"
cp build/earth-globe-preview.apk "$OUT/earth-globe-preview.apk"
apksigner verify --verbose --print-certs "$OUT/earth-globe-preview.apk" | head -8
echo "Built $OUT/earth-globe-preview.apk"
