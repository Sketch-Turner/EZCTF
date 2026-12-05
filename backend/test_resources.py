from app.engine.resource_manager import normalize_resource


def test_ip():
    assert normalize_resource("ip", "192.168.1.10") == "192.168.1.10"
    assert normalize_resource("ip", "2001:0db8::1") == "2001:db8::1"


def test_hostname():
    assert normalize_resource("hostname", "Example.COM.") == "example.com"


def test_domain():
    assert normalize_resource("domain", "Example.COM") == "example.com"


def test_url():
    assert normalize_resource("url", "HTTPS://Example.COM:443") == "https://example.com/"
    assert normalize_resource("url", "http://Example.com:80/path#fragment") == "http://example.com/path"


def test_invalid_resources():
    for resource_type, value in [
        ("ip", "not-an-ip"),
        ("url", "not-a-url"),
        ("unknown", "example.com"),
    ]:
        try:
            normalize_resource(resource_type, value)
        except ValueError:
            continue

        raise AssertionError(f"Expected ValueError for {resource_type}: {value}")


if __name__ == "__main__":
    test_ip()
    test_hostname()
    test_domain()
    test_url()
    test_invalid_resources()
    print("Resource normalization tests passed")