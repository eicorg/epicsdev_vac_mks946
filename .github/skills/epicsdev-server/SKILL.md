---
name: epicsdev-server
description: >-
  Create or extend EPICS PVAccess instrument servers using the
  epicsdev Python framework. Use when implementing device support
  from a manufacturer programming manual or vendor Python API,
  mapping device parameters to PVs, or generating a Phoebus display.
---

# Inputs

Identify:
- Instrument manufacturer, model, and supported firmware.
- Programming manual and communication interface.
- Python package name and PV prefix.
- Required functions and available test hardware.

Read the target repository before making changes.

# Framework conventions

Read references/epicsdev-api.md and assets/server_template.py.
Use the epicsdev version declared by the target project.
Verify unfamiliar APIs against the installed package or source.
Use epicsdev facilities for lifecycle, periodic updates,
autosave, status, and logging where provided.

Read references/device-patterns.md and select only the patterns
appropriate to this instrument and communication interface.

# Implementation procedure

1. Read the programming manual or vendor API documentation.
   Record the document version and relevant sections.

2. Create docs/pv-map.md describing each supported parameter:
   PV name, description, type, units, read/write access,
   limits or choices, device command/API call, and manual reference.
   Mark unresolved details explicitly. Do not invent commands.

3. Build the package from assets/server_template.py.
   Follow the existing repository's packaging and CLI conventions.

4. Implement device communication with explicit timeouts.
   Serialize access where the device or library requires it.
   Handle disconnects, invalid responses, and reconnection.
   Avoid blocking the server's update mechanism indefinitely.

5. Implement PVs using verified epicsdev conventions.
   Validate puts and distinguish requested values from device
   readbacks when the instrument requires that distinction.
   Expose communication failures through the established status
   and alarm mechanisms.

6. Add simulation or mocked communication for development
   without hardware. Never report simulated readings as live data.

7. Generate the Phoebus display using assets/generate_opi.py,
   adapting the established layout to the instrument.

8. Document installation, connection settings, launch commands,
   supported functions, and known limitations.

# Validation

Run the project's existing checks.
Verify command formatting, response parsing, PV mapping,
invalid puts, and communication failure handling.

Verify server startup and representative PV gets and puts
using simulation when hardware is unavailable.

Report separately:
- Checks completed without hardware.
- Checks completed on the instrument.
- Functions still awaiting hardware verification.

