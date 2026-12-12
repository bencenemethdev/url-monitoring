import pytest

from app.checker import validate_monitor_url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "http://localhost",
        "http://printer.local",
        "http://10.0.0.1",
        "https://user:password@example.com",
    ],
)
def test_unsafe_monitor_urls_are_rejected(url):
    with pytest.raises(ValueError):
        validate_monitor_url(url)


def test_public_https_url_is_accepted():
    assert validate_monitor_url("https://status.example.com/health") == (
        "https://status.example.com/health"
    )
