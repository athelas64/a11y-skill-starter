# -*- coding: utf-8 -*-
"""Secrets of an audit (test-account passwords, tokens) — kept in Windows Credential Manager through `keyring`,
never in the audit folder (it syncs to a cloud-synced folder) and never printed.

The user stores a secret once, typing it into a hidden prompt (in Claude Code: prefix the command with `!`):
    python audit_secrets.py set <audit-id> <name>          e.g.  set my-audit password
    python audit_secrets.py check <audit-id> <name>        is it stored? (prints yes/no, never the value)
    python audit_secrets.py delete <audit-id> <name>

audit.yaml refers to it as  login.secrets.<name>: keyring:a11y/<audit-id>/<name>   (or env:<VARIABLE>).
Scripts get the values as environment variables of a child process only:
    python audit_secrets.py run [folder] -- <command …>    each login.secrets entry → A11Y_SECRET_<NAME>
Python callers: `from audit_secrets import resolve` → dict name → value (do not log it).
In Credential Manager they appear under "Windows Credentials" → "Generic Credentials" with the address
a11y/<audit-id> and the user name <name>. The same entry can be made without this script — Control Panel →
Credential Manager → Add a generic credential (address a11y/<audit-id>, user name <name>, password = the secret),
or `cmdkey /generic:a11y/<audit-id> /user:<name> /pass` (prompts for the password); `check` confirms it is readable.
"""
import getpass
import os
import subprocess
import sys

import keyring

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def service(audit_id):
    return f'a11y/{audit_id}'


def lookup(ref):
    ref = str(ref)
    if ref.startswith('env:'):
        return os.environ.get(ref[4:])
    if ref.startswith('keyring:'):
        svc, _, name = ref[8:].rpartition('/')
        return keyring.get_password(svc, name)
    raise ValueError(f'unknown secret reference {ref!r}')


def resolve(cfg):
    out = {}
    for name, ref in (cfg.get('login', {}).get('secrets') or {}).items():
        val = lookup(ref)
        if val is None:
            raise SystemExit(f'secret {name!r} ({ref}) is not stored — run: python {__file__} set '
                             f'{cfg.get("id")} {name}   (with ! in front, in Claude Code)')
        out[name] = val
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    cmd = a[0]
    if cmd in ('set', 'check', 'delete'):
        if len(a) != 3:
            raise SystemExit(__doc__)
        svc, name = service(a[1]), a[2]
        if cmd == 'set':
            v1 = getpass.getpass(f'{svc}/{name}: ')
            v2 = getpass.getpass('again: ')
            if not v1 or v1 != v2:
                raise SystemExit('empty or not the same — nothing stored')
            keyring.set_password(svc, name, v1)
            print(f'stored as {svc}/{name}; in the brief: login.secrets.{name}: keyring:{svc}/{name}')
        elif cmd == 'check':
            print('yes' if keyring.get_password(svc, name) is not None else 'no')
        else:
            keyring.delete_password(svc, name)
            print('deleted')
        return
    if cmd == 'run':
        if '--' not in a:
            raise SystemExit(__doc__)
        i = a.index('--')
        folder = a[1] if i > 1 else '.'
        from audit_config import load
        env = dict(os.environ)
        for name, val in resolve(load(folder)).items():
            env['A11Y_SECRET_' + name.upper().replace('-', '_')] = val
        sys.exit(subprocess.call(a[i + 1:], env=env))
    raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
