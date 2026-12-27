#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
candidate=false
test_only=false
for option in "$@"; do
    case "$option" in
        --candidate) candidate=true ;;
        --test) test_only=true ;;
        *) echo "Unknown option: $option" >&2; exit 2 ;;
    esac
done
: "${JAVA_HOME:?Set JAVA_HOME}" "${ANDROID_JAR:?Set ANDROID_JAR}" "${BUILD_TOOLS:?Set BUILD_TOOLS}"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p app/build
tmp=$(mktemp -d "$PWD/app/build/run.XXXXXXXX")
mkdir "$tmp/tests" "$tmp/classes" "$tmp/dex"
javac -Xlint:all -Werror -d "$tmp/tests" app/src/Lights.java app/src/Colors.java app/src/ColorChoice.java app/src/Output.java app/src/Idle.java app/src/Playback.java app/src/Recovery.java app/src/Tuning.java app/tests/*.java
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.LightsTest
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.StudioTest
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.PlaybackTest
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.RecoveryTest
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.IdleTest
java -ea -cp "$tmp/tests" io.github.sgorman71.rgblab.ColorChoiceTest
javac -Xlint:all -Werror --release 8 -classpath "$ANDROID_JAR" -d "$tmp/classes" app/src/*.java
manifest=app/AndroidManifest.xml
if $candidate; then
    python3 -B scripts/r9-app.py "$manifest" "$tmp/AndroidManifest.xml"
    manifest="$tmp/AndroidManifest.xml"
fi
if $test_only; then exit 0; fi
: "${LAB_KEYS:?Use a private directory outside the repository}"
mkdir -p "$LAB_KEYS"
if [[ ! -e "$LAB_KEYS/lab.p12" ]]; then
    (set -C; openssl rand -hex 32 > "$LAB_KEYS/password")
    keytool -genkeypair -alias lab -keyalg RSA -keysize 3072 -validity 3650 \
        -dname "CN=RGB Lab development" -storetype PKCS12 -keystore "$LAB_KEYS/lab.p12" \
        -storepass:file "$LAB_KEYS/password" -keypass:file "$LAB_KEYS/password"
fi
"$BUILD_TOOLS/aapt2" compile --dir app/res -o "$tmp/resources.zip"
"$BUILD_TOOLS/aapt2" link -I "$ANDROID_JAR" --manifest "$manifest" \
    -o "$tmp/base.apk" "$tmp/resources.zip"
jar cf "$tmp/classes.jar" -C "$tmp/classes" .
"$BUILD_TOOLS/d8" --lib "$ANDROID_JAR" --min-api 29 --output "$tmp/dex" "$tmp/classes.jar"
zip -qj "$tmp/base.apk" "$tmp/dex/classes.dex"
if $candidate; then
    python3 -B scripts/r9-app.py --normalize-apk "$tmp/base.apk" "$tmp/normalized.apk"
    mv "$tmp/normalized.apk" "$tmp/base.apk"
fi
"$BUILD_TOOLS/zipalign" -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
"$BUILD_TOOLS/apksigner" sign --ks "$LAB_KEYS/lab.p12" --ks-key-alias lab \
    --ks-pass "file:$LAB_KEYS/password" --out "$tmp/rgb-lab.apk" "$tmp/aligned.apk"
"$BUILD_TOOLS/apksigner" verify --verbose "$tmp/rgb-lab.apk"
"$BUILD_TOOLS/zipalign" -c 4 "$tmp/rgb-lab.apk"
"$BUILD_TOOLS/aapt2" dump permissions "$tmp/rgb-lab.apk" | tee "$tmp/permissions.txt"
sed -n "s/^uses-permission: name='\([^']*\)'.*/\1/p" "$tmp/permissions.txt" | sort > "$tmp/actual"
printf '%s\n' android.permission.FOREGROUND_SERVICE android.permission.RECEIVE_BOOT_COMPLETED > "$tmp/expected"
if $candidate; then
    printf '%s\n' android.permission.FOREGROUND_SERVICE_SPECIAL_USE >> "$tmp/expected"
    sort -o "$tmp/expected" "$tmp/expected"
fi
diff -u "$tmp/expected" "$tmp/actual"
count=2
output=app/build/rgb-lab.apk
if $candidate; then count=3; output=app/build/rgb-lab-candidate.apk; fi
test "$(grep -c 'uses-permission' "$tmp/permissions.txt")" = "$count"
cp "$tmp/rgb-lab.apk" "$output"
shasum -a 256 "$output"
