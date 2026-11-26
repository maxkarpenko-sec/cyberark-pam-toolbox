#!/usr/bin/env bash
# Retrieves a secret from the local CyberArk Credential Provider on Linux.
set -euo pipefail

SDK=/opt/CARKaim/sdk/clipasswordsdk
APP_ID="MyApp"
SAFE="MySafe"
OBJECT="MyAccount"

secret="$("$SDK" GetPassword -p "AppDescs.AppID=${APP_ID}" \
          -p "Query=Safe=${SAFE};Folder=Root;Object=${OBJECT}" -o Password)"

echo "Secret retrieved (${#secret} characters)."
# Use "$secret" where the script used a hard-coded password.
