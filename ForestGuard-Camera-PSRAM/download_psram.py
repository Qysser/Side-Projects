"""Download the ESP32-CAM's volatile PSRAM JPEGs after it returns to Wi-Fi."""

import argparse
import getpass
import hashlib
import io
import ipaddress
import os
import re
import tempfile
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from PIL import Image


NAME = re.compile(r"FG_[0-9]{4}\.jpg\Z")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect())


def request(base, key, path, *, method="GET", limit=5_000_000):
    req = Request(base + path, method=method, headers={"X-Camera-Key": key})
    with OPENER.open(req, timeout=8) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Camera response exceeds the size limit")
    return data


def save_and_ack(base, key, destination, name):
    data = request(base, key, "/photo?name=" + name)
    if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        raise ValueError("Incomplete JPEG: " + name)
    with Image.open(io.BytesIO(data)) as image:
        image.verify()

    path = destination / name
    if path.exists() and path.read_bytes() != data:
        path = destination / f"{path.stem}_{hashlib.sha256(data).hexdigest()[:16]}.jpg"
    if path.exists() and path.read_bytes() != data:
        raise ValueError("Local filename conflict: " + str(path))
    if not path.exists():
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=destination, suffix=".partial", delete=False) as file:
                temporary = Path(file.name)
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    with Image.open(path) as image:
        image.verify()
    request(base, key, "/ack?name=" + name, method="POST", limit=1024)
    return path


def main():
    parser = argparse.ArgumentParser(description="Transfer and acknowledge ESP32-CAM PSRAM photos after return")
    parser.add_argument("ip", help="IPv4 address printed after Camera Ready!, without http://")
    parser.add_argument("--output", type=Path, default=Path("captures") / "psram")
    args = parser.parse_args()
    ip = ipaddress.ip_address(args.ip)
    if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_link_local:
        parser.error("Enter the camera's private LAN IPv4 address")
    key = getpass.getpass("Camera archive key (hidden): ")
    if not key or key == "CHANGE_THIS_LOCAL_KEY":
        parser.error("Set a private cameraKey in the ESP32 sketch before uploading")
    base = f"http://{ip}:82"
    if request(base, key, "/storage", limit=100).strip() != b"PSRAM_VOLATILE":
        raise RuntimeError("The camera is not running the PSRAM firmware")
    request(base, key, "/stop", method="POST", limit=1024)
    names = request(base, key, "/files", limit=12000).decode("ascii").splitlines()
    if len(names) > 100 or len(names) != len(set(names)) or any(not NAME.fullmatch(name) for name in names):
        raise ValueError("Invalid image list from camera")
    args.output.mkdir(parents=True, exist_ok=True)
    for name in names:
        path = save_and_ack(base, key, args.output, name)
        print("Saved and acknowledged:", path.resolve())
    print(f"Transferred {len(names)} photo(s) to {args.output.resolve()}")


if __name__ == "__main__":
    main()
