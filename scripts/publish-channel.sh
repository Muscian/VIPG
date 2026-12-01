#!/usr/bin/env bash
set -euo pipefail

channel=$1
packages=$2
repo=${GITHUB_REPOSITORY:-Muscian/VIPG}
commit=$(git rev-parse HEAD)
build=${commit:0:12}
if [[ $channel == snapshot ]]; then
    title="VisionDeck — Latest Snapshot"
    release_flags=(--prerelease --latest=false)
    description="This snapshot follows the main branch so you can try recent changes on Steam Deck."
elif [[ $channel == stable ]]; then
    title="VisionDeck — Latest Stable"
    release_flags=(--prerelease=false --latest)
    description="This is the current stable build of VisionDeck."
else
    echo "Expected the stable or snapshot release channel." >&2
    exit 1
fi

tar -xOzf "$packages/VisionDeck-SteamOS.tar.gz" visiondeck-build.json |
    jq -e --arg channel "$channel" --arg commit "$commit" '
        .channel == $channel and .commit == $commit
    ' >/dev/null

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p "$scratch"/{staged,downloads}
launcher="Install-VisionDeck-$build.desktop"
runtime="VisionDeck-SteamOS-$build.tar.gz"
plugin="VisionDeck-Decky-$build.zip"
assets=("$launcher" "$runtime" "$plugin")

cat >"$scratch/notes.md" <<NOTES
$description

Build: \`$build\`

In Desktop Mode, download **$launcher** and open it from Dolphin. It installs the VisionDeck panel and runtime and offers **Update** when VisionDeck is already installed. In Gaming Mode, start a game and hold **L4 + L5 + R4 + R5** to open the panel. For optional Decky integration, add **$plugin** from Decky's developer settings.

[Installation guide](https://github.com/$repo/blob/main/docs/INSTALLATION_STEAM_DECK.md) · [Source for this build](https://github.com/$repo/commit/$commit)
NOTES

if ! release=$(gh release view "$channel" -R "$repo" --json body,isDraft); then
    gh release create "$channel" -R "$repo" --draft --target "$commit" --title "$title" \
        --notes-file "$scratch/notes.md" "${release_flags[@]}"
    release='{"isDraft":true}'
fi

active=$(jq -r 'select(.isDraft == false) | .body // ""' <<< "$release")
if [[ $channel == snapshot ]]; then
    published=$(sed -nE 's/^Build: `([0-9a-f]{12})`$/\1/p' <<< "$active")
    if [[ -n $published && $published != "$build" ]]; then
        relation=$(gh api "repos/$repo/compare/$commit...$published" --jq .status)
        if [[ $relation == ahead ]]; then
            echo "Snapshot is already on newer build $published."
            exit 0
        fi
    fi
fi
if ! grep -Fxq "Build: \`$build\`" <<< "$active"; then
    cp -- "$packages/Install-VisionDeck.desktop" "$scratch/staged/$launcher"
    cp -- "$packages/VisionDeck-SteamOS.tar.gz" "$scratch/staged/$runtime"
    cp -- "$packages/VisionDeck-Decky.zip" "$scratch/staged/$plugin"
    (cd "$scratch/staged" && sha256sum "${assets[@]}") > "$scratch/checksums"

    # Keep the active build available while uploading and checking its replacement.
    (cd "$scratch/staged" && gh release upload "$channel" -R "$repo" --clobber "${assets[@]}")
    for asset in "${assets[@]}"; do
        gh release download "$channel" -R "$repo" --pattern "$asset" --dir "$scratch/downloads"
    done
    (cd "$scratch/downloads" && sha256sum --check "$scratch/checksums")

    gh release edit "$channel" -R "$repo" --title "$title" --notes-file "$scratch/notes.md" \
        --target "$commit" --draft=false "${release_flags[@]}"
else
    # Re-running a published build verifies the bytes GitHub already has.
    metadata=$(gh api "repos/$repo/releases/tags/$channel")
    for asset in "${assets[@]}"; do
        digest=$(jq -er --arg name "$asset" '.assets[] | select(.name == $name) | .digest | select(startswith("sha256:"))' <<< "$metadata")
        printf '%s  %s\n' "${digest#sha256:}" "$asset"
    done > "$scratch/checksums"
fi

for asset in "${assets[@]}"; do
    curl --fail --silent --show-error --location --retry 4 --retry-all-errors \
        "https://github.com/$repo/releases/download/$channel/$asset" --output "$scratch/downloads/$asset"
done
(cd "$scratch/downloads" && sha256sum --check "$scratch/checksums")

# Editing a release does not move its existing Git tag.
ref="repos/$repo/git/refs/tags/$channel"
current=$(gh api "$ref" --jq .object.sha)
if [[ $current != "$commit" ]]; then
    gh api --method PATCH "$ref" -f sha="$commit" -F force=true --jq .object.sha
fi

# Remove earlier managed builds after the replacement is fully downloadable.
names=$(gh release view "$channel" -R "$repo" --json assets --jq '.assets[].name')
while IFS= read -r name; do
    if [[ $name =~ ^(Install-VisionDeck|VisionDeck-SteamOS|VisionDeck-Decky)-([0-9a-f]{12})\.(desktop|tar\.gz|zip)$ &&
          ${BASH_REMATCH[2]} != "$build" ]]; then
        gh release delete-asset "$channel" "$name" -R "$repo" --yes
    fi
done <<< "$names"
