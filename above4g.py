#!/usr/bin/env python3
"""GA-X99-SLI F23 only. Status is read-only; writes require --yes."""
import argparse
import hashlib
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

GUID = 'ec87d643-eba4-4bb5-a1e5-3f3e36b20da9'
EFI = Path('/sys/firmware/efi/efivars')
DMI = Path('/sys/class/dmi/id')
BACKUPS = Path('/var/lib/x99-above4g')
OFFSET = 4 + 0x496
PROFILES = {
    'original': ('b13c33b15394a4e56b1839c99d87b069d9f66723caa6b6822d392ff5cb37f6d4',
                 'a15fc11159e4c1456f32aaeffbff5174e011eb2cb009d5244165cfc3e8115b81'),
    'post-cmos-20261206': ('bc71b1aa665a988d7ad7ac99eb944fbc886ecd43993ca70a4b406548d87eab8f',
                          '8a2241fdfe3332879987aae3bbfc7493e2064e754953eb2414d2a5757411001b'),
    'post-cmos-20261231-bdx': ('bc71b1aa665a988d7ad7ac99eb944fbc886ecd43993ca70a4b406548d87eab8f',
                               '15886afd354286407e79e5f208735d710d14dbc14d2560c0372797e9989a8af5'),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def shape(data):
    if len(data) != 1264 or data[:4] != bytes.fromhex('07000000'):
        raise ValueError('Unexpected Setup size/attributes; refusing')
    if data[OFFSET] not in (0, 1):
        raise ValueError('Unexpected setting value; refusing')

def identify(setup, intel):
    shape(setup)
    if len(intel) != 6097 or intel[:4] != bytes.fromhex('07000000'):
        raise ValueError('Unexpected IntelSetup size/attributes; refusing')
    normalized = bytearray(setup)
    normalized[OFFSET] = 0
    pair = (sha(normalized), sha(intel))
    for name, expected in PROFILES.items():
        if pair == expected:
            return name
    raise ValueError('Unreviewed configuration; no writes allowed. Save status and compare against a trusted backup/IFR; do not just replace hashes.')

def snapshot():
    for field, expected in [('board_name', 'X99-SLI-CF'), ('bios_version', 'F23')]:
        actual = (DMI / field).read_text().strip()
        if actual != expected:
            raise ValueError(f'{field}: expected {expected}, got {actual}; refusing')
    return tuple((EFI / f'{name}-{GUID}').read_bytes() for name in ('Setup', 'IntelSetup'))

def report(setup, intel):
    for name, data in [('Setup', setup), ('IntelSetup', intel)]:
        print(f'{name}: length={len(data)}, attributes={data[:4].hex()}, SHA256={sha(data)}')
    shape(setup)
    print(f'Setup payload 0x496 = {setup[OFFSET]} (stored value; not proof of effective MMIO allocation)')

def secure_dir(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise ValueError(f'Unsafe backup directory: {path}')

def save(setup, intel):
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    secure_dir(BACKUPS)
    folder = BACKUPS / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(mode=0o700)
    for name, data in [('Setup.efivar', setup), ('IntelSetup.efivar', intel)]:
        with (folder / name).open('xb') as stream:
            os.chmod(folder / name, 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    print(f'Backup: {folder}', flush=True)
    return folder

def read_backup(folder):
    # Only direct children of the fixed backup root, never arbitrary paths.
    secure_dir(BACKUPS)
    if folder.parent != BACKUPS:
        raise ValueError('Backup must be a direct child of /var/lib/x99-above4g')
    secure_dir(folder)
    result = []
    for name in ('Setup.efivar', 'IntelSetup.efivar'):
        fd = os.open(folder / name, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
                raise ValueError('Unsafe backup file')
            result.append(stream.read())
    identify(*result)
    return tuple(result)

def write(current, desired, intel):
    import array
    import fcntl
    import subprocess
    shape(current)
    shape(desired)
    if [i for i, (a, b) in enumerate(zip(current, desired)) if a != b] != [OFFSET]:
        raise ValueError('Write must change exactly payload byte 0x496')
    path = EFI / f'Setup-{GUID}'
    with path.open('rb') as stream:
        flags = array.array('L', [0])
        fcntl.ioctl(stream.fileno(), 0x80086601, flags, True)
    immutable = bool(flags[0] & 0x10)
    chattr = '/usr/bin/chattr'
    if immutable:
        subprocess.run([chattr, '-i', str(path)], check=True)
    try:
        if snapshot() != (current, intel):
            raise ValueError('Configuration changed during preparation; refusing')
        fd = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
        try:
            count = os.write(fd, desired)  # one complete write; never truncate/unlink
        finally:
            os.close(fd)
        if count != len(desired) or snapshot() != (desired, intel):
            raise RuntimeError('EFI write/readback failed. DO NOT REBOOT; inspect current state.')
    finally:
        if immutable:
            subprocess.run([chattr, '+i', str(path)], check=True)
    print('Verified: only Setup payload 0x496 changed:', current[OFFSET], '->', desired[OFFSET])
    print('Readback SHA256:', sha(desired))
    print('No reboot performed. Reboot with display GPU first, then test P100 separately.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'apply', 'rollback'])
    parser.add_argument('--yes', action='store_true', help='Authorize the single-byte write')
    parser.add_argument('--backup', type=Path, help='Exact backup directory printed by apply')
    args = parser.parse_args()
    if not sys.platform.startswith('linux'):
        raise ValueError('Run on the Linux server booted in UEFI mode')
    if args.action != 'status' and (os.geteuid() != 0 or not args.yes):
        raise ValueError('Writes require sudo and --yes')
    # Serialize this tool; status does not create locks or files.
    lock = None
    if args.action != 'status':
        import fcntl
        fd = os.open('/run/x99-above4g.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        lock = os.fdopen(fd, 'a')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    setup, intel = snapshot()
    report(setup, intel)
    profile = identify(setup, intel)
    print('Reviewed profile:', profile)
    if args.action == 'status':
        return
    desired = bytearray(setup)
    if args.action == 'apply':
        desired[OFFSET] = 1
    else:
        if args.backup is None:
            raise ValueError('Rollback requires --backup with the exact saved directory')
        original, saved_intel = read_backup(args.backup)
        if intel != saved_intel or setup[:OFFSET] != original[:OFFSET] or setup[OFFSET+1:] != original[OFFSET+1:]:
            raise ValueError('Configuration differs beyond the target byte; refusing rollback')
        desired[OFFSET] = original[OFFSET]
    if setup == desired:
        print('Already in requested state; no write or backup needed')
        return
    save(setup, intel)
    write(setup, bytes(desired), intel)

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
