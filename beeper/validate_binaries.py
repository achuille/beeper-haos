"""Build-only download/integrity/ELF check. Not a runtime compatibility test.

Downloads fixed official releases from artifacts.json; never follows the live feed
at build time. Source packages contain no Beeper executables or account data.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import tarfile
import tempfile
import urllib.parse
import urllib.request


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def check_elf(binary):
    binary = Path(binary)
    size = binary.stat().st_size
    with binary.open('rb') as source:
        header = source.read(64)
    if len(header) != 64 or header[:6] != b'\x7fELF\x02\x01':
        raise ValueError(f'{binary.name}: expected complete little-endian ELF64 header')
    if int.from_bytes(header[18:20], 'little') != 62:
        raise ValueError(f'{binary.name}: expected amd64')
    phoff = struct.unpack_from('<Q', header, 32)[0]
    ehsize, phentsize, phnum = struct.unpack_from('<HHH', header, 52)
    if ehsize != 64 or phnum < 1 or phentsize != 56 or phoff + phentsize * phnum > size:
        raise ValueError(f'{binary.name}: invalid/truncated ELF program headers')


def extract_checked(archive, entry, destination, expected_hash):
    with tarfile.open(archive, 'r:gz') as package:
        members = package.getmembers()
        for member in members:
            name = PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isfile() or member.isdir()):
                raise ValueError('Unsafe archive entry')
        matches = [member for member in members if member.name == entry]
        if len(matches) != 1 or not matches[0].isfile():
            raise ValueError('Expected exactly one pinned executable entry')
        source = package.extractfile(matches[0])
        with source, Path(destination).open('wb') as output:
            shutil.copyfileobj(source, output, 1024 * 1024)
    if sha256(destination) != expected_hash:
        Path(destination).unlink(missing_ok=True)
        raise ValueError('Executable checksum mismatch')
    check_elf(destination)
    Path(destination).chmod(0o555)


def download_checked(item, destination):
    parsed = urllib.parse.urlsplit(item['url'])
    allowed = {'github.com', 'beeper-desktop.download.beeper.com'}
    if parsed.scheme != 'https' or parsed.hostname not in allowed:
        raise ValueError('Only pinned official HTTPS release URLs are permitted')
    sha256_digest, sha512_digest = hashlib.sha256(), hashlib.sha512()
    count = 0
    with urllib.request.urlopen(item['url'], timeout=60) as response, Path(destination).open('wb') as output:
        if urllib.parse.urlsplit(response.url).scheme != 'https':
            raise ValueError('Refusing insecure redirect')
        while chunk := response.read(1024 * 1024):
            count += len(chunk)
            if count > item['archive_bytes']:
                raise ValueError('Archive exceeds pinned size')
            sha256_digest.update(chunk)
            sha512_digest.update(chunk)
            output.write(chunk)
    if count != item['archive_bytes'] or sha256_digest.hexdigest() != item['archive_sha256']:
        raise ValueError('Archive size/checksum mismatch')
    publisher_sha512 = item.get('publisher_sha512_base64')
    if publisher_sha512 and base64.b64encode(sha512_digest.digest()).decode() != publisher_sha512:
        raise ValueError('Publisher SHA-512 mismatch')


def prepare(directory, manifest):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='beeper-build-') as temp:
        for key, name in [('cli', 'beeper'), ('server', 'beeper-server')]:
            item = manifest[key]
            archive = Path(temp) / (key + '.tar.gz')
            download_checked(item, archive)
            target = Path(temp) / name
            extract_checked(archive, item['archive_entry'], target, item['binary_sha256'])
            shutil.copy2(target, directory / name)
    license_text = manifest['cli']['license_notice']
    if hashlib.sha256(license_text.encode()).hexdigest() != manifest['cli']['license_notice_sha256']:
        raise ValueError('CLI license notice checksum mismatch')
    (directory / 'CLI-LICENSE.txt').write_text(license_text)


def validate(directory, manifest):
    for key, name in [('cli', 'beeper'), ('server', 'beeper-server')]:
        binary = Path(directory) / name
        if sha256(binary) != manifest[key]['binary_sha256']:
            raise ValueError(f'{name}: does not match pinned official binary')
        check_elf(binary)
        result = subprocess.run(
            ['ldd', str(binary)], capture_output=True, text=True, timeout=15,
            env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'},
        )
        output = result.stdout + result.stderr
        # Do not mistake ldd's "not a dynamic executable" for proof of a
        # valid static executable. These exact pinned releases are dynamic.
        if 'not found' in output or result.returncode != 0:
            raise ValueError(f'{name}: unresolved loader dependencies: {output}')
    print('Pinned binary hashes and ELF/loader dependencies checked. Runtime and HAOS testing remain required.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--directory', type=Path, default=Path('/opt/beeper'))
    parser.add_argument('--manifest', type=Path, default=Path(__file__).with_name('artifacts.json'))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    if args.download:
        prepare(args.directory, manifest)
    validate(args.directory, manifest)


if __name__ == '__main__':
    main()
