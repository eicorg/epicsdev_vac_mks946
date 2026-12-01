# MKS 946 PV map

Source: `misc/kjlc-mks_946_controller-manual.pdf`, Revision E, 2014-02-14.
Protocol reference: manual sections 8.6–8.18 (serial communication commands).

| PV | Type/access | Units/choices | MKS 946 command | Manual reference |
|---|---|---|---|---|
| `Pressure1`–`Pressure6` | double read | pressure unit | `PRn?` / query format | Section 8.7 |
| `PressureAll` | double array read | pressure unit | six `PRn?` queries | Section 8.7 |
| `PressureUnit` | enum read/write | Torr, MBAR, PASCAL, Micron | `U?`, `U!<unit>` | Section 8.18 |
| `Relay1Setpoint`–`Relay12Setpoint` | double read/write | controller pressure unit | `SPm?`, `SPm!<value>` | Section 8.8 |
| `Relay1Hysteresis`–`Relay12Hysteresis` | double read/write | controller pressure unit | `SHm?`, `SHm!<value>` | Section 8.8 |
| `Relay1Direction`–`Relay12Direction` | enum read/write | ABOVE, BELOW | `SDm?`, `SDm!<direction>` | Section 8.8 |
| `Relay1Enable`–`Relay12Enable` | enum read/write | CLEAR, ENABLE, SET | `ENm?`, `ENm!<value>` | Section 8.8 |
| `Relay1Status`–`Relay12Status` | enum read | CLEAR, SET | `SSm?` | Section 8.8 |
| `ValveMode` | enum read/write | Open, Close, Manual, Auto, Preset | `VMD?`, `VMD!<mode>` | Section 8.14 |
| `ValveSetpoint` | double read/write | percent | `VSP?`, `VSP!<value>` | Section 8.14 |
| `ValvePosition` | double read | percent | `VPOS` | Section 8.14 |
| `InstrumentModel` | string read | module summary | `MT` | Section 8.18 |
| `instrCmdS` / `instrCmdR` | string read/write | raw command/reply | supplied command | Sections 8.6–8.18 |

## Hardware assumptions

- Controller address defaults to 253, as specified by the manual.
- RS485 write delay and controller command availability must be verified on the instrument.
- `PressureUnit` and relay setpoints have controller-wide implications; hardware verification is required before deployment.
- Firmware version is not currently queried because no model-independent firmware command is established in the core command map.

## Transport assumptions

- Default resource: `TCPIP::mds-911c-term1::2110::SOCKET`
- Transport: PyVISA with the `pyvisa-py` backend
- Override with `--resource` or provide a different VISA resource string.
- Controller address defaults to 253.
- The manual's 8-bit/no-parity/1-stop-bit settings are handled by the serial bridge, not by this TCP socket client.
- Hardware verification is required for the TCP terminal server's line termination behavior.
