#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ccp_test.py - step-by-step connectivity test for the CyberArk Central Credential Provider.

Checks, in order:   DNS -> TCP port -> TLS -> GetPassword (REST)
Every step says what was tested and, when it fails, what to check next.
The secret is never printed (only its length) unless --show-secret is given.

Standard library only, Python 3.6+: nothing to install on the application server.

Usage:
  python3 ccp_test.py --url https://ccp.example.local --appid MyApp --safe MySafe --object MyAccount
  python3 ccp_test.py --url https://ccp.example.local --appid MyApp --safe MySafe --object MyAccount \
      --cafile rootca.pem --cert client.pem --key client.key

Exit codes: 0 - the secret was retrieved, 1 - a step failed, 2 - bad arguments.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import os
import socket
import ssl
import sys
import tempfile
import urllib.parse

API_PATH = "/AIMWebService/api/Accounts"
PROXY_VARS = ("https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY")

# What the usual CCP error codes mean for the person running the test.
ERROR_HINTS = {
    "APPAP004E": [
        "No account matches the query, or it is not visible to the application.",
        "Check the Safe and Object names (Object is the account Name in PVWA, not the user name).",
        "Both the Application ID and the provider user (Prov_<CCP host>) must be members of the",
        "Safe with 'Retrieve accounts' and 'List accounts'.",
    ],
    "APPAP306E": [
        "The Application was found, but this caller failed its authentication check.",
        "Check Applications > {appid} > Authentication > Allowed Machines: it must contain the",
        "address the CCP sees for this host ({source}, unless NAT or a proxy is in between).",
        "If the Application also has an OS user, path, hash or certificate restriction, this",
        "request has to satisfy every one of them.",
    ],
}


def ok(msg):
    print("[ OK ] " + msg)


def warn(msg):
    print("[WARN] " + msg)


def fail(msg):
    print("[FAIL] " + msg)


def info(msg):
    print("       " + msg)


def step(number, title):
    print("")
    print("Step %d/4: %s" % (number, title))


def fmt_name(rdns):
    """subject / issuer from getpeercert() -> 'commonName=..., organizationName=...'"""
    if not rdns:
        return "-"
    return ", ".join("%s=%s" % (key, value) for rdn in rdns for key, value in rdn)


def describe_cert(cert):
    info("Subject:     " + fmt_name(cert.get("subject")))
    info("Issuer:      " + fmt_name(cert.get("issuer")))
    san = ", ".join(value for _, value in cert.get("subjectAltName", ()))
    info("SAN:         " + (san or "-"))
    info("Valid until: " + cert.get("notAfter", "-"))


def decode_der(der):
    """Certificate details from DER bytes. Uses a CPython helper; falls back to {}."""
    pem = ssl.DER_cert_to_PEM_cert(der)
    path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as handle:
            handle.write(pem)
            path = handle.name
        return ssl._ssl._test_decode_cert(path)  # pylint: disable=protected-access
    except Exception:  # noqa: BLE001 - diagnostics only
        return {}
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass


