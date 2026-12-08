# SPDX-FileCopyrightText: 2026 Gremlin Labs
# SPDX-License-Identifier: GPL-2.0-only

"""GREMLIN DIAG EXPLORER v0.1.1 - Nexus 5 read-only diagnostic queries."""
import argparse
import json
import struct
import time
from datetime import datetime, timezone
from pathlib import Path

VERNO = b'\x00'
CM_STATE = b'\x4b\x0f\x00\x00'
COMMANDS = (('version', VERNO), ('cm_state', CM_STATE))
ERRORS = {0x13: 'BAD_CMD', 0x14: 'BAD_PARM', 0x15: 'BAD_LEN', 0x16: 'BAD_DEV', 0x18: 'BAD_MODE'}


def crc16(data):
    crc = 0xffff
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
    return crc ^ 0xffff


def encode(data):
    raw = data + struct.pack('<H', crc16(data))
    return raw.replace(b'\x7d', b'\x7d\x5d').replace(b'\x7e', b'\x7d\x5e') + b'\x7e'


def decode(frame):
    raw = bytearray()
    escaped = False
    for b in frame:
        if escaped:
            if b not in (0x5d, 0x5e):
                raise ValueError('Invalid escape')
            raw.append(b ^ 0x20)
            escaped = False
        elif b == 0x7d:
            escaped = True
        else:
            raw.append(b)
    if escaped or len(raw) < 3:
        raise ValueError('Truncated frame')
    data = bytes(raw[:-2])
    if crc16(data) != int.from_bytes(raw[-2:], 'little'):
        raise ValueError('CRC mismatch')
    return data


def parse(name, data):
    if name not in dict(COMMANDS):
        raise ValueError('Unknown query name')
    if not data.startswith(dict(COMMANDS)[name]):
        raise ValueError('Unexpected response header')
    if name == 'version':
        fmt = '<B11s8s11s8s8sBBB H BBB'
        if len(data) != struct.calcsize(fmt):
            raise ValueError(f'Unexpected VERNO size: {len(data)}')
        values = struct.unpack(fmt, data)
        keys = ('opcode', 'comp_date', 'comp_time', 'release_date', 'release_time', 'model_field', 'scm', 'mob_cai_rev', 'mob_model', 'firmware_rev', 'slot_cycle_index', 'msm_ver', 'unknown')
        return {k: v.decode('ascii', errors='replace').rstrip('\x00 ') if isinstance(v, bytes) else v for k, v in zip(keys, values)}
    if len(data) < 44:
        raise ValueError(f'Unexpected CM state size: {len(data)}')
    keys = ('call_state', 'oper_mode', 'system_mode', 'mode_pref', 'band_pref', 'roam_pref', 'srv_domain_pref', 'acq_order_pref', 'hybrid_pref', 'network_sel_mode_pref')
    result = dict(zip(keys, struct.unpack_from('<10I', data, 4)))
    if len(data) > 44:
        result['extra_bytes'] = len(data) - 44
    return result


def query(dev, name, request, usb_core):
    tx = encode(request)
    print(f'\n{name.upper()} TX: {tx.hex(" ")}', flush=True)
    if dev.write(0x02, tx, timeout=3000) != len(tx):
        raise RuntimeError('Short USB write')
    deadline = time.monotonic() + 5
    pending = bytearray()
    skipped = 0
    while time.monotonic() < deadline:
        try:
            chunk = bytes(dev.read(0x83, 4096, timeout=max(1, int((deadline-time.monotonic())*1000))))
        except usb_core.USBTimeoutError:
            break
        pending.extend(chunk)
        while 0x7e in pending:
            end = pending.index(0x7e)
            frame = bytes(pending[:end]); del pending[:end+1]
            if not frame:
                continue
            try:
                data = decode(frame)
            except ValueError:
                skipped += 1
                continue
            if data[0] in ERRORS and data[1:].startswith(request):
                return {'status': ERRORS[data[0]], 'crc': 'PASS', 'skipped_frames': skipped}
            if not data.startswith(request):
                skipped += 1
                continue
            result = {'status': 'OK', 'crc': 'PASS', 'rx_hex': (frame+b'\x7e').hex(' '), 'skipped_frames': skipped}
            try:
                result['fields'] = parse(name, data)
                if 'extra_bytes' in result['fields']:
                    result['status'] = 'PARTIAL_LAYOUT'
            except ValueError as e:
                result['status'] = 'UNRECOGNIZED_LAYOUT'
                result['detail'] = str(e)
            return result
        if len(pending) > 65536:
            raise RuntimeError('Oversized unterminated frame')
    return {'status': 'TIMEOUT', 'skipped_frames': skipped, 'partial_bytes': len(pending)}


