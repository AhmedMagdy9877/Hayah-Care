import argparse
import getpass
import io
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import subprocess
import zipfile

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url

from app.core.config import settings

MAGIC = b'HAYAHCARE1'


def password():
    value = os.environ.get('CARE_BACKUP_PASSWORD') or getpass.getpass('Backup encryption password: ')
    if len(value) < 16:
        raise SystemExit('Use an encryption password of at least 16 characters.')
    return value.encode()


def key(value, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(value)


def encrypt(data, value):
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    return MAGIC + salt + nonce + AESGCM(key(value, salt)).encrypt(nonce, data, MAGIC)


def decrypt(data, value):
    if not data.startswith(MAGIC):
        raise ValueError('Unsupported backup format')
    offset = len(MAGIC)
    salt, nonce = data[offset:offset + 16], data[offset + 16:offset + 28]
    return AESGCM(key(value, salt)).decrypt(nonce, data[offset + 28:], MAGIC)


def database_command(container, program):
    url = make_url(settings.DATABASE_URL)
    env = dict(os.environ, PGPASSWORD=url.password or '')
    prefix = ['docker', 'exec', '-i', '-e', 'PGPASSWORD', container] if container else []
    command = prefix + [program, '--host', '127.0.0.1' if container else url.host, '--port', '5432' if container else str(url.port or 5432), '--username', url.username, '--dbname', url.database]
    return command, env


def backup(output, container, value):
    command, env = database_command(container, 'pg_dump')
    dump = subprocess.run(command + ['--format=custom', '--no-owner', '--no-acl', '--schema=public'], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as target:
        target.writestr('database.dump', dump)
        target.writestr('manifest.json', json.dumps({'version': 1, 'database': make_url(settings.DATABASE_URL).database}))
        root = Path(settings.CARE_UPLOAD_DIR)
        if root.exists():
            for path in root.iterdir():
                if path.is_file() and path.suffix in ('.pdf', '.jpg'):
                    target.write(path, 'documents/' + path.name)
    with output.open('xb') as stream:
        stream.write(encrypt(archive.getvalue(), value))
    print('Encrypted database and document backup created.')


def restore(source, container, value):
    url = make_url(settings.DATABASE_URL)
    if 'test' not in (url.database or ''):
        raise SystemExit('Restore only into a separate empty database whose name contains test.')
    engine = create_engine(url)
    with engine.connect() as connection:
        if inspect(connection).get_table_names():
            raise SystemExit('Restore target must be empty; existing tables are never overwritten.')
    engine.dispose()
    archive = zipfile.ZipFile(io.BytesIO(decrypt(source.read_bytes(), value)))
    documents = []
    for name in archive.namelist():
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name:
            raise ValueError('Unsafe archive path')
        if name.startswith('documents/'):
            if len(path.parts) != 2 or path.suffix not in ('.pdf', '.jpg'):
                raise ValueError('Unsupported document path')
            documents.append((path.name, archive.read(name)))
    root = Path(settings.CARE_UPLOAD_DIR)
    if any((root / name).exists() for name, data in documents):
        raise SystemExit('Restore document directory must not contain conflicting files.')
    command, env = database_command(container, 'pg_restore')
    subprocess.run(command + ['--single-transaction', '--exit-on-error', '--no-owner', '--no-acl', '--schema=public'], input=archive.read('database.dump'), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    root.mkdir(parents=True, exist_ok=True)
    for name, data in documents:
        with (root / name).open('xb') as stream:
            stream.write(data)
    print('Backup restored into the isolated empty test database and document directory.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['backup', 'restore'])
    parser.add_argument('archive', type=Path)
    parser.add_argument('--container')
    args = parser.parse_args()
    try:
        (backup if args.operation == 'backup' else restore)(args.archive, args.container, password())
    except Exception as exc:
        raise SystemExit('Backup operation failed (' + type(exc).__name__ + '); private details were not logged.') from None


if __name__ == '__main__':
    main()
