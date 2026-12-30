#!/bin/bash
# Prepares the model preview tool on a Linux machine: downloads the 3D engine the app uses,
# compiles the shared materials and builds tools/preview/preview.cpp. Safe to run again.
# Needs clang and libc++ (Ubuntu: apt-get install clang libc++-dev libc++abi-dev) and a Vulkan
# driver. Without a graphics card, a software driver such as Mesa's lavapipe works.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
version=$(sed -n 's/^filament = "\(.*\)"/\1/p' "$repo/gradle/libs.versions.toml")
work=${PREVIEW_HOME:-$HOME/.cache/repairs-preview}/$version
mkdir -p "$work/materials"
if [ ! -d "$work/filament" ]; then
  mkdir -p "$work/download"
  curl -fsSL "https://github.com/google/filament/releases/download/v$version/filament-v$version-linux.tgz" -o "$work/download/filament.tgz"
  # Update this along with the version in gradle/libs.versions.toml.
  echo "3812b82ed832a151c4011e3d18c5368e1572633a745fee1e06caea3ff08e1230  $work/download/filament.tgz" | sha256sum -c --quiet
  tar xzf "$work/download/filament.tgz" -C "$work"
  rm -r "$work/download"
fi

# Google builds its tools for a newer Linux than some machines have. If so, borrow a newer C library
# from Ubuntu, in a private folder that nothing else uses.
run=()
if ! "$work/filament/bin/matc" --version >/dev/null 2>&1; then
  if [ ! -d "$work/glibc/usr" ]; then
    mkdir -p "$work/glibc"
    curl -fsSL http://archive.ubuntu.com/ubuntu/pool/main/g/glibc/libc6_2.43-2ubuntu2_amd64.deb -o "$work/glibc/libc6.deb"
    echo "c13775dc0c984403f3fcad229d14507a9f387763bd07ace1e5f93897ee6b8434  $work/glibc/libc6.deb" | sha256sum -c --quiet
    dpkg-deb -x "$work/glibc/libc6.deb" "$work/glibc"
  fi
  libs=$work/glibc/usr/lib/x86_64-linux-gnu
  run=("$libs/ld-linux-x86-64.so.2" --library-path "$libs:/lib/x86_64-linux-gnu")
fi
for m in coat ghost ground; do
  src=$repo/app/src/main/materials/$m.mat
  "${run[@]}" "$work/filament/bin/matc" -p all -a vulkan -o "$work/materials/$m.filamat" "$src"
  # The phone's own copy, checked in so that building the app doesn't need this tool.
  if [ "${1:-}" = --update-app ]; then
    "${run[@]}" "$work/filament/bin/matc" -O -p mobile -a opengl -o "$repo/app/src/main/assets/viewer/$m.filamat" "$src"
  fi
done

cd "$work/filament"
clang++ -std=c++20 -stdlib=libc++ -O1 -pthread -Iinclude "$here/preview.cpp" -o "$work/preview" -Llib/x86_64 \
  -Wl,--start-group -lgltfio_core -lgltfio -luberarchive -luberzlib -lktxreader -limage -lbasis_transcoder -lstb \
  -ldracodec -lmeshoptimizer -lmikktspace -lgeometry -lfilament -lbackend -lbluegl -lbluevk -lfilabridge -lfilaflat \
  -lutils -lsmol-v -libl -labseil -lzstd -lperfetto -lwebgpu_dawn -Wl,--end-group -lpthread -ldl
echo "$work"
