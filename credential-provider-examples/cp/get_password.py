"""Retrieves a secret from the local CyberArk Credential Provider with pyaim (pip install pyaim)."""
from pyaim import CLIPasswordSDK

# Linux: /opt/CARKaim/sdk/clipasswordsdk
SDK = r"C:\Program Files (x86)\CyberArk\ApplicationPasswordProvider\Utils\CLIPasswordSDK.exe"

aim = CLIPasswordSDK(SDK)
response = aim.GetPassword(appid="MyApp", safe="MySafe", object="MyAccount",
                           output="PassProps.UserName,Password")

# The keys follow the requested output fields; print(response) shows them for your SDK version.
print("User:", response["PassProps.UserName"])
print("Secret retrieved:", len(response["Password"]), "characters")
