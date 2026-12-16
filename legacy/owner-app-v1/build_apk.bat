@echo off
echo ==========================================================
echo  Building Eclipse SDV Native Android Cluster APK
echo ==========================================================
call flutter pub get
call flutter build apk --release
echo.
echo Build complete! Output APK:
dir build\app\outputs\flutter-apk\app-release.apk
