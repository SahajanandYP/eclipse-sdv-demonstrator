#!/usr/bin/env bash
# Builds sdv-sovd (OpenSOVD with the vehicle's real data) for the x86-64 vehicle on this arm64 machine.
# Needs ./install-toolchain.sh run once and the OpenSOVD source in ~/.local/sovd-build/opensovd-core.
# Zig is the cross C compiler/linker. Result: dist/sdv-sovd (a Linux x86-64 program, glibc 2.31 or newer).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${SOVD_SRC:-$HOME/.local/sovd-build/opensovd-core}
export RUSTUP_HOME=$HOME/.local/rustup CARGO_HOME=$HOME/.local/cargo
export PATH=$CARGO_HOME/bin:$HOME/.local/zig:$PATH
TARGET=x86_64-unknown-linux-gnu
WRAP=$HERE/.zigcc; mkdir -p "$WRAP" "$HERE/dist"
for tool in cc c++; do
  cat > "$WRAP/zig-$tool" <<EOF
#!/bin/sh
# zig as a C/C++ compiler and linker for x86-64 glibc; drops the --target flag rustc and cc add
args=""
for a in "\$@"; do case "\$a" in --target=*) ;; *) args="\$args '\$a'" ;; esac; done
eval exec zig $tool -target x86_64-linux-gnu.2.31 \$args
EOF
  chmod +x "$WRAP/zig-$tool"
done
export CC_x86_64_unknown_linux_gnu=$WRAP/zig-cc CXX_x86_64_unknown_linux_gnu=$WRAP/zig-c++
export AR_x86_64_unknown_linux_gnu=ar
export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=$WRAP/zig-cc
[ -d "$SRC" ] || { echo "OpenSOVD source not found in $SRC"; exit 1; }
rm -rf "$SRC/opensovd-cli/sdv-sovd"; cp -r "$HERE/sdv-sovd" "$SRC/opensovd-cli/sdv-sovd"
grep -q '"opensovd-cli/sdv-sovd"' "$SRC/Cargo.toml" || sed -i 's|"opensovd-cli/gateway",|"opensovd-cli/gateway", "opensovd-cli/sdv-sovd",|' "$SRC/Cargo.toml"
cd "$SRC"
cargo build --release -p sdv-sovd --target "$TARGET" "$@"
cp "target/$TARGET/release/sdv-sovd" "$HERE/dist/sdv-sovd"
file "$HERE/dist/sdv-sovd" 2>/dev/null | cut -c1-160; ls -la "$HERE/dist/sdv-sovd"
