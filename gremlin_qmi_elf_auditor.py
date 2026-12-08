# SPDX-FileCopyrightText: 2026 Gremlin Labs
# SPDX-License-Identifier: MIT

"""GREMLIN QMI ELF AUDITOR v0.1.1 - offline, read-only ELF inventory."""
from pathlib import Path
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from io import BytesIO
from elftools.common.exceptions import ELFError

from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parent / 'qmi'
INTEREST = re.compile(r'^(?:nas_|qmi_nas_|qmi_client_|qmi_idl_|qmi_cci_|qmi_qmux_if_)', re.I)


def audit(path):
    raw = path.read_bytes()
    with BytesIO(raw) as f:
        elf = ELFFile(f)
        dyn = elf.get_section_by_name('.dynamic')
        sym = elf.get_section_by_name('.dynsym')
        dependencies = [t.needed for t in dyn.iter_tags() if t.entry.d_tag == 'DT_NEEDED'] if dyn is not None else []
        exports, imports = [], []
        if sym is not None:
            for s in sym.iter_symbols():
                if not s.name or s['st_info']['bind'] not in ('STB_GLOBAL', 'STB_WEAK'):
                    continue
                if s['st_shndx'] == 'SHN_UNDEF':
                    imports.append(s.name)
                elif s['st_other']['visibility'] in ('STV_DEFAULT', 'STV_PROTECTED'):
                    exports.append({'name': s.name, 'value': hex(s['st_value']), 'size': s['st_size'], 'type': s['st_info']['type']})
        return {'file': path.name, 'bytes': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest(),
                'machine': elf['e_machine'], 'bits': elf.elfclass,
                'endianness': 'little' if elf.little_endian else 'big',
                'dependencies': dependencies, 'exports': exports, 'imports': imports}


def main():
    paths = sorted(ROOT.glob('*.so'))
    if not paths:
        print(f'No .so files found: {ROOT}', file=sys.stderr)
        return 1
    print('GREMLIN QMI ELF AUDITOR v0.1.1')
    results = []
    errors = []
    now = datetime.now(timezone.utc)
    for path in paths:
        try:
            r = audit(path)
        except (ELFError, OSError, ValueError) as exc:
            errors.append({'file': path.name, 'error': str(exc)})
            continue
        results.append(r)
        print(f"\n=== {r['file']} | {r['machine']} | ELF{r['bits']} | {r['endianness']} ===")
        print('NEEDED:', ', '.join(r['dependencies']) or '(none)')
        print(f"EXPORTS: {len(r['exports'])} | IMPORTS: {len(r['imports'])}")
        for e in r['exports']:
            if INTEREST.search(e['name']):
                print(f"  {e['value']:>10} {e['size']:>5} {e['name']}")
    out = ROOT / ('elf_audit_' + now.strftime('%Y%m%dT%H%M%S_%fZ') + '.json')
    report = {'tool': 'Gremlin QMI ELF Auditor 0.1.1', 'utc': now.isoformat(), 'pyelftools': version('pyelftools'), 'results': results, 'errors': errors}
    with out.open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print('FILES:', len(results), '| ERRORS:', len(errors))
    print(f'\nLOG: {out}')
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
