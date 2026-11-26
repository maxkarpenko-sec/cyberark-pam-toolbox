// Retrieves a secret from the CyberArk Central Credential Provider with the JDK HttpClient (Java 11+).
// The issuing CA must be in the Java trust store, for example:
//   keytool -importcert -cacerts -storepass changeit -noprompt -alias ccp-root -file rootca.cer
// Run without compiling:  java CcpGet.java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class CcpGet {
    public static void main(String[] args) throws Exception {
        String ccp = "https://ccp.example.local";
        String query = "AppID=" + enc("MyApp") + "&Safe=" + enc("MySafe") + "&Object=" + enc("MyAccount");

        HttpRequest request = HttpRequest.newBuilder(URI.create(ccp + "/AIMWebService/api/Accounts?" + query)).GET().build();
        HttpResponse<String> response = HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException("CCP returned HTTP " + response.statusCode() + ": " + response.body());
        }

        // The JDK has no JSON parser; a real application would use one (Jackson, Gson, ...).
        System.out.println("User: " + field(response.body(), "UserName"));
        System.out.println("Secret retrieved: " + field(response.body(), "Content").length() + " characters");
    }

    private static String enc(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static String field(String json, String name) {
        Matcher m = Pattern.compile("\"" + name + "\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"").matcher(json);
        return m.find() ? m.group(1) : "";
    }
}
