# SPDX-FileCopyrightText: 2026 Gremlin Labs
# SPDX-License-Identifier: GPL-2.0-only

"""Gremlin WCDMA state probe 0.1.1 - own handset, no subscriber identifiers in output."""
import argparse
import time
import json
from pathlib import Path
from datetime import datetime, timezone
from gremlin_diag_explorer import encode, decode, find_diag_device

REQUEST = bytes.fromhex('4b 04 0f 00')
STATES = {0:'IDLE', 1:'FS', 2:'ACQ', 3:'BCH', 4:'PCH', 5:'FACH', 6:'DCH', 7:'DEACTIVATE', 8:'PCH_SLEEP', 9:'DEEP_SLEEP', 10:'STOPPED', 11:'SUSPENDED', 12:'PCH_BPLMN', 13:'WAIT_TRM_STOP'}
ERRORS = {0x13:'BAD_CMD', 0x14:'BAD_PARM', 0x15:'BAD_LEN', 0x16:'BAD_DEV', 0x18:'BAD_MODE'}

def parse(data):
    if len(data) == 23 and data.startswith(REQUEST):
        state = data[22]
        return {'status':('OK' if state in STATES else 'UNKNOWN_L1_STATE'), 'payload_bytes':len(data), 'l1_state':state, 'l1_name':STATES.get(state,'UNKNOWN')}
    return {'status':'UNRECOGNIZED_LAYOUT', 'payload_bytes':len(data)}

def run():
    import usb.core
    import usb.util
    d = find_diag_device()
    if d is None:
        return {'status':'DEVICE_NOT_FOUND'}
    claimed = False
    try:
        i = d[0][(2,0)]
        if (i.bInterfaceClass, i.bInterfaceSubClass, i.bInterfaceProtocol) != (255,255,255) or {e.bEndpointAddress for e in i} != {2,0x83}:
            return {'status':'UNEXPECTED_INTERFACE'}
        usb.util.claim_interface(d,2)
        claimed = True
        tx = encode(REQUEST)
        print('WCDMA_STATE TX:',tx.hex(' '),flush=True)
        if d.write(2,tx,timeout=3000) != len(tx):
            return {'status':'SHORT_WRITE'}
        deadline = time.monotonic()+5
        pending = bytearray()
        while time.monotonic() < deadline:
            try:
                pending.extend(bytes(d.read(0x83,4096,timeout=max(1,int((deadline-time.monotonic())*1000)))))
            except usb.core.USBTimeoutError:
                break
            while 0x7e in pending:
                end = pending.index(0x7e)
                frame = bytes(pending[:end]); del pending[:end+1]
                if not frame:
                    continue
                try:
                    data = decode(frame)
                except ValueError:
                    continue
                if data.startswith(REQUEST):
                    return {'crc':'PASS', **parse(data)}
                if data[0] in ERRORS and data[1:].startswith(REQUEST):
                    return {'status':ERRORS[data[0]], 'crc':'PASS'}
            if len(pending)>65536:
                return {'status':'OVERSIZED_FRAME'}
        return {'status':'TIMEOUT'}
    except (usb.core.USBError, ValueError, KeyError) as exc:
        return {'status':'USB_ERROR', 'detail':str(exc)}
    finally:
        try:
            if claimed:
                usb.util.release_interface(d,2)
        except usb.core.USBError as exc:
            print('Release warning:', exc)
        finally:
            try:
                usb.util.dispose_resources(d)
            except usb.core.USBError as exc:
                print('Dispose warning:', exc)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    if not __debug__:
        raise RuntimeError('Self-test requires Python without optimization')
    fake = REQUEST + bytes(18) + bytes([5])
    assert parse(decode(encode(fake)[:-1]))['l1_name']=='FACH'
    assert parse(fake+b'\0')['status']=='UNRECOGNIZED_LAYOUT'
    assert decode(encode(REQUEST)[:-1]) == REQUEST
    assert parse(REQUEST + bytes(18) + bytes([8]))['l1_name'] == 'PCH_SLEEP'
    assert parse(REQUEST + bytes(18) + bytes([255]))['status'] == 'UNKNOWN_L1_STATE'
    assert parse(bytes(23))['status'] == 'UNRECOGNIZED_LAYOUT'
    assert 'crc' not in parse(fake)
    print('SELF TEST PASS (v0.1.1, CRC, HDLC, WCDMA regression)')
    if args.self_test:
        return 0
    result = run()
    print(json.dumps(result,indent=2))
    now = datetime.now(timezone.utc)
    folder = Path(__file__).resolve().parent/'logs'; folder.mkdir(exist_ok=True)
    path = folder/('wcdma_'+now.strftime('%Y%m%dT%H%M%S_%fZ')+'.json')
    path.write_text(json.dumps({'utc':now.isoformat(),**result},indent=2),encoding='utf-8')
    print('LOG:',path)
    return 0 if result['status']=='OK' else 1

if __name__=='__main__':
    raise SystemExit(main())
