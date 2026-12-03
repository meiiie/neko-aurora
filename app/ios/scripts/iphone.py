"""Check Aurora's iPhone archive and hand USB installation to a local signer."""
import argparse
import hashlib
import json
import os
import plistlib
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

BUNDLE = "online.holilihu.nekoaurora"
APP = "Payload/App.app/"
OFFICIAL_INSTALLER = "https://github.com/pwnapplehat/iPASide/releases/latest"


def check_device_executable(stream):
    header = stream.read(32)
    if len(header) != 32:
        raise ValueError("Executable header is missing")
    magic, cpu, _, kind, count, size, _, _ = struct.unpack("<8I", header)
    if (magic, cpu, kind) != (0xfeedfacf, 0x100000c, 2) or size > 1024 * 1024:
        raise ValueError("Expected an arm64 Mach-O executable")
    commands = stream.read(size)
    offset = 0
    platforms = []
    for _ in range(count):
        if offset + 8 > len(commands):
            raise ValueError("Incomplete Mach-O load commands")
        cmd, length = struct.unpack_from("<II", commands, offset)
        if length < 8 or offset + length > len(commands):
            raise ValueError("Invalid Mach-O command size")
        if cmd == 0x32 and length >= 24:
            platforms.append(struct.unpack_from("<I", commands, offset + 8)[0])
        offset += length
    if offset != size or platforms != [2]:
        raise ValueError("Expected an iPhoneOS device build")


def check_ipa(path):
    with zipfile.ZipFile(path) as ipa:
        names = ipa.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate entries in IPA")
        info = plistlib.loads(ipa.read(APP + "Info.plist"))
        if (info.get("CFBundleIdentifier") != BUNDLE or info.get("CFBundlePackageType") != "APPL"
                or info.get("CFBundleSupportedPlatforms") != ["iPhoneOS"]):
            raise ValueError("Expected the Neko Aurora iPhone application")
        with ipa.open(APP + info["CFBundleExecutable"]) as stream:
            check_device_executable(stream)
        if APP + "embedded.mobileprovision" in names or APP + "_CodeSignature/CodeResources" in names:
            raise ValueError("Expected the unsigned personal-install archive")
        config = json.loads(ipa.read(APP + "capacitor.config.json"))
        url = config.get("server", {}).get("url")
        domains = info.get("WKAppBoundDomains", [])
        expected_domains = [config.get("server", {}).get("hostname", "localhost")]
        if url and urlsplit(url).hostname not in expected_domains:
            expected_domains.append(urlsplit(url).hostname)
        if (not config.get("ios", {}).get("limitsNavigationsToAppBoundDomains") or
                config.get("appId") != BUNDLE or "CAPBrowserPlugin" not in config.get("packageClassList", []) or
                domains != expected_domains):
            raise ValueError("Native workspace configuration is inconsistent")
        for resource in ("index.html", "offline.html", "connection.js", "workspace.js", "host.js", "shell.css", "icon.png"):
            if ipa.getinfo(APP + "public/" + resource).file_size == 0:
                raise ValueError("Missing workspace asset: " + resource)
        return info["CFBundleShortVersionString"]


def verify_checksum(path):
    line = path.with_suffix(".ipa.sha256").read_text(encoding="ascii").split()
    if len(line) != 2 or line[1].lstrip("*") != path.name:
        raise ValueError("Invalid IPA checksum manifest")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != line[0].lower():
        raise ValueError("IPA checksum mismatch. Download the Actions artifact again.")


def signer_dir():
    roots = [Path(os.environ[key]) for key in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(key)]
    if os.environ.get("LOCALAPPDATA"):
        roots.insert(0, Path(os.environ["LOCALAPPDATA"]) / "Programs")
    for root in roots:
        folder = root / "iPASide"
        if (folder / "iPASide.exe").is_file() and (folder / "engine/python/python.exe").is_file():
            return folder
    return None


def select_usb(devices):
    serials = list(dict.fromkeys(d["serial"] for d in devices
                                  if str(d.get("connection_type", "")).upper() == "USB" and d.get("serial")))
    if len(serials) == 1:
        return serials[0]
    if not serials:
        return None
    for index, serial in enumerate(serials, 1):
        print(f"{index}. iPhone/iPad …{serial[-6:]}")
    choice = input("Chọn số của thiết bị cần cài (Enter để huỷ): ").strip()
    if not choice.isdecimal() or not 1 <= int(choice) <= len(serials):
        raise ValueError("Đã huỷ chọn thiết bị.")
    return serials[int(choice) - 1]


def install(path):
    if sys.platform != "win32":
        raise ValueError("The USB launcher requires Windows.")
    folder = signer_dir()
    if not folder:
        print("Cài iPASide cho Windows một lần từ " + OFFICIAL_INSTALLER, flush=True)
        input("Sau khi cài xong, nhấn Enter để tiếp tục. ")
        folder = signer_dir()
        if not folder:
            raise ValueError("Chưa tìm thấy iPASide trong thư mục cài đặt chuẩn.")
    engine = [str(folder / "engine/python/python.exe"), "-I", "-m", "ipaside_engine"]
    def query(*args):
        result = subprocess.run([*engine, *args, "--json"], check=True, stdout=subprocess.PIPE, cwd=folder)
        return json.loads(result.stdout)
    print("Đang đợi iPhone qua USB. Mở khoá và chọn Tin cậy nếu được hỏi. Ctrl+C để huỷ.", flush=True)
    device = select_usb(query("devices"))
    while not device:
        time.sleep(3)
        device = select_usb(query("devices"))
    if not query("login", "--status").get("authenticated"):
        subprocess.Popen([str(folder / "iPASide.exe")], cwd=folder)
        print("Đăng nhập Apple ID và xác nhận trong cửa sổ iPASide. Aurora sẽ tự tiếp tục.", flush=True)
        while not query("login", "--status").get("authenticated"):
            time.sleep(3)
    subprocess.run([*engine, "sideload", str(path), "--udid", device, "--connection", "usb"],
                   cwd=folder, check=True)
    print("Trình cài đã báo thành công. Mở Neko Aurora trên iPhone.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "install"])
    parser.add_argument("ipa", nargs="?", type=Path, default=Path(__file__).with_name("NekoAurora.ipa"))
    args = parser.parse_args()
    path = args.ipa.resolve()
    verify_checksum(path)
    version = check_ipa(path)
    print(f"Neko Aurora {version} · arm64 iPhoneOS · SHA-256 OK", flush=True)
    if args.action == "install":
        install(path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, KeyError, zipfile.BadZipFile, plistlib.InvalidFileException,
            subprocess.CalledProcessError, KeyboardInterrupt) as error:
        sys.exit(str(error) or "Đã huỷ.")