def show_unverified_cert(host, port, timeout):
    """Fetch the server certificate WITHOUT verification, only to show what the CCP presents."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=None if is_ip(host) else host) as tls:
                der = tls.getpeercert(binary_form=True)
    except (OSError, ssl.SSLError):
        return
    if not der:
        return
    info("Certificate presented by the CCP:")
    cert = decode_der(der)
    if cert:
        describe_cert(cert)
    info("SHA-256:     " + hashlib.sha256(der).hexdigest())


def is_ip(host):
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def parse_args():
    parser = argparse.ArgumentParser(
        description="Step-by-step test: this host -> CyberArk CCP -> Vault (DNS, TCP, TLS, GetPassword).")
    parser.add_argument("--url", required=True,
                        help="CCP address: https://ccp.example.local or the full .../AIMWebService/api/Accounts URL")
    parser.add_argument("--appid", required=True, help="Application ID defined in PVWA")
    parser.add_argument("--safe", help="Safe name")
    parser.add_argument("--object", help="Account name (the Name field of the account in PVWA)")
    parser.add_argument("--folder", help="Folder (default: Root)")
    parser.add_argument("--username", help="Search by the account's user name instead of Object")
    parser.add_argument("--address", help="Search by the account's address")
    parser.add_argument("--query", help="Free query, e.g. 'Safe=MySafe;UserName=svc_app' (replaces the options above)")
    parser.add_argument("--cafile", help="PEM file with the CA that signed the CCP certificate")
    parser.add_argument("--cert", help="Client certificate (PEM) - when the Application or IIS requires one")
    parser.add_argument("--key", help="Private key of the client certificate (PEM, not encrypted)")
    parser.add_argument("--insecure", action="store_true",
                        help="Continue without verifying the CCP certificate (diagnostics only)")
    parser.add_argument("--timeout", type=float, default=15, help="Seconds per network operation (default 15)")
    parser.add_argument("--show-secret", action="store_true",
                        help="Print the retrieved secret (use only with a test account)")
    args = parser.parse_args()

    if not (args.query or args.safe or args.object or args.username or args.address):
        parser.error("say which account to retrieve: --safe/--object (or --username, --address, --query)")
    if bool(args.cert) != bool(args.key) and not args.cert:
        parser.error("--key needs --cert")
    return args


def build_target(args):
    """-> (host, port, path_with_query)"""
    url = args.url if "://" in args.url else "https://" + args.url
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https":
        print("The CCP web service is published over HTTPS; got scheme '%s'." % parts.scheme)
        sys.exit(2)
    if not parts.hostname:
        print("No host name in --url.")
        sys.exit(2)
    path = parts.path.rstrip("/")
    if not path:
        path = API_PATH
    params = [("AppID", args.appid)]
    if args.query:
        params.append(("Query", args.query))
    else:
        for name, value in (("Safe", args.safe), ("Folder", args.folder), ("Object", args.object),
                            ("UserName", args.username), ("Address", args.address)):
            if value:
                params.append((name, value))
    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return parts.hostname, parts.port or 443, path + "?" + query


def step_dns(host, port):
    step(1, "DNS - resolve %s" % host)
    if is_ip(host):
        warn("The URL uses an IP address, so there is nothing to resolve.")
        info("TLS will fail the name check unless the certificate lists this IP in its SAN.")
        return True
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        fail("%s does not resolve: %s" % (host, exc))
        info("Check /etc/resolv.conf (or the DNS client settings) and the record on the DNS server.")
        info("A line in the hosts file is enough for a test.")
        return False
    addresses = sorted({item[4][0] for item in infos})
    ok("%s -> %s" % (host, ", ".join(addresses)))
    return True


def step_tcp(host, port, timeout):
    step(2, "TCP - connect to %s:%d" % (host, port))
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except socket.timeout:
        fail("No answer within %g s." % timeout)
        info("A firewall is dropping the packets, or the route to the CCP is missing.")
        return None
    except ConnectionRefusedError:
        fail("Connection refused.")
        info("The host answers, but nothing listens on this port: IIS stopped, or the wrong port.")
        return None
    except OSError as exc:
        fail("Connection failed: %s" % exc)
        return None
    source = sock.getsockname()[0]
    sock.close()
    ok("Port %d is open." % port)
    info("Source address of this host: %s" % source)
    info("That is the address for the Application's Allowed Machines (unless NAT is in between).")
    return source


def tls_context(args, verify):
    ctx = ssl.create_default_context(cafile=args.cafile)
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    if args.cert:
        ctx.load_cert_chain(certfile=args.cert, keyfile=args.key)
    return ctx


def explain_tls_error(exc, args):
    text = str(exc)
    code = getattr(exc, "verify_code", None)
    lowered = text.lower()
    if code in (18, 19, 20, 21) or "unable to get local issuer" in lowered or "self-signed" in lowered \
            or "self signed" in lowered:
        info("This host does not trust the CA that signed the CCP certificate.")
        info("Pass it with --cafile <rootca.pem>, or add it to the trust store of this OS.")
    elif code == 62 or "hostname mismatch" in lowered or "doesn't match" in lowered \
            or "ip address mismatch" in lowered:
        info("The name in the URL is not in the certificate (see SAN above).")
        info("Use a name the certificate lists, or reissue the certificate with this name.")
    elif code == 10 or "expired" in lowered:
        info("The CCP certificate has expired: replace it in the IIS binding.")
    elif "key usage" in lowered or "key identifier" in lowered or "basic constraints" in lowered:
        info("The chain is trusted but not RFC 5280 compliant, and Python 3.13+ checks that strictly.")
        info("Reissue the certificate from a CA with proper extensions, or test with --insecure.")
    elif "certificate required" in lowered or "handshake failure" in lowered or "bad certificate" in lowered \
            or "unknown ca" in lowered:
        if args.cert:
            info("IIS rejected the client certificate: its issuing CA must be trusted by the CCP server.")
        else:
            info("IIS asks for a client certificate. Pass one with --cert/--key, or set")
            info("AIMWebService > SSL Settings > Client certificates to Accept (not Require).")
    else:
        info("Unexpected TLS error; compare the protocol versions and ciphers enabled on both sides.")


def step_tls(host, port, args):
    """-> (context for the request, verified?) or (None, False)"""
    step(3, "TLS - handshake with %s:%d" % (host, port))
    if args.cert:
        info("Client certificate: %s" % args.cert)
    try:
        ctx = tls_context(args, verify=True)
    except (OSError, ssl.SSLError) as exc:
        fail("Cannot load the certificate files: %s" % exc)
        info("--cafile, --cert and --key must be PEM files; the key must not be encrypted.")
        return None, False
    try:
        with socket.create_connection((host, port), timeout=args.timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as tls:
                ok("%s, %s" % (tls.version(), tls.cipher()[0]))
                describe_cert(tls.getpeercert())
        return ctx, True
    except (ssl.SSLError, ssl.CertificateError) as exc:
        fail("TLS failed: %s" % exc)
        show_unverified_cert(host, port, args.timeout)
        explain_tls_error(exc, args)
    except OSError as exc:
        fail("Connection lost during the handshake: %s" % exc)
        return None, False

    if not args.insecure:
        info("To test the remaining step anyway, run again with --insecure.")
        return None, False
    warn("--insecure: continuing WITHOUT verifying the CCP certificate.")
    try:
        return tls_context(args, verify=False), False
    except (OSError, ssl.SSLError) as exc:
        fail("Cannot build the TLS context: %s" % exc)
        return None, False


def explain_http(status, body, args, source):
    """Body was not a CCP JSON answer."""
    text = body.decode("utf-8", "replace")
    lowered = text.lower()
    if status == 404:
        info("The path does not exist on this server. The CCP answers on %s" % API_PATH)
        info("and the AIMWebService application must exist under the IIS site.")
    elif status == 403 and ("403.14" in text or "directory" in lowered):
        info("IIS refused to list a directory: the URL points at a folder, not at the service.")
        info("The CCP answers on %s" % API_PATH)
    elif status == 403 and ("403.7" in text or "403.16" in text or "client certificate" in lowered):
        if args.cert:
            info("IIS did not accept the client certificate (its CA must be trusted on the CCP server).")
        else:
            info("IIS requires a client certificate. Pass one with --cert/--key, or set")
            info("AIMWebService > SSL Settings > Client certificates to Accept (not Require).")
    elif status == 403:
        info("IIS refused the request before the CCP saw it (IP restrictions, SSL settings).")
    elif status == 401:
        info("IIS asks for credentials: Anonymous Authentication must be enabled for AIMWebService.")
    elif status >= 500:
        info("The CCP failed while handling the request. On the CCP server look at")
        info("AIMWSTrace.log (AIMWebService\\Logs) and APPConsole.log (ApplicationPasswordProvider\\Logs).")
    else:
        info("Unexpected answer from %s (source address %s)." % (args.url, source))
    first = " ".join(text.split())[:200]
    if first:
        info("Answer starts with: " + first)


def step_request(host, port, target, ctx, args, source):
    step(4, "GetPassword - AppID %s" % args.appid)
    conn = http.client.HTTPSConnection(host, port, context=ctx, timeout=args.timeout)
    try:
        conn.request("GET", target, headers={"Accept": "application/json", "Host": host})
        response = conn.getresponse()
        status = response.status
        body = response.read()
    except (ssl.SSLError, ssl.CertificateError) as exc:
        fail("TLS error while sending the request: %s" % exc)
        explain_tls_error(exc, args)
        return False
    except (OSError, http.client.HTTPException) as exc:
        fail("No HTTP answer: %s" % exc)
        return False
    finally:
        conn.close()

    try:
        data = json.loads(body.decode("utf-8-sig"))
    except ValueError:
        data = None

    if status == 200 and isinstance(data, dict) and "Content" in data:
        ok("HTTP 200 - the CCP returned the account.")
        for key in ("UserName", "Address", "Safe", "Folder", "Name", "PolicyID"):
            if data.get(key):
                info("%-9s %s" % (key + ":", data[key]))
        if str(data.get("PasswordChangeInProcess", "")).lower() == "true":
            warn("PasswordChangeInProcess=True: the CPM is rotating this secret right now.")
        secret = data["Content"]
        if args.show_secret:
            info("Secret:   %s" % secret)
        else:
            info("Secret:   %d characters (not shown; --show-secret prints it)" % len(secret))
        return True

    if isinstance(data, dict) and (data.get("ErrorCode") or data.get("ErrorMsg")):
        code = data.get("ErrorCode", "")
        fail("HTTP %d - %s %s" % (status, code, data.get("ErrorMsg", "")))
        for line in ERROR_HINTS.get(code, ["See APPConsole.log on the CCP server for the full reason."]):
            info(line.format(appid=args.appid, source=source))
        return False

    fail("HTTP %d - not a CCP answer." % status)
    explain_http(status, body, args, source)
    return False


def main():
    args = parse_args()
    host, port, target = build_target(args)

    print("CCP connectivity test: this host -> %s:%d%s" % (host, port, target.split("?")[0]))
    proxies = [name for name in PROXY_VARS if os.environ.get(name)]
    if proxies:
        info("Proxy variables are set (%s) and ignored: the CCP has to see this host's own" % ", ".join(proxies))
        info("address, otherwise Allowed Machines matches the proxy instead.")

    failed = None
    source = None
    ctx = None
    verified = False
    if not step_dns(host, port):
        failed = "DNS"
    if failed is None:
        source = step_tcp(host, port, args.timeout)
        if source is None:
            failed = "TCP"
    if failed is None:
        ctx, verified = step_tls(host, port, args)
        if ctx is None:
            failed = "TLS"
    if failed is None and not step_request(host, port, target, ctx, args, source):
        failed = "GetPassword"

    print("")
    if failed:
        print("RESULT: failed at %s. Fix that step and run the test again." % failed)
        return 1
    if verified:
        print("RESULT: this host -> CCP -> Vault works.")
    else:
        print("RESULT: the secret was retrieved, but the CCP certificate was NOT verified (--insecure).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("")
        sys.exit(1)
