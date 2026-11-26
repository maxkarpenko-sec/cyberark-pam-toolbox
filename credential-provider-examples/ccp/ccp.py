"""Retrieves a secret from the CyberArk Central Credential Provider (pip install requests)."""
import requests

CCP = "https://ccp.example.local"
CA_BUNDLE = "rootca.pem"  # requests does not use the Windows certificate store

response = requests.get(
    f"{CCP}/AIMWebService/api/Accounts",
    params={"AppID": "MyApp", "Safe": "MySafe", "Object": "MyAccount"},
    verify=CA_BUNDLE,
    timeout=30,
)
response.raise_for_status()
account = response.json()

print("User:", account["UserName"])
print("Secret retrieved:", len(account["Content"]), "characters")
