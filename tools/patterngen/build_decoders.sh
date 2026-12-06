#!/bin/sh
# Builds the openh264-based second H.264 decoder used by Check 2.
# Requires: a C compiler and libopenh264 headers (Debian/Ubuntu: libopenh264-dev).
set -eu
cd "$(dirname "$0")"
mkdir -p build
cc -O2 -Wall -o build/openh264_dec decoders/openh264_dec.c -lopenh264
echo "built build/openh264_dec"
