# PAM toolbox

Small, self-contained scripts and examples from day-to-day CyberArk PAM work.

| Folder | What is inside |
|---|---|
| [`credential-provider-examples/cp`](credential-provider-examples/cp) | Retrieving a secret through the local **Credential Provider** (Application Password SDK): batch, PowerShell, bash, Python (pyaim), Java, C# |
| [`credential-provider-examples/ccp`](credential-provider-examples/ccp) | The same through the **Central Credential Provider** REST API: PowerShell, curl + jq, Python, Java, C#, Node.js, Ansible |
| [`identity-connector-log`](identity-connector-log) | Shows a CyberArk Identity Connector log with its UTC timestamps converted to local time |

## Credential Provider examples

Every example retrieves the same account: replace `MyApp`, `MySafe`, `MyAccount` and, for the CCP, `https://ccp.example.local` with your values. The examples print the user name and the length of the secret, never the secret itself: in a real script the secret goes straight to the connection that used to hold a hard-coded password.

**CP (local agent).** The script calls the SDK on the same machine; the provider service checks who is asking (OS user, path, hash) and answers from its local cache, so the secret never crosses the network and retrieval keeps working when the Vault is unreachable.

- Prerequisites: the Credential Provider service is running; the Application (AppID) has an authentication method; the AppID and the provider user (`Prov_<hostname>`) are Safe members with Retrieve and List accounts.
- Windows CLI: `CLIPasswordSDK.exe` in `...\CyberArk\ApplicationPasswordProvider\Utils\`. Linux CLI: `/opt/CARKaim/sdk/clipasswordsdk`, with `-p`/`-o` instead of `/p`/`/o`.
- Java and .NET use `JavaPasswordSDK.jar` and `NetPasswordSDK.dll` from the Credential Provider package.

**CCP (REST, no agent on the client).** One HTTPS call: `GET /AIMWebService/api/Accounts?AppID=...&Safe=...&Object=...`. The answer is JSON and the secret is in `Content`.

- The client must be allowed by the Application: its address in Allowed Machines, or a client certificate.
- Runtimes that do not use the Windows certificate store need the issuing CA explicitly: `verify=` in Python, `NODE_EXTRA_CA_CERTS` in Node.js, the Java trust store, `update-ca-trust` on Linux.

## Identity Connector log

The connector writes `log.txt` in UTC, while Windows event logs and the component logs use local time. `Show-ConnectorLog.ps1` prints or follows the log with each timestamp converted to the server time zone (daylight saving time included) and never changes the file.

```powershell
.\Show-ConnectorLog.ps1 -Tail 200 -Wait
```

## License

MIT, see [LICENSE](LICENSE). Not affiliated with or endorsed by CyberArk.
