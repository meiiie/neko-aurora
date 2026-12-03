#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:-$PWD/dist/iphone}"
mkdir -p "$out"
out="$(cd "$out" && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
npm ci --no-fund --no-audit
npm run sync
xcodebuild -project ios/App/App.xcodeproj -scheme App -configuration Release \
    -destination 'generic/platform=iOS' -sdk iphoneos -arch arm64 \
    -derivedDataPath "$scratch/xcode" CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO \
    CODE_SIGN_ENTITLEMENTS= build
mkdir "$scratch/Payload"
ditto "$scratch/xcode/Build/Products/Release-iphoneos/App.app" "$scratch/Payload/App.app"
(cd "$scratch" && /usr/bin/zip -qry NekoAurora.ipa Payload)
cp "$scratch/NekoAurora.ipa" "$out/NekoAurora.ipa"
(cd "$out" && shasum -a 256 NekoAurora.ipa > NekoAurora.ipa.sha256)
python3 scripts/iphone.py verify "$out/NekoAurora.ipa"
cp scripts/Cai-Aurora.cmd scripts/iphone.py "$out/"
