#!/bin/bash
set -e
echo "=========================================================="
echo " Building Eclipse SDV Native Android Cluster APK"
echo "=========================================================="
flutter pub get
flutter build apk --release
echo ""
echo "Build complete! Output APK:"
ls -lh build/app/outputs/flutter-apk/app-release.apk
