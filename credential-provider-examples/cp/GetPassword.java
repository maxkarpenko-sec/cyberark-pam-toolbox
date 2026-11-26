// Retrieves a secret from the local CyberArk Credential Provider
// (JavaPasswordSDK.jar from the Credential Provider package; javapasswordsdk.jar on Linux).
//
//   javac -cp JavaPasswordSDK.jar GetPassword.java
//   java  -cp .;JavaPasswordSDK.jar GetPassword      (Linux: -cp .:/opt/CARKaim/sdk/javapasswordsdk.jar)
import javapasswordsdk.*;

public class GetPassword {
    public static void main(String[] args) throws Exception {
        PSDKPasswordRequest request = new PSDKPasswordRequest();
        request.setAppID("MyApp");
        request.setQuery("Safe=MySafe;Folder=Root;Object=MyAccount");

        PSDKPassword password = PasswordSDK.getPassword(request);
        System.out.println("User: " + password.getUserName());
        System.out.println("Secret retrieved: " + password.getContent().length() + " characters");
    }
}
