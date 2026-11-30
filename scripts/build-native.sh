#!/usr/bin/env bash
# Developer build, in a GNU/Linux x86_64 multilib SDK. No system installation.
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
dest=${1:?Uso: build-native.sh directorio-de-salida}
mkdir -p "$dest"
dest=$(cd "$dest" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
upstream=4f97f09ffe91900e6ca136cc26cf7966f8f6970d
git init -q "$tmp/vkBasalt"
git -C "$tmp/vkBasalt" fetch -q --depth=1 https://github.com/DadSchoorse/vkBasalt.git "$upstream"
git -C "$tmp/vkBasalt" checkout -q --detach FETCH_HEAD
git -C "$tmp/vkBasalt" apply "$repo/adapters/visual-vkbasalt/live.patch"
cp "$repo/adapters/visual-vkbasalt/live_uniform.hpp" "$tmp/vkBasalt/src/"
for arch in x86_64 i686; do
    extra=()
    if [[ $arch == i686 ]]; then
        export PKG_CONFIG_LIBDIR=${PKG_CONFIG_LIBDIR_I686:-/usr/lib/i386-linux-gnu/pkgconfig:/usr/share/pkgconfig}
        extra+=(--cross-file "$repo/adapters/visual-vkbasalt/i686.ini")
    fi
    meson setup "$tmp/$arch" "$tmp/vkBasalt" --buildtype=release -Dcpp_link_args=-static-libstdc++ "${extra[@]}"
    ninja -C "$tmp/$arch" -j"${JOBS:-3}"
    mkdir -p "$dest/$arch"
    strip -o "$dest/$arch/libvisiondeck_vkbasalt.so" "$tmp/$arch/src/libvkbasalt.so"
done
unset PKG_CONFIG_LIBDIR
# shellcheck disable=SC2046
cc -std=c11 -Wall -Werror -O2 -shared -fPIC "$repo/adapters/capture-pipewire/roi_capture.c" -o "$dest/libvisiondeck_capture.so" $(pkg-config --cflags --libs gstreamer-app-1.0 gstreamer-video-1.0) -lm
