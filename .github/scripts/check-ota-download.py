#!/usr/bin/env python3
"""Verify that the public GitHub OTA exactly matches the staged update feed.

Modi:
  --tag <feed.json>...          nur den gemeinsamen Release-Tag ausgeben (release.sh)
  <feed.json>...                jeden Feed pruefen: Download, Groesse, SHA-256, OTA-Metadaten, Signatur
  --feed-pr-base <sha>          geaenderte Feeds gegen einen Basis-Commit pruefen (GitHub Action)
  --zip-dir <dir>               statt Download lokale ZIPs aus <dir> nehmen (Test vor dem Upload)
  --cert <pem>                  OTA-Zertifikat (Standard .github/releasekey.x509.pem)
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

DEVICE = "gts7fewifi"
RELEASE_URL = "https://github.com/Sujant-h/gts7fewifi-releases/releases/download/"
FEEDS = tuple(Path(f"{DEVICE}-{v}.json") for v in ("microg", "vanilla"))
OTA_NAME = re.compile(
    r"lineage-(?P<tag>\d+\.\d+-\d{8})-UNOFFICIAL-gts7fewifi-(?P<variant>microg|vanilla)\.zip"
)


def parse_feed(path, contents):
    records = json.loads(contents)
    if type(records) is not list or len(records) != 1:
        raise ValueError(f"{path}: erwartet genau einen Build-Eintrag")
    (record,) = records
    if len(record["files"]) != 1:
        raise ValueError(f"{path}: erwartet genau eine Datei")
    (asset,) = record["files"]
    name = asset["filename"]
    match = OTA_NAME.fullmatch(name)
    if not match:
        raise ValueError(f"Unerwarteter oeffentlicher OTA-Dateiname: {name}")
    tag, variant = match.group("tag", "variant")
    if path.name != f"{DEVICE}-{variant}.json":
        raise ValueError(f"Updater-JSON und OTA-Variante passen nicht: {path}")
    if asset["url"] != f"{RELEASE_URL}{tag}/{name}":
        raise ValueError(f"Unerwartete Download-URL in {path}")
    if not re.fullmatch(r"[0-9a-f]{64}", asset["sha256"]):
        raise ValueError(f"Ungueltiger SHA-256-Wert in {path}")
    if type(asset["size"]) is not int or asset["size"] <= 0:
        raise ValueError(f"Ungueltige OTA-Groesse in {path}")
    if type(record["datetime"]) is not int or record["datetime"] <= 0:
        raise ValueError(f"Ungueltiger Build-Zeitstempel in {path}")
    if record["type"] != "unofficial" or record["version"] != tag.split("-")[0]:
        raise ValueError(f"Build-Typ oder Version passt nicht: {path}")
    if type(asset["os_sdk_level"]) is not int or asset["os_sdk_level"] <= 0:
        raise ValueError(f"Ungueltiger SDK-Level in {path}")
    date.fromisoformat(asset["os_patch_level"])
    return tag, record["datetime"], asset


def read_feed(path):
    return parse_feed(path, path.read_text())


def download(asset, target):
    """Laedt das Asset nach target, bricht ab, sobald es groesser als angegeben wird."""
    command = [
        "curl", "--disable", "--fail", "--silent", "--show-error", "--location",
        "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "20",
        "--max-time", "1200", "--max-filesize", str(asset["size"]), asset["url"],
    ]
    size = 0
    with subprocess.Popen(command, stdout=subprocess.PIPE) as curl, target.open("wb") as out:
        for block in iter(lambda: curl.stdout.read(1024 * 1024), b""):
            size += len(block)
            if size > asset["size"]:
                curl.kill()
                raise ValueError(f"Download zu gross: {asset['url']}")
            out.write(block)
        if curl.wait():
            raise ValueError(f"Download fehlgeschlagen: {asset['url']}")


def sha256_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_metadata(path, datetime, asset):
    """Die Updater-App vergleicht datetime mit ro.build.date.utc des installierten Builds.
    Weicht datetime vom post-timestamp des ZIPs ab, bietet sie dasselbe Update endlos an
    (datetime groesser) oder gar nicht (kleiner)."""
    with zipfile.ZipFile(path) as archive:
        text = archive.read("META-INF/com/android/metadata").decode()
    meta = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    expected = {
        "post-timestamp": str(datetime),
        "pre-device": DEVICE,
        "post-sdk-level": str(asset["os_sdk_level"]),
        "post-security-patch-level": asset["os_patch_level"],
        "ota-type": "BLOCK",
    }
    bad = [f"{k}={meta.get(k)!r} (Feed {v!r})" for k, v in expected.items() if meta.get(k) != v]
    if bad:
        raise ValueError(f"OTA-Metadaten passen nicht zu {asset['filename']}: " + ", ".join(bad))


def check_signature(path, cert):
    """Ganzdatei-Signatur wie bootable/recovery/verifier.cpp und check_ota_package_signature.py:
    Footer (2 Byte Signaturbeginn) ff ff (2 Byte Kommentarlaenge), PKCS#7 ueber alles bis vor die
    Kommentarlaenge. -nointern -certfile: nur unser Zertifikat zaehlt, fremde Signer schlagen fehl."""
    with path.open("rb") as stream:
        stream.seek(0, 2)
        length = stream.tell()
        if length < 6:
            raise ValueError(f"{path.name}: zu klein fuer eine Signatur")
        stream.seek(length - 6)
        footer = stream.read(6)
        if footer[2:4] != b"\xff\xff":
            raise ValueError(f"{path.name}: keine Ganzdatei-Signatur (Footer)")
        signature_from_end = footer[0] | footer[1] << 8
        comment_length = footer[4] | footer[5] << 8
        if not 6 < signature_from_end <= comment_length < length:
            raise ValueError(f"{path.name}: Signatur-Footer ungueltig")
        stream.seek(length - signature_from_end)
        signature = stream.read(signature_from_end - 6)
        signed_length = length - comment_length - 2
        with tempfile.NamedTemporaryFile(suffix=".p7s") as sig:
            sig.write(signature)
            sig.flush()
            command = [
                "openssl", "cms", "-verify", "-binary", "-inform", "DER", "-in", sig.name,
                "-content", "/dev/stdin", "-certfile", str(cert), "-nointern", "-noverify",
                "-out", "/dev/null",
            ]
            openssl = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            stream.seek(0)
            left = signed_length
            try:
                while left:
                    block = stream.read(min(left, 1024 * 1024))
                    if not block:
                        break
                    left -= len(block)
                    openssl.stdin.write(block)
                openssl.stdin.close()
            except BrokenPipeError:
                pass
            error = openssl.stderr.read().decode(errors="replace").strip()
            if openssl.wait() or left:
                raise ValueError(f"{path.name}: OTA-Signatur passt nicht zu {cert}: {error}")


def verify_asset(datetime, asset, cert, zip_dir=None):
    with tempfile.TemporaryDirectory() as tmp:
        if zip_dir:
            path = zip_dir / asset["filename"]
        else:
            path = Path(tmp) / asset["filename"]
            download(asset, path)
        size = path.stat().st_size
        digest = sha256_file(path)
        if size != asset["size"] or digest != asset["sha256"]:
            raise ValueError(f"Download stimmt nicht mit Updater-JSON ueberein: {asset['url']}")
        check_metadata(path, datetime, asset)
        check_signature(path, cert)
    source = "lokal" if zip_dir else "Download"
    print(f"OK {asset['filename']} ({source}): {size} Byte, SHA-256 {digest}, "
          f"post-timestamp {datetime}, Signatur ok")


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def check_upgrade_report(report, old_timestamp, old_asset, timestamp, asset):
    """Beleg fuer das microG-Upgrade vom veroeffentlichten Build auf den neuen.
    method "device" (Standard, ota-upgrade-check.sh): Update am Tablet mit erhaltenen Daten.
    method "static" (ota-vergleich.sh): Paketvergleich der beiden OTA-ZIPs ohne FEHLER, nur wenn am
    Tablet nicht der veroeffentlichte Build lief. Er muss genau das ZIP des bisherigen Feeds nennen."""
    expected = {
        "result": "PASS", "device": DEVICE, "variant": "microg",
        "from_datetime": old_timestamp, "to_datetime": timestamp,
        "filename": asset["filename"], "sha256": asset["sha256"],
    }
    method = report.get("method", "device")
    if method == "static":
        expected.update(from_filename=old_asset["filename"], from_sha256=old_asset["sha256"],
                        fehler=0)
    elif method != "device":
        raise ValueError(f"microG-Upgradebericht: unbekannte Methode {method!r}")
    bad = [k for k, v in expected.items() if report.get(k) != v]
    if bad:
        raise ValueError("microG-Upgradebericht passt nicht zu Ausgangsbuild und OTA: " + ", ".join(bad))
    print(f"OK microG-Upgradebericht ({method}): {old_asset['filename']} -> {asset['filename']}")


def verify_feed_pr(base, cert, zip_dir=None):
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("Ungueltiger Basis-Commit")
    changed_paths = git("diff", "--name-only", base, "HEAD").splitlines()
    changed = []
    for path in FEEDS:
        old = git("show", f"{base}:{path}")
        current = path.read_text()
        if json.loads(old) != json.loads(current):
            changed.append((path, old, current))
    if not changed:
        print("Updater-Feeds unveraendert")
        return
    # Workflow und Pruefskript kommen aus dem Basis-Commit; ihre Aenderung gehoert in einen eigenen PR.
    tooling = [p for p in changed_paths if p.startswith(".github/")]
    if tooling:
        raise ValueError("Feed-Aenderung zusammen mit .github/ (eigener PR): " + ", ".join(tooling))
    tags = set()
    for path, old, current in changed:
        _, old_timestamp, old_asset = parse_feed(path, old)
        tag, timestamp, asset = parse_feed(path, current)
        tags.add(tag)
        if timestamp <= old_timestamp:
            raise ValueError(f"Build-Zeitstempel muss steigen: {path}")
        if path.name.endswith("-microg.json"):
            check_upgrade_report(json.loads(Path("ota-upgrade-microg.json").read_text()),
                                 old_timestamp, old_asset, timestamp, asset)
        verify_asset(timestamp, asset, cert, zip_dir)
    if len(tags) != 1:
        raise ValueError("Geaenderte Feeds zeigen auf verschiedene Release-Tags: " + ", ".join(sorted(tags)))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", action="store_true", help="Nur den Release-Tag ausgeben")
    parser.add_argument("--feed-pr-base", help="Feed-Aenderungen gegen diesen Git-Commit pruefen")
    parser.add_argument("--cert", type=Path, default=Path(".github/releasekey.x509.pem"))
    parser.add_argument("--zip-dir", type=Path, help="Lokale OTA-ZIPs statt Download")
    parser.add_argument("feeds", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        if args.feed_pr_base:
            if args.feeds or args.tag:
                parser.error("--feed-pr-base ist ein separater Modus")
            verify_feed_pr(args.feed_pr_base, args.cert, args.zip_dir)
            return
        if not args.feeds:
            parser.error("Mindestens ein Updater-JSON angeben")
        feeds = [read_feed(path) for path in args.feeds]
        if args.tag:
            tags = {tag for tag, _, _ in feeds}
            if len(tags) != 1:
                raise ValueError("Updater-Dateien gehoeren zu verschiedenen Release-Tags")
            print(tags.pop())
            return
        for _, datetime, asset in feeds:
            verify_asset(datetime, asset, args.cert, args.zip_dir)
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile,
            subprocess.CalledProcessError) as exc:
        parser.exit(1, f"FEHLER: {exc}\n")


if __name__ == "__main__":
    main()
