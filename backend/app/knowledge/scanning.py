from __future__ import annotations

import os
import socket


class MalwareScanError(RuntimeError):
    pass


def scan_bytes(content: bytes) -> None:
    """ClamAV INSTREAM scan. Fail closed when scanning is required but unavailable."""
    host = os.getenv("CLAMAV_HOST")
    if not host:
        if os.getenv("MALWARE_SCAN_REQUIRED", "true").lower() == "true":
            raise MalwareScanError("Malware scanner is required but CLAMAV_HOST is not configured")
        return
    port = int(os.getenv("CLAMAV_PORT", "3310"))
    try:
        with socket.create_connection((host, port), timeout=10) as sock:
            sock.sendall(b"zINSTREAM\\0")
            view = memoryview(content)
            while view:
                block = view[: min(len(view), 64 * 1024)]
                sock.sendall(len(block).to_bytes(4, "big") + block)
                view = view[len(block):]
            sock.sendall((0).to_bytes(4, "big"))
            response = sock.recv(4096).decode("utf-8", "replace")
    except OSError as exc:
        raise MalwareScanError("Malware scanning service is unavailable") from exc
    if "FOUND" in response:
        raise MalwareScanError("Uploaded file failed malware scanning")
    if "OK" not in response:
        raise MalwareScanError("Malware scanner returned an indeterminate result")
