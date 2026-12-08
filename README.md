# Hammerhead Research

**Gremlin Labs | Experimental Release v0.1.1**

Independent research into the LG Nexus 5 (hammerhead) modem diagnostic interface and Qualcomm QMI architecture.

## Research Scope

- Read-only modem diagnostic queries.
- DIAG packet framing, escaping and CRC validation.
- GSM and WCDMA state response analysis.
- Offline ELF and QMI library inventory.

## Tools

| Tool | Purpose |
| --- | --- |
| gremlin_diag_explorer.py | Version and CM state queries |
| gremlin_gsm_probe.py | GSM diagnostic state parser |
| gremlin_wcdma_probe.py | WCDMA Layer 1 state parser |
| gremlin_qmi_elf_auditor.py | Offline ELF symbol and dependency inventory |

## Tested Environment

- Windows 11, AMD64
- Python 3.12.10
- PyUSB 1.3.1
- pyelftools 0.33
- libusb 1.0.30.12037
- Nexus 5 USB VID:PID 1004:61f1
- DIAG interface 2, endpoints 0x02 and 0x83

## Installation

Install the Python dependencies:

    python -m pip install -r requirements.txt

Install a compatible libusb library separately. On Windows, a compatible USB driver is required for the DIAG interface.

If automatic backend discovery fails, set the GREMLIN_LIBUSB_DLL environment variable to the absolute path of your libusb DLL.

## Offline Self-Tests

    python gremlin_diag_explorer.py --self-test
    python gremlin_gsm_probe.py --self-test
    python gremlin_wcdma_probe.py --self-test

Do not use Python optimization mode for self-tests.

## Hardware Usage

Running a diagnostic tool without arguments sends its predefined queries to a matching device. Use only on hardware you own or are authorized to examine.

For offline ELF analysis, place your lawfully obtained shared libraries in the local qmi directory and run:

    python gremlin_qmi_elf_auditor.py

## Validation Results

| Experiment | Result |
| --- | --- |
| DIAG version query | OK, CRC PASS |
| CM state query | PARTIAL_LAYOUT, CRC PASS |
| GSM state query | OK, CRC PASS |
| WCDMA state query | OK, CRC PASS |
| ELF inventory regression | Exact match, five libraries |

## Troubleshooting

If USB access is denied, close the ADB server and reconnect the device. This restored access in our test environment, although the precise cause was not independently established.

## Known Limitations

- Validated on a single handset and firmware environment.
- CM state response contains four additional unresolved bytes.
- WCDMA state names follow reference definitions; firmware-specific semantics remain unverified.
- A PARTIAL_LAYOUT result intentionally produces a nonzero exit code.
- Complete USB failure-path coverage has not been established.
- This project is not an SDR, spectrum analyzer or cellular interception tool.

## Privacy

GSM and WCDMA outputs exclude subscriber and cell identifiers. DIAG Explorer retains raw response bytes locally. Review all logs before sharing them.

Proprietary firmware, vendor libraries, device backups and raw diagnostic logs are not distributed.

## Licensing

See LICENSE.md and THIRD_PARTY_NOTICES.md.

## Disclaimer

Experimental research software, provided without warranty.

Gremlin Labs is an independent research project and is not affiliated with LG, Google or Qualcomm.

**Curiosity. Reverse engineering. Electronic archaeology.**
