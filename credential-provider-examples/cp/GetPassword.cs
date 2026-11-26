// Retrieves a secret from the local CyberArk Credential Provider
// (NetPasswordSDK.dll from the Credential Provider package).
//
//   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /r:NetPasswordSDK.dll GetPassword.cs
//   (warning CS0618 about the obsolete Content property is expected)
using System;
using CyberArk.AIM.NetPasswordSDK;

class GetPassword
{
    static void Main()
    {
        PSDKPasswordRequest request = new PSDKPasswordRequest();
        request.AppID = "MyApp";   // the property name is case-sensitive: AppID
        request.Query = "Safe=MySafe;Folder=Root;Object=MyAccount";

        PSDKPassword password = PasswordSDK.GetPassword(request);
        Console.WriteLine("User: " + password.UserName);
        Console.WriteLine("Secret retrieved: " + password.Content.Length + " characters");
    }
}
