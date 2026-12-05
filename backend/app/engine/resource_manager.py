import ipaddress
from urllib.parse import urlsplit, urlunsplit


def normalize_resource(resource_type: str, value: str) -> str:
    """Normalize a resource identifier.

    Inputs:
        resource_type: Resource type (ip, hostname, domain, url).
        value: Resource identifier.

    Outputs:
        Normalized resource identifier.
    """
    value = value.strip()

    if not value:
        raise ValueError("Resource identifier cannot be empty")

    if resource_type == "ip":
        return str(ipaddress.ip_address(value))

    if resource_type in {"hostname", "domain"}:
        return value.rstrip(".").encode("idna").decode("ascii").lower()

    if resource_type == "url":
        parsed = urlsplit(value)

        scheme = parsed.scheme.lower()
        hostname = parsed.hostname

        if scheme not in {"http", "https"} or not hostname:
            raise ValueError(f"Invalid URL: {value}")

        hostname = hostname.rstrip(".").encode("idna").decode("ascii").lower()

        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError(f"Invalid URL port: {value}") from exc

        if port == 80 and scheme == "http":
            port = None
        elif port == 443 and scheme == "https":
            port = None

        if ":" in hostname:
            hostname = f"[{hostname}]"

        netloc = hostname if port is None else f"{hostname}:{port}"

        return urlunsplit((
            scheme,
            netloc,
            parsed.path or "/",
            parsed.query,
            ""
        ))

    raise ValueError(f"Unsupported resource type: {resource_type}")