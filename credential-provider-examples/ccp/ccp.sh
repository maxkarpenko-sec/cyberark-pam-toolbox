#!/usr/bin/env bash
# Retrieves a secret from the CyberArk Central Credential Provider with curl and jq.
# The CCP certificate must be trusted: put the issuing CA into
# /etc/pki/ca-trust/source/anchors/ and run update-ca-trust.
set -euo pipefail

CCP="https://ccp.example.local"

json="$(curl -sS --fail -G "${CCP}/AIMWebService/api/Accounts" \
        --data-urlencode "AppID=MyApp" \
        --data-urlencode "Safe=MySafe" \
        --data-urlencode "Object=MyAccount")"

echo "User: $(jq -r '.UserName' <<<"$json")"
secret="$(jq -r '.Content' <<<"$json")"
echo "Secret retrieved (${#secret} characters)."
