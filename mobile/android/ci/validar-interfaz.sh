#!/usr/bin/env bash
set -euo pipefail

./gradlew --no-daemon :app:connectedDebugAndroidTest

adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r -t app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk

destino=app/build/reports/preview
mkdir -p "$destino"
adb shell am instrument -w \
  -e class 'cl.sgr.android.SgrAndroidTest#nativeDemoPanelAndLogout' \
  -e captureUi true \
  cl.sgr.integracion.android.test/androidx.test.runner.AndroidJUnitRunner > "$destino/resultado.txt"
grep -F 'OK (1 test)' "$destino/resultado.txt"

for pantalla in panel tubo; do
  adb exec-out run-as cl.sgr.integracion.android cat "files/demo-$pantalla.png" > "$destino/$pantalla.png"
  test -s "$destino/$pantalla.png"
done
