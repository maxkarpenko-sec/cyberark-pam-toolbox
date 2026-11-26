// Retrieves a secret from the CyberArk Central Credential Provider (.NET 6 or later).
//   dotnet new console -n CcpDemo
//   replace CcpDemo\Program.cs with this file, then: dotnet run
// .NET uses the Windows certificate store, so a CA trusted by the server works as is.
using System.Text.Json;

var ccp = "https://ccp.example.local";
var query = $"AppID={Uri.EscapeDataString("MyApp")}" +
            $"&Safe={Uri.EscapeDataString("MySafe")}" +
            $"&Object={Uri.EscapeDataString("MyAccount")}";

using var http = new HttpClient();
var json = await http.GetStringAsync($"{ccp}/AIMWebService/api/Accounts?{query}");
using var account = JsonDocument.Parse(json);

Console.WriteLine("User: " + account.RootElement.GetProperty("UserName").GetString());
Console.WriteLine("Secret retrieved: " + account.RootElement.GetProperty("Content").GetString()!.Length + " characters");
