import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    pass


_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal")


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped  # ::ffff:127.0.0.1 -> 127.0.0.1
    return ip.is_global and not ip.is_multicast


def check_url_syntax(url: str, allow_private: bool) -> None:
    """Проверка без сети: схема, userinfo, localhost, IP-литералы."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise UnsafeURLError("Only http/https URLs are allowed")
    host = parts.hostname
    if not host:
        raise UnsafeURLError("URL has no host")
    if parts.username or parts.password:
        raise UnsafeURLError("Credentials in URL are not allowed")
    if allow_private:
        return
    lowered = host.lower()
    if lowered == "localhost" or lowered.endswith(_BLOCKED_SUFFIXES):
        raise UnsafeURLError("Internal hostnames are not allowed")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return  # обычное имя: IP проверим в момент отправки
    if not _is_public(ip):
        raise UnsafeURLError("Private or reserved IP addresses are not allowed")


async def assert_public_host(url: str) -> None:
    """Резолвит хост и проверяет ВСЕ полученные IP."""
    parts = urlsplit(url)
    host = parts.hostname
    if not host:
        raise UnsafeURLError("URL has no host")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(
            host, port, type=socket.SOCK_STREAM
        )
    except socket.gaierror as exc:
        raise UnsafeURLError(f"DNS resolution failed for {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not _is_public(ip):
            raise UnsafeURLError("Host resolves to a private or reserved address")