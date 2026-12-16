#!/usr/bin/env bash
# Installs JBang, OpenJDK 21 and the Eclipse LMOS ARC runner under ~/.local/lmos (no sudo). Safe to run again.
# Sources: github.com/jbangdev/jbang (checksum checked), api.adoptium.net (checksum checked), github.com/eclipse-lmos/arc.
set -euo pipefail
ROOT=$HOME/.local/lmos; DL=$ROOT/download; JB_VER=0.144.0
mkdir -p "$DL" "$ROOT/home"; cd "$DL"
if [ ! -x "$ROOT/jbang/bin/jbang" ]; then
  curl -fsSL --retry 5 --http1.1 --connect-timeout 20 --speed-limit 5000 --speed-time 40 -C - -o jbang.zip "https://github.com/jbangdev/jbang/releases/download/v$JB_VER/jbang-$JB_VER.zip"
  curl -fsSL --retry 5 --http1.1 --connect-timeout 20 --speed-limit 5000 --speed-time 40 -C - -o jbang.sha256 "https://github.com/jbangdev/jbang/releases/download/v$JB_VER/jbang-$JB_VER.zip.sha256" || true
  if [ -s jbang.sha256 ]; then echo "$(cut -d' ' -f1 jbang.sha256)  jbang.zip" | sha256sum -c -; else echo "WARNING: no published checksum for jbang"; fi
  unzip -q -o jbang.zip -d "$ROOT"; rm -rf "$ROOT/jbang"; mv "$ROOT/jbang-$JB_VER" "$ROOT/jbang"
fi
if [ ! -x "$ROOT/jdk/bin/javac" ]; then
  META=$(curl -fsSL "https://api.adoptium.net/v3/assets/latest/21/hotspot?architecture=aarch64&image_type=jdk&os=linux&vendor=eclipse")
  URL=$(echo "$META" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['binary']['package']['link'])")
  SUM=$(echo "$META" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['binary']['package']['checksum'])")
  curl -fsSL --retry 5 --http1.1 --connect-timeout 20 --speed-limit 5000 --speed-time 40 -C - -o jdk.tar.gz "$URL"; echo "$SUM  jdk.tar.gz" | sha256sum -c -
  mkdir -p "$ROOT/jdk" && tar -xzf jdk.tar.gz -C "$ROOT/jdk" --strip-components=1
fi
rm -f jbang.zip jdk.tar.gz
export JAVA_HOME=$ROOT/jdk JBANG_DIR=$ROOT/home PATH=$ROOT/jdk/bin:$ROOT/jbang/bin:$PATH
java -version 2>&1 | head -1; jbang version
jbang trust add https://github.com/eclipse-lmos/arc/
jbang app install --fresh --force https://github.com/eclipse-lmos/arc/blob/main/arc-runner/arc.java
ls "$JBANG_DIR/bin"; du -sh "$ROOT" "$JBANG_DIR" ~/.m2 2>/dev/null; df -h / | tail -1
