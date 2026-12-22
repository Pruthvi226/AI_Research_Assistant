"""Offline snapshot of a stopped Scientia volume and matching PostgreSQL dump.

No AWS calls unless an s3:// destination is explicitly supplied. Run on the host.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
import uuid


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def files_under(root):
    files = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError('Snapshot requires plain files and directories')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = digest(path)
    return files


def verify(root):
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf8'))
    actual = files_under(root)
    actual.pop('manifest.json')
    if not actual or manifest != actual or 'postgres.dump' not in actual:
        raise ValueError('Snapshot evidence does not match contents')
    return actual


def create(data, dump, target):
    data, dump, target = data.resolve(), dump.resolve(), target.resolve()
    if not data.is_dir() or target.exists() or target.is_relative_to(data) or dump.is_relative_to(data):
        raise ValueError('Choose separate data, dump and new destination paths')
    with dump.open('rb') as stream:
        if stream.read(5) != b'PGDMP':
            raise ValueError('Use PostgreSQL custom archive format')
    files = files_under(data)
    if not files:
        raise ValueError('Refusing to save an empty data directory')
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        root = Path(staging) / 'snapshot'
        root.mkdir(mode=0o700)
        shutil.copytree(data, root / 'data', symlinks=True)
        shutil.copyfile(dump, root / 'postgres.dump')
        expected = {f'data/{key}': value for key, value in files.items()}
        expected['postgres.dump'] = digest(dump)
        (root / 'manifest.json').write_text(json.dumps(expected, sort_keys=True), encoding='utf8')
        verify(root)
        root.rename(target)


def archive(root, uri):
    parsed = urlsplit(uri)
    if (parsed.scheme != 's3' or not parsed.hostname or parsed.netloc != parsed.hostname
            or parsed.query or parsed.fragment or '..' in parsed.path):
        raise ValueError('Supply a private s3://bucket/prefix')
    verify(root)
    target = uri.rstrip('/') + '/' + uuid.uuid4().hex
    # Publish manifest last. A partial upload has no completion marker.
    for name in ('data', 'postgres.dump', 'manifest.json'):
        cmd = ['aws', 's3', 'cp', str(root / name), target + '/' + name,
               '--sse', 'AES256', '--only-show-errors', '--no-follow-symlinks']
        if name == 'data':
            cmd.append('--recursive')
        subprocess.run(cmd, check=True)
    return target


def restore(snapshot, destination):
    verify(snapshot)
    if destination.exists() or destination.resolve().is_relative_to(snapshot.resolve()):
        raise ValueError('Restore to a fresh directory outside the backup')
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        root = Path(staging) / 'restore'
        shutil.copytree(snapshot, root, symlinks=True)
        verify(root)
        root.chmod(0o700)
        root.rename(destination)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['create', 'verify', 'restore', 'archive'])
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--data', type=Path)
    parser.add_argument('--dump', type=Path)
    parser.add_argument('--destination', type=Path)
    parser.add_argument('--s3')
    args = parser.parse_args()
    if args.action == 'create' and args.data and args.dump:
        create(args.data, args.dump, args.snapshot)
    elif args.action == 'verify':
        verify(args.snapshot)
    elif args.action == 'restore' and args.destination:
        restore(args.snapshot, args.destination)
    elif args.action == 'archive' and args.s3:
        print(archive(args.snapshot, args.s3))
    else:
        parser.error('create needs --data and --dump, restore needs --destination, archive needs --s3')
