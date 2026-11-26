// Retrieves a secret from the CyberArk Central Credential Provider (Node.js 18+, built-in fetch).
// Node.js has its own CA list: set NODE_EXTRA_CA_CERTS=rootca.pem before running.
//   node ccp.mjs
const ccp = "https://ccp.example.local";
const params = new URLSearchParams({ AppID: "MyApp", Safe: "MySafe", Object: "MyAccount" });

const response = await fetch(`${ccp}/AIMWebService/api/Accounts?${params}`);
if (!response.ok) {
  throw new Error(`CCP returned HTTP ${response.status}: ${await response.text()}`);
}
const account = await response.json();

console.log("User:", account.UserName);
console.log("Secret retrieved:", account.Content.length, "characters");
