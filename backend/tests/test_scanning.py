import pytest

from app.knowledge import scanning
from app.knowledge.scanning import MalwareScanError, scan_bytes


def test_scanning_fails_closed_when_required_service_is_missing(monkeypatch):
    monkeypatch.delenv("CLAMAV_HOST", raising=False)
    monkeypatch.setenv("MALWARE_SCAN_REQUIRED", "true")
    with pytest.raises(MalwareScanError, match="not configured"):
        scan_bytes(b"document")


def test_scanning_can_be_explicitly_disabled_for_local_tests(monkeypatch):
    monkeypatch.delenv("CLAMAV_HOST", raising=False)
    monkeypatch.setenv("MALWARE_SCAN_REQUIRED", "false")
    scan_bytes(b"document")


class FakeSocket:
    def __init__(self, response):
        self.response = response
        self.sent = bytearray()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def sendall(self, data):
        self.sent.extend(data)

    def recv(self, size):
        result = self.response[:size]
        self.response = self.response[size:]
        return result


@pytest.mark.parametrize("response", [b"stream: OK\n", b"stream: OK\0"])
def test_clamav_clean_response_accepts_newline_or_nul(monkeypatch, response):
    fake = FakeSocket(response)
    monkeypatch.setenv("CLAMAV_HOST", "clamav")
    monkeypatch.setattr(scanning.socket, "create_connection",
                        lambda *_args, **_kwargs: fake)
    scan_bytes(b"abc")
    assert fake.sent.startswith(b"zINSTREAM\0")
    assert (3).to_bytes(4, "big") + b"abc" in fake.sent
    assert fake.sent.endswith(b"\0\0\0\0")


def test_clamav_infected_response_is_rejected(monkeypatch):
    fake = FakeSocket(b"stream: Eicar-Test-Signature FOUND\n")
    monkeypatch.setenv("CLAMAV_HOST", "clamav")
    monkeypatch.setattr(scanning.socket, "create_connection",
                        lambda *_args, **_kwargs: fake)
    with pytest.raises(MalwareScanError, match="failed malware scanning"):
        scan_bytes(b"infected")


def test_clamav_indeterminate_response_fails_closed(monkeypatch):
    fake = FakeSocket(b"unexpected response\n")
    monkeypatch.setenv("CLAMAV_HOST", "clamav")
    monkeypatch.setattr(scanning.socket, "create_connection",
                        lambda *_args, **_kwargs: fake)
    with pytest.raises(MalwareScanError, match="indeterminate"):
        scan_bytes(b"document")
