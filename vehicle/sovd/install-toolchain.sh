#!/usr/bin/env bash
# Installs the Rust toolchain (version from OpenSOVD's rust-toolchain.toml) and Zig (as the cross C compiler/linker for
# x86-64) under ~/.local, without sudo. Sources: static.rust-lang.org (rustup, checksum checked), ziglang.org (checksum checked).
set -euo pipefail
ROOT=$HOME/.local
export RUSTUP_HOME=$ROOT/rustup CARGO_HOME=$ROOT/cargo
TOOLCHAIN=${1:-1.100.0}
mkdir -p "$ROOT/sovd-dl" && cd "$ROOT/sovd-dl"
if [ ! -x "$CARGO_HOME/bin/rustup" ]; then
  T=aarch64-unknown-linux-gnu
  curl -fsSL --retry 5 -o rustup-init "https://static.rust-lang.org/rustup/dist/$T/rustup-init"
  curl -fsSL --retry 5 -o rustup-init.sha256 "https://static.rust-lang.org/rustup/dist/$T/rustup-init.sha256"
  echo "$(cut -d' ' -f1 rustup-init.sha256)  rustup-init" | sha256sum -c -
  chmod +x rustup-init
  ./rustup-init -y --no-modify-path --profile minimal --default-toolchain "$TOOLCHAIN" -t x86_64-unknown-linux-gnu
fi
if [ ! -x "$ROOT/zig/zig" ]; then
  python3 - <<'PY'
import json, urllib.request
idx = json.load(urllib.request.urlopen("https://ziglang.org/download/index.json", timeout=60))
rel = max((k for k in idx if k[0].isdigit()), key=lambda v: [int(x) for x in v.split(".")[:3]])
a = idx[rel]["aarch64-linux"]
open("zig.url", "w").write(a["tarball"]); open("zig.sha", "w").write(a["shasum"]); print("zig", rel, round(int(a["size"]) / 1e6), "MB")
PY
  curl -fsSL --retry 5 -o zig.tar.xz "$(cat zig.url)"
  echo "$(cat zig.sha)  zig.tar.xz" | sha256sum -c -
  mkdir -p "$ROOT/zig" && tar -xJf zig.tar.xz -C "$ROOT/zig" --strip-components=1
fi
rm -f rustup-init zig.tar.xz
"$CARGO_HOME/bin/rustc" --version; "$ROOT/zig/zig" version; "$CARGO_HOME/bin/rustup" target list --installed
du -sh "$RUSTUP_HOME" "$CARGO_HOME" "$ROOT/zig"; df -h / | tail -1
