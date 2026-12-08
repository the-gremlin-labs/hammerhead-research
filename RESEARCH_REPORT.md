# LG Nexus 5 (Hammerhead): Experimental DIAG Interface and QMI Architecture Analysis

Gremlin Labs
Research Report v0.1.1
2026-12-08
License: CC-BY-4.0

## Abstract

This report documents an experimental investigation of the LG Nexus 5 modem diagnostic interface and selected Qualcomm QMI libraries. The investigation combines physical USB communication, diagnostic packet validation and offline ELF analysis.

## 1. Experimental Environment

- Device: LG Nexus 5 (hammerhead)
- Host: Windows 11 AMD64
- Python: 3.12.10
- USB VID:PID: 1004:61f1
- DIAG interface: 2
- OUT endpoint: 0x02
- IN endpoint: 0x83

## 2. Transport Validation

The diagnostic transport uses HDLC-style byte escaping, a 0x7e frame delimiter and a reflected CRC-16 algorithm with polynomial 0x8408. The standard 123456789 test vector produces 0x906e. Valid responses were received from the physical device with matching CRC values.

## 3. Diagnostic Response Inventory

| Query | Payload bytes | Result |
| --- | ---: | --- |
| VERNO | 55 | Valid response |
| CM_STATE | 48 | Partial layout |
| GSM_STATE | 32 | Valid response |
| WCDMA_STATE | 23 | Valid response |

## 4. Observations

The VERNO response contains compilation and release date fields corresponding to August 12, 2016 and September 3, 2014. These are reported fields, not independently verified firmware release dates.

The CM_STATE response exceeds the 44-byte reference layout by four bytes. Their meaning remains unresolved. The parser explicitly reports PARTIAL_LAYOUT.

The CM_STATE and GSM_STATE responses returned consistent call state, operating mode and system mode values of 0, 5 and 5 respectively.

The WCDMA response returned Layer 1 state 8. The corrected reference mapping identifies this value as PCH_SLEEP. Firmware-specific semantics remain independently unverified.

## 5. Offline ELF Analysis

| Library | Bytes | Exports | Imports |
| --- | ---: | ---: | ---: |
| libqmi.so | 165476 | 212 | 59 |
| libqmi_cci.so | 38500 | 40 | 67 |
| libqmi_client_qmux.so | 46348 | 37 | 62 |
| libqmi_encdec.so | 22012 | 20 | 19 |
| libqmiservices.so | 72128 | 50 | 11 |
| Total | 344464 | 359 | 218 |

All five files were identified as ARM, ELF32, little-endian binaries. The updated auditor reproduced the original inventory exactly, including hashes, symbols, addresses, sizes and dependencies.

## 6. NAS Service Object

The NAS service object and its accessor were identified in libqmiservices.so. Preliminary static analysis identified 77 request entries, 77 response entries and 22 indication entries. These are static inventory observations, not proof of live modem support. The original extraction procedure has not yet been made fully reproducible. The detailed inventory is therefore excluded from this release.

## 7. Hardware Regression

The publication versions of all three diagnostic tools successfully communicated with the physical device through the direct PyUSB/libusb backend. An earlier access failure was resolved by stopping the ADB server and reconnecting the device. The exact underlying cause remains unverified.

## 8. Limitations

- Single-device experimental validation.
- Incomplete firmware-specific field semantics.
- Four unresolved CM_STATE bytes.
- Incomplete USB error-path test coverage.
- Incomplete NAS IDL extraction reproducibility.
- No raw RF sampling or spectrum analysis.
- No claim of a complete modem protocol implementation.

## 9. Research Ethics and Privacy

Only authorized hardware was examined. Subscriber identifiers, cell identifiers, proprietary binaries, firmware images and raw diagnostic logs are excluded from publication.

## 10. References

See THIRD_PARTY_NOTICES.md for protocol references and software dependencies.

## Conclusion

The experiments demonstrate functional read-only diagnostic communication with the tested Nexus 5 and reproducible offline analysis of five QMI-related ELF libraries. Further research is required to establish the meaning of unresolved fields and reproduce the preliminary NAS IDL inventory.

Copyright 2026 Gremlin Labs.
