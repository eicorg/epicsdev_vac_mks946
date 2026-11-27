# epicsdev-server

A reusable template for creating EPICS PVAccess instrument servers with [`epicsdev`](https://github.com/eicorg/epicsdev).

The template provides the framework conventions and starting files needed to turn an instrument programming manual or vendor Python API into a PVAccess server. It also includes a starting point for a Phoebus operator-interface display.

## Repository contents

- `assets/server_template.py` — server skeleton with argument parsing, PV initialization, polling, periodic updates, lifecycle callbacks, and the main server loop.
- `assets/generate_opi.py` — Phoebus `.bob` display generator skeleton.
- `references/epicsdev-api.md` — verified `epicsdev` conventions for server implementations.
- `references/device-patters.md` — communication and device implementation patterns.
- `pyproject.toml` — Python package template; update the project metadata, dependencies, and entry point for the target instrument.

## Requirements

- Python 3.11 or newer
- `epicsdev`
- The vendor communication library or hardware API required by the target instrument
- Optional: [Phoebus](https://controlssoftware.sns.ornl.gov/phoebus/) and `phoebusgen` for operator displays

## Starting a new instrument server

1. Choose the instrument manufacturer, model, communication interface, supported firmware, and PV prefix.
2. Read the target instrument's programming manual or vendor API documentation.
3. Copy `assets/server_template.py` into the new package and rename it appropriately.
4. Implement `myPVDefs()` with the device PV names, descriptions, types, units, limits, choices, features, and setter functions.
5. Implement `poll()` for hardware reads and `periodic_update()` for derived or infrequently updated values.
6. Add device-specific command-line options and initialize the communication interface in the server entry point.
7. Adapt `assets/generate_opi.py` to present the instrument controls and readbacks.
8. Update `pyproject.toml` with the real package name, dependencies, version, description, and console script.

Do not invent commands or values that are not established by the instrument documentation or verified vendor API.

## Server conventions

The server is organized around a few predictable elements:

- `myPVDefs()` declares PVs and their initial values and attributes.
- `poll()` performs normal device reads and publishes readbacks.
- `periodic_update()` handles slower or derived updates.
- `serverStateChanged()` handles `Start`, `Stop`, and `Exit` lifecycle requests.
- `init_epicsdev()` initializes PVAccess publishing, autosave, put logging, and framework services.
- `server = edev.Server(...)` starts the PVAccess provider.

Common command-line options include:

- `-a, --autosave` — configure or enable autosave
- `-c, --recall` — disable restoration from the autosave cache
- `-i, --instance` — select the device instance number
- `-p, --putlogPV` — set the PV used to log put operations
- `-v, --verbose` — increase server verbosity
- a positional `device` argument — set the PV prefix

The template combines the positional device name and instance into a prefix such as `template:0:`.

## PV definitions

A PV definition follows the compact `epicsdev` form:

```python
['Temperature', 'Measured temperature', 20.0, {
    'units': 'degC',
    'limitLow': -50.0,
    'limitHigh': 150.0,
    'setter': set_temperature,
}]
```

Document each supported parameter before implementation, including:

- PV name and description
- type and units
- read/write access
- initial value
- limits or choices
- setter or getter implementation
- device command or vendor API call
- relevant manual section

## Communication guidance

- Use explicit connection and operation timeouts.
- Serialize access if the device or library is not thread-safe.
- Avoid blocking the server loop indefinitely.
- Handle disconnected devices and invalid or incomplete responses.
- Expose communication failures through the established server status and alarm mechanisms.
- Keep requested values separate from device readbacks when the instrument needs settling or confirmation.
- Provide a simulated or mocked communication mode for development, and never represent simulated readings as live instrument data.

## Running a generated server

After packaging the generated server and installing it in a Python environment, run it through the package's console-script entry point:

```bash
uv sync
uv run <instrument-server-command>
```

For example, the template package currently names its sample entry point `epicsdev-cdaq`. Replace that metadata and command with the target instrument package.

Inspect server PVs with a PVAccess client such as `pvget` and `pvput`. The generated prefix is selected with:

```text
<device><instance>:
```

For example: `template:0:`.

## Generating a Phoebus display

Install `phoebusgen`, then adapt and run the display generator:

```bash
uv run python assets/generate_opi.py
```

By default, the sample script writes `template0.bob` and uses the PV prefix `pva://template:0:`. Pass a custom prefix if needed:

```bash
uv run python assets/generate_opi.py pva://instrument:0:
```

## Validation

Before submitting or deploying a server:

- Validate startup and command-line argument handling.
- Verify representative PV gets and puts.
- Check PV types, units, limits, choices, and read/write behavior.
- Test invalid puts and communication failure handling.
- Exercise Start, Stop, and Exit lifecycle requests.
- Verify autosave and put logging behavior.
- Run startup and representative PV checks with simulation if hardware is unavailable.
- Report clearly which functions have been verified with hardware and which remain untested.

## License

See [LICENSE](LICENSE).

