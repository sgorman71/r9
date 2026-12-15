#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../settings-shortcut"
: "${JAVA_HOME:?}" "${ANDROID_JAR:?}" "${BUILD_TOOLS:?}" "${LAB_KEYS:?Build RGB Lab first}"
export PATH="$JAVA_HOME/bin:$BUILD_TOOLS:$PATH"
mkdir -p build
tmp=$(mktemp -d "$PWD/build/run.XXXXXXXX")
mkdir "$tmp/classes" "$tmp/dex"
javac -Xlint:all -Werror --release 8 -classpath "$ANDROID_JAR" -d "$tmp/classes" src/*.java
aapt2 compile --dir res -o "$tmp/resources.zip"
aapt2 link -I "$ANDROID_JAR" --manifest AndroidManifest.xml -o "$tmp/base.apk" "$tmp/resources.zip"
jar cf "$tmp/classes.jar" -C "$tmp/classes" .
d8 --lib "$ANDROID_JAR" --min-api 29 --output "$tmp/dex" "$tmp/classes.jar"
zip -qj "$tmp/base.apk" "$tmp/dex/classes.dex"
zipalign -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
apk="$tmp/settings-shortcut.apk"
apksigner sign --ks "$LAB_KEYS/lab.p12" --ks-key-alias lab --ks-pass "file:$LAB_KEYS/password" \
    --out "$apk" "$tmp/aligned.apk"
apksigner verify --verbose "$apk"
zipalign -c 4 "$apk"
aapt2 dump permissions "$apk" > "$tmp/permissions"
cat "$tmp/permissions"
if grep -q 'uses-permission' "$tmp/permissions"; then exit 1; fi
aapt2 dump badging "$apk" | grep "^launchable-activity: name='io.github.sgorman71.r9settings.Shortcut'"
cp "$apk" build/settings-shortcut.apk