def self_test():
    if not __debug__:
        raise RuntimeError('Self-test requires Python without optimization')
    assert crc16(b'123456789') == 0x906e
    assert encode(VERNO) == bytes.fromhex('00 78 f0 7e')
    assert decode(encode(b'\x7d\x7e')[:-1]) == b'\x7d\x7e'
    sample = bytes.fromhex('00 4a 61 6e 20 30 31 20 32 30 30 30 30 30 3a 30 30 3a 30 30 4a 61 6e 20 30 31 20 32 30 30 30 30 30 3a 30 30 3a 30 30 54 45 53 54 4f 4e 4c 59 00 00 00 d2 04 00 00 00 a2 6b 7e')
    assert encode(decode(sample[:-1])) == sample
    assert parse('version', decode(sample[:-1]))['firmware_rev'] == 1234
    assert parse('cm_state', CM_STATE + struct.pack('<10I', *range(10)))['system_mode'] == 2
    assert parse('cm_state', CM_STATE + bytes(44))['extra_bytes'] == 4
    for name, data in [('unknown', VERNO), ('cm_state', bytes(44))]:
        try:
            parse(name, data)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid input accepted')
    print('SELF TEST PASS (v0.1.1, CRC, HDLC, VERNO, CM regression)')


def find_diag_device():
    import os
    import usb.core
    from usb.backend.libusb1 import get_backend
    dll = os.environ.get("GREMLIN_LIBUSB_DLL")
    backend = get_backend(find_library=lambda _: dll) if dll else get_backend()
    if backend is None:
        raise RuntimeError("libusb backend unavailable")
    devices = list(usb.core.find(find_all=True, idVendor=0x1004, idProduct=0x61f1, backend=backend))
    if len(devices) > 1:
        raise RuntimeError("Multiple matching devices; stopping")
    return devices[0] if devices else None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    self_test()
    if args.self_test:
        return 0
    import usb.core
    import usb.util
    dev = find_diag_device()
    if dev is None:
        print('Nexus 5 DIAG USB device not found.'); return 1
    intf = dev[0][(2, 0)]
    if (intf.bInterfaceClass, intf.bInterfaceSubClass, intf.bInterfaceProtocol) != (255, 255, 255) or {e.bEndpointAddress for e in intf} != {0x02, 0x83}:
        print('Unexpected interface descriptor; stopping.'); return 1
    now = datetime.now(timezone.utc)
    report = {'tool': 'Gremlin DIAG Explorer 0.1.1', 'utc': now.isoformat(), 'usb_id': '1004:61f1', 'interface': 2, 'queries': {}}
    claimed = False
    try:
        usb.util.claim_interface(dev, 2); claimed = True
        for name, request in COMMANDS:
            result = query(dev, name, request, usb.core)
            report['queries'][name] = result
            print(json.dumps(result, indent=2))
            if name == 'version' and result['status'] != 'OK':
                break
    except (usb.core.USBError, RuntimeError, ValueError) as e:
        report['error'] = str(e)
        print('ERROR:', e)
    finally:
        try:
            if claimed:
                usb.util.release_interface(dev, 2)
        except usb.core.USBError as e:
            print('Release warning:', e)
        finally:
            usb.util.dispose_resources(dev)
    folder = Path(__file__).resolve().parent / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / ('diag_' + now.strftime('%Y%m%dT%H%M%S_%fZ') + '.json')
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('\nLOG:', path)
    return 0 if len(report['queries']) == 2 and all(r['status'] == 'OK' for r in report['queries'].values()) and 'error' not in report else 1


if __name__ == '__main__':
    raise SystemExit(main())
