#!/bin/sh
# Build dist/copart-lot-video.zip (the folder at the zip root, as skill uploads expect).
set -e
cd "$(dirname "$0")"
rm -rf dist && mkdir dist
zip -qr dist/copart-lot-video.zip copart-lot-video -x '*/__pycache__/*' '*.DS_Store'
ls -l dist/copart-lot-video.zip
