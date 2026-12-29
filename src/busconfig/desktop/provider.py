"""A single direct, pinned Chat Completions request. No proxies, redirects or retries."""

import http.client
import ipaddress
import os
import re
import socket
import ssl
from contextlib import closing
from urllib.parse import urlsplit

from busconfig.desktop.boundary import Fault
from busconfig.domain.serialization import canonical_hash

LIMIT = 64 * 1024
TIMEOUT = 15
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,127}")
HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,251}[A-Za-z0-9]|[A-Za-z0-9]")
LOCAL = tuple(
    ipaddress.ip_network(v)
    for v in (
        "127.0.0.0/8",
        "::1/128",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "fc00::/7",
    )
)


def looks_secret(value):
    return value.lower().startswith(("sk-", "sk_", "ghp_", "github_pat_", "bearer-", "xoxb-"))


def permitted(address, mode):
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    if mode == "intranet":
        return any(address in n for n in LOCAL)
    return (
        mode == "external"
        and address.is_global
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_loopback
    )


def endpoint(value, mode):
    if not value or not value.isascii() or re.search(r"[\s\\%?#@\x00-\x1f\x7f]", value):
        raise Fault("INVALID_ENDPOINT")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise Fault("INVALID_ENDPOINT") from exc
    if not host or parsed.netloc.endswith(":") or port == 0:
        raise Fault("INVALID_ENDPOINT")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
        if not HOST.fullmatch(host) or ".." in host:
            raise Fault("INVALID_ENDPOINT") from None
    if address and not permitted(address, mode):
        raise Fault("NETWORK_MISMATCH")
    local = mode == "intranet" and (host == "localhost" or address and address.is_loopback)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and local):
        raise Fault("HTTPS_REQUIRED")
    path = parsed.path.rstrip("/")
    if path in ("", "/v1", "/api/v1"):
        path = (path or "/v1") + "/chat/completions"
    if path not in ("/chat/completions", "/v1/chat/completions", "/api/v1/chat/completions"):
        raise Fault("INVALID_ENDPOINT")
    authority = f"[{host}]" if ":" in host else host
    if port:
        authority += f":{port}"
    return f"{parsed.scheme}://{authority}{path}"


def credential_name(settings):
    suffix = canonical_hash([settings["mode"], settings["endpoint"]])[7:31]
    return f"BusConfig/{suffix}/{settings['credential_ref']}"


class WindowsCredentials:
    """Read only a generic credential for this endpoint from Windows Credential Manager."""

    def get(self, reference):
        if os.name != "nt":
            raise Fault("CREDENTIAL_UNAVAILABLE")
        import ctypes
        from ctypes import wintypes as w

        class Credential(ctypes.Structure):
            _fields_ = [
                ("flags", w.DWORD),
                ("type", w.DWORD),
                ("target", w.LPWSTR),
                ("comment", w.LPWSTR),
                ("last", w.FILETIME),
                ("size", w.DWORD),
                ("blob", ctypes.c_void_p),
                ("persist", w.DWORD),
                ("count", w.DWORD),
                ("attributes", ctypes.c_void_p),
                ("alias", w.LPWSTR),
                ("username", w.LPWSTR),
            ]

        pointer = ctypes.POINTER(Credential)
        item = pointer()
        lib = ctypes.WinDLL("advapi32", use_last_error=True)
        read = lib.CredReadW
        read.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, ctypes.POINTER(pointer))
        read.restype = w.BOOL
        free = lib.CredFree
        free.argtypes = (ctypes.c_void_p,)
        free.restype = None
        if not read(reference, 1, 0, ctypes.byref(item)):
            raise Fault("CREDENTIAL_UNAVAILABLE")
        try:
            size = item.contents.size
            if not item.contents.blob or not 0 < size <= 5120 or size % 2:
                raise Fault("CREDENTIAL_UNAVAILABLE")
            return ctypes.string_at(item.contents.blob, size).decode("utf-16-le")
        finally:
            free(item)


def resolve(settings):
    url = urlsplit(endpoint(settings["endpoint"], settings["mode"]))
    port = url.port or (443 if url.scheme == "https" else 80)
    addresses = socket.getaddrinfo(url.hostname, port, type=socket.SOCK_STREAM)
    pins = [ipaddress.ip_address(item[4][0]) for item in addresses]
    if not pins or any(not permitted(p, settings["mode"]) for p in pins):
        raise Fault("NETWORK_MISMATCH")
    if url.scheme == "http" and any(not p.is_loopback for p in pins):
        raise Fault("NETWORK_MISMATCH")
    return url, port, str(pins[0])


class Direct:
    """Resolve once. Keep the original authority for Host and TLS certificate checks."""

    def prepare(self, settings):
        return resolve(settings)

    def send(self, pin, headers, body, *, authorize):
        url, port, address = pin
        # A direct numeric peer prevents a second hostname resolution after validation.
        with closing(http.client.HTTPConnection(url.hostname, port, timeout=TIMEOUT)) as conn:
            conn.auto_open = False
            conn.sock = socket.create_connection((address, port), timeout=TIMEOUT)
            if url.scheme == "https":
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                context.load_default_certs()
                conn.sock = context.wrap_socket(conn.sock, server_hostname=url.hostname)
            authorize()
            conn.request("POST", url.path, body=body, headers={"Host": url.netloc, **headers})
            with conn.getresponse() as response:
                if response.status != 200:
                    return response.status, b""
                if response.getheader("Content-Encoding", "identity").lower() != "identity":
                    raise Fault("INVALID_RESPONSE")
                return response.status, response.read(LIMIT + 1)
