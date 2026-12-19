# PAM toolbox

Small, self-contained scripts and examples from day-to-day CyberArk PAM work.

| Folder | What is inside |
|---|---|
| [`psm-chrome-update`](psm-chrome-update) | Weekly, unattended update of Chrome and chromedriver on PSM servers (scheduled task, PowerShell) |
| [`ccp-test`](ccp-test) | Step-by-step connectivity test for the Central Credential Provider: DNS, TCP, TLS, GetPassword (Python, standard library only) |
| [`ansible-ccp`](ansible-ccp) | Ansible playbook that runs a privileged job with an account taken from the CCP at run time |
| [`credential-provider-examples/cp`](credential-provider-examples/cp) | Retrieving a secret through the local **Credential Provider** (Application Password SDK): batch, PowerShell, bash, Python (pyaim), Java, C# |
| [`credential-provider-examples/ccp`](credential-provider-examples/ccp) | The same through the **Central Credential Provider** REST API: PowerShell, curl + jq, Python, Java, C#, Node.js, Ansible |
| [`identity-connector-log`](identity-connector-log) | Shows a CyberArk Identity Connector log with its UTC timestamps converted to local time |

## PSM Chrome update

Web connectors on a PSM server need Chrome and a chromedriver of the same version. Chrome gets frequent security updates, vulnerability scanners flag the old build, and updating it by hand means a night-time window on every PSM server. These scripts turn that into a scheduled task.

| File | Purpose |
|---|---|
| `Install-Task.ps1` | Run once as Administrator: asks for the worker script, the path of `WebDriverUpdater.exe` and an optional proxy, then registers the task **PSM Chrome Update** (Sunday 03:00, SYSTEM) |
| `PSM-ChromeUpdate-x64.ps1` / `-x86.ps1` | The worker the task runs, for 64-bit or 32-bit Chrome |
| `Net-Test.ps1` | Shows which proxy an account really uses and whether it reaches the download server |

What the worker does, in order:

1. Stops the PSM service (active sessions on this server are closed), waits 90 seconds and ends leftover `chrome` and `chromedriver` processes.
2. Downloads the Chrome enterprise MSI and installs it only if its Authenticode signature is valid.
3. Finishes a pending in-use update (`new_chrome.exe`), then runs CyberArk's `WebDriverUpdater` twice to fetch the matching chromedriver.
4. Stops with an error if the Chrome and chromedriver versions differ.
5. Runs `PSMConfigureAppLocker.ps1`, so the new binaries are allowed by AppLocker.
6. Starts the PSM service in every case, also after a failure, and disables Google's own updater so the versions cannot drift between runs.

The log is written next to the script as `<date>_SUCCESS.txt` or `<date>_FAILED.txt`.

The task runs as SYSTEM, and SYSTEM usually has no proxy even where administrators do. That is why the proxy is written both into the worker and into `WebDriverUpdater.exe.config`. If the download fails, run `Net-Test.ps1` interactively and as SYSTEM and compare the two results.

Requirements: Windows PowerShell 5.1, the PSM in its default folder, CyberArk's `WebDriverUpdater` tool on the server, and internet access for the Chrome MSI (`dl.google.com`) and for `WebDriverUpdater`, directly or through the proxy.

## CCP connectivity test

`ccp_test.py` answers one question from the application server: can this host get a secret from the CCP, and if not, at which step does it stop?

```bash
python3 ccp_test.py --url https://ccp.example.local --appid MyApp --safe MySafe --object MyAccount
```

| Step | What a failure means |
|---|---|
| DNS | The name does not resolve on this host |
| TCP | Firewall, routing or IIS not listening. The source address of this host is printed: that is the value for the Application's Allowed Machines |
| TLS | Untrusted CA, a name that is not in the certificate, an expired certificate, or IIS demanding a client certificate. The certificate the CCP presents is shown |
| GetPassword | The CCP error code with what to check: `APPAP004E` (no such account, or no Safe permissions), `APPAP306E` (the caller failed the Application's authentication), wrong URL path, IIS settings |

- The secret is never printed, only its length; `--show-secret` prints it for a test account.
- `--cafile` takes the CA that signed the CCP certificate, `--cert` and `--key` a client certificate.
- Proxy variables in the environment are ignored on purpose: the CCP has to see the address of this host, otherwise Allowed Machines matches the proxy.
- TLS problems stop the test; `--insecure` continues without verification, for diagnostics only.
- Exit code 0 when the secret was retrieved, 1 when a step failed, 2 for bad arguments, so it fits a cron job or a pipeline check.

Standard library only, Python 3.6+: nothing to install on the server.

## Ansible with the CCP

`ccp_ssh_job.yml` has no credential in the playbook and no inventory file. The first play asks the CCP for the account; the address, user name and secret that come back become the target of the second play, which does the privileged work (here: installs a package).

```bash
ansible-galaxy collection install cyberark.pas
ansible-playbook ccp_ssh_job.yml
```

- Rotate the password in PVWA and run the playbook again without touching it: it keeps working, because nothing is stored on the controller.
- The connection is forced to password authentication, so `/var/log/secure` on the target shows `Accepted password`: proof that the secret from the Vault was used.
- The secret-carrying tasks run with `no_log: true`.
- SSH password authentication needs `sshpass` on the controller. A non-root account also needs `become`.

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
