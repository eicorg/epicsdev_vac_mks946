"""EPICS PVAccess server for MKS 946 vacuum gauge controllers."""
# pylint: disable=invalid-name,broad-exception-caught

__version__ = "0.1.0 2026-11-27"

import argparse
import re
import threading
from dataclasses import dataclass

import pyvisa

from epicsdev import epicsdev as edev


DEVICE = "vac_mks946"
DEFAULT_RESOURCE = "TCPIP::mds-911c-term1::2110::SOCKET"
DEFAULT_ADDRESS = 253


def address_number(value: str) -> int:
    """Parse an MKS 946 address as an integer from 1 through 253."""
    try:
        address = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("address must be an integer") from exc
    if not 1 <= address <= 253:
        raise argparse.ArgumentTypeError("address must be between 1 and 253")
    return address


@dataclass(slots=True)
class C_:
    pargs: argparse.Namespace | None = None
    visa: pyvisa.resources.MessageBasedResource | None = None
    lock: threading.Lock = threading.Lock()
    connected: bool = False
    PvDefs: list | None = None

def _handle_error(context: str, exc: Exception) -> None:
    message = f"{context}: {exc}"
    edev.printe(message)
    C_.connected = False
    if C_.pargs is not None:
        edev.publish("Communication", "FAULT", ifChanged=True)


def _open_visa() -> None:
    if C_.pargs is None:
        raise RuntimeError("Server is not initialized")
    if C_.pargs.simulation:
        C_.connected = True
        edev.printi("Running in simulation mode; no hardware communication")
        return

    resource_manager = pyvisa.ResourceManager("@py")
    C_.visa = resource_manager.open_resource(C_.pargs.resource)
    C_.visa.timeout = C_.pargs.timeout * 1000
    C_.visa.write_termination = ""
    C_.visa.read_termination = "\n"
    C_.visa.send_end = True
    C_.connected = True
    edev.printi(f"Connected to MKS 946 at {C_.pargs.resource}")


def _parse_response(reply: str) -> str:
    reply = reply.strip()
    match = re.fullmatch(r"@([0-9]{3})(ACK|NAK)(.*);FF", reply, re.IGNORECASE)
    if not match:
        raise RuntimeError(f"Malformed MKS 946 reply: {reply!r}")
    address, status, payload = match.groups()
    if int(address) not in (C_.pargs.address, 254):
        raise RuntimeError(f"Unexpected address {address} in reply {reply!r}")
    if status.upper() == "NAK":
        raise RuntimeError(f"Controller NAK: {payload}")
    return payload


def _send(command: str) -> str:
    if C_.pargs is None:
        raise RuntimeError("Server is not initialized")
    if C_.pargs.simulation:
        return _simulate(command)
    if C_.visa is None:
        _open_visa()

    wire = f"@{C_.pargs.address:03d}{command};FF"
    edev.printv(f"MKS 946 TX: {wire}")
    with C_.lock:
        C_.visa.write(wire)
        reply = C_.visa.read()
    if not reply:
        raise TimeoutError(f"No reply for command {command}")
    edev.printv(f"MKS 946 RX: {reply.strip()}")
    payload = _parse_response(reply)
    C_.connected = True
    edev.publish("Communication", "OK", ifChanged=True)
    return payload


def _simulate(command: str) -> str:
    if re.fullmatch(r"PR[1-6]\?", command):
        channel = int(command[2])
        return f"{1.0e-6 * channel:.3E}"
    if re.fullmatch(r"PRZ\?", command):
        return " ".join(f"{n:.3E}" for n in range(1, 7))
    if re.fullmatch(r"SP(?:[1-9]|1[0-2])\?", command):
        return "1.000E-3"
    if re.fullmatch(r"SH(?:[1-9]|1[0-2])\?", command):
        return "1.000E-4"
    if re.fullmatch(r"SD(?:[1-9]|1[0-2])\?", command):
        return "ABOVE"
    if re.fullmatch(r"SS(?:[1-9]|1[0-2])\?", command):
        return "CLEAR"
    if re.fullmatch(r"EN(?:[1-9]|1[0-2])\?", command):
        return "CLEAR"
    if command == "U?":
        return "Torr"
    if command == "MT":
        return "T1,T2,T3,T4"
    if command == "VMD?":
        return "MANUAL"
    if command == "VPOS":
        return "0.000E+0"
    if command == "VSP?":
        return "0.000E+0"
    if command.startswith("U!"):
        return command[2:]
    if command.startswith("SP") or command.startswith("SH"):
        return command.split("!", 1)[1] if "!" in command else "1.000E-3"
    if "!" in command:
        return command.split("!", 1)[1]
    if command.endswith("?"):
        return "1.000E-3"
    return "OK"


def _parse_float(payload: str) -> float:
    value = payload.strip().upper()
    if value in {"OFF", "RP_OFF", "WAIT", "LOWEMIS", "CTRL_OFF", "PROT_OFF", "MISCONN", "NO_GAUGE"}:
        return 0.0
    if value in {"LO<E", "ATM"}:
        return 0.0
    return float(value)


def set_pressure_unit(value, *_):
    try:
        unit = str(value).strip().upper()
        aliases = {"MBAR": "MBAR", "TORR": "Torr", "PASCAL": "PASCAL", "MICRON": "Micron"}
        if unit not in aliases:
            raise ValueError("Unit must be Torr, MBAR, PASCAL, or Micron")
        _send(f"U!{aliases[unit]}")
        edev.publish("PressureUnit", aliases[unit], ifChanged=True)
    except Exception as exc:
        _handle_error("set PressureUnit", exc)


def set_relay_setpoint(relay: int, value, *_):
    try:
        number = float(value)
        if number < 0:
            raise ValueError("Relay setpoint must be non-negative")
        payload = _send(f"SP{relay}!{number:.6E}")
        edev.publish(f"Relay{relay}Setpoint", _parse_float(payload), ifChanged=True)
    except Exception as exc:
        _handle_error(f"set Relay{relay}Setpoint", exc)


def set_relay_hysteresis(relay: int, value, *_):
    try:
        number = float(value)
        if number < 0:
            raise ValueError("Relay hysteresis must be non-negative")
        payload = _send(f"SH{relay}!{number:.6E}")
        edev.publish(f"Relay{relay}Hysteresis", _parse_float(payload), ifChanged=True)
    except Exception as exc:
        _handle_error(f"set Relay{relay}Hysteresis", exc)


def set_relay_direction(relay: int, value, *_):
    try:
        direction = str(value).strip().upper()
        if direction not in {"ABOVE", "BELOW"}:
            raise ValueError("Relay direction must be ABOVE or BELOW")
        payload = _send(f"SD{relay}!{direction}")
        edev.publish(f"Relay{relay}Direction", payload.upper(), ifChanged=True)
    except Exception as exc:
        _handle_error(f"set Relay{relay}Direction", exc)


def set_relay_enable(relay: int, value, *_):
    try:
        selection = str(value).strip().upper()
        aliases = {"CLEAR": "CLEAR", "ENABLE": "ENABLE", "SET": "SET"}
        if selection not in aliases:
            raise ValueError("Relay enable must be CLEAR, ENABLE, or SET")
        payload = _send(f"EN{relay}!{aliases[selection]}")
        edev.publish(f"Relay{relay}Enable", payload.upper(), ifChanged=True)
    except Exception as exc:
        _handle_error(f"set Relay{relay}Enable", exc)


def set_valve_mode(value, *_):
    try:
        mode = str(value).strip().upper()
        aliases = {"OPEN": "Open", "CLOSE": "Close", "MANUAL": "Manual", "AUTO": "Auto", "PRESET": "Preset"}
        if mode not in aliases:
            raise ValueError("Valve mode must be Open, Close, Manual, Auto, or Preset")
        payload = _send(f"VMD!{aliases[mode]}")
        edev.publish("ValveMode", payload.upper(), ifChanged=True)
    except Exception as exc:
        _handle_error("set ValveMode", exc)


def set_valve_position(value, *_):
    try:
        position = float(value)
        if not 0.0 <= position <= 100.0:
            raise ValueError("Valve position must be from 0 to 100 percent")
        payload = _send(f"VSP!{position:.6E}")
        edev.publish("ValveSetpoint", _parse_float(payload), ifChanged=True)
    except Exception as exc:
        _handle_error("set ValveSetpoint", exc)


def set_custom_command(command, *_):
    try:
        text = str(command).strip()
        if not text:
            return
        edev.publish("instrCmdR", _send(text), ifChanged=True)
    except Exception as exc:
        _handle_error("custom MKS 946 command", exc)


def myPVDefs():
    F, T, U, LL, LH, SET = "features", "type", "units", "limitLow", "limitHigh", "setter"
    pv_defs = [
        ["dateTime", "Server local date/time", "N/A"],
        ["resource", "PyVISA TCPIP resource", C_.pargs.resource],
        ["address", "MKS 946 RS232/485 address", C_.pargs.address, {T: "u16", LL: 1, LH: 253}],
        ["PressureUnit", "Pressure unit", ["Torr", "MBAR", "PASCAL", "Micron"], {F: "WD", SET: set_pressure_unit}],
        ["Communication", "Instrument communication state", ["OK", "FAULT"]],
        ["InstrumentModel", "946 sensor module summary", "MKS 946"],
        ["InstrumentVersion", "Controller firmware version", "N/A"],
        ["instrCmdS", "Execute an MKS 946 VISA command", "PRZ", {F: "W", SET: set_custom_command}],
        ["instrCmdR", "Reply to custom MKS 946 command", ""],
        ["ValveMode", "Pressure valve control mode", ["OPEN", "CLOSE", "MANUAL", "AUTO", "PRESET"], {F: "WD", SET: set_valve_mode}],
        ["ValveSetpoint", "Valve position setpoint", 0.0, {F: "W", U: "%", LL: 0.0, LH: 100.0, SET: set_valve_position}],
        ["ValvePosition", "Valve current position", 0.0, {F: "R", U: "%"}],
    ]
    for channel in range(1, 7):
        pv_defs.append([f"Pressure{channel}", f"Pressure reading on channel {channel}", 0.0, {F: "R", U: "Pressure"}])
    pv_defs.append(["PressureAll", "Pressure readings on channels 1 through 6", [0.0] * 6, {F: "R"}])
    for relay in range(1, 13):
        pv_defs.extend([
            [f"Relay{relay}Setpoint", f"Relay {relay} pressure setpoint", 0.0, {F: "W", SET: lambda value, pv, r=relay: set_relay_setpoint(r, value, pv)}],
            [f"Relay{relay}Hysteresis", f"Relay {relay} hysteresis", 0.0, {F: "W", SET: lambda value, pv, r=relay: set_relay_hysteresis(r, value, pv)}],
            [f"Relay{relay}Direction", f"Relay {relay} direction", ["ABOVE", "BELOW"], {F: "WD", SET: lambda value, pv, r=relay: set_relay_direction(r, value, pv)}],
            [f"Relay{relay}Enable", f"Relay {relay} enable status", ["CLEAR", "ENABLE", "SET"], {F: "WD", SET: lambda value, pv, r=relay: set_relay_enable(r, value, pv)}],
            [f"Relay{relay}Status", f"Relay {relay} activation status", ["CLEAR", "SET"]],
        ])
    return pv_defs


def poll():
    if C_.pargs is None:
        return
    pressures = []
    try:
        for channel in range(1, 7):
            payload = _send(f"PR{channel}?")
            pressure = _parse_float(payload)
            edev.publish(f"Pressure{channel}", pressure, ifChanged=True)
            pressures.append(pressure)
        edev.publish("PressureAll", pressures, ifChanged=False)

        payload = _send("VMD?")
        edev.publish("ValveMode", payload.upper(), ifChanged=True)
        edev.publish("ValvePosition", _parse_float(_send("VPOS")), ifChanged=True)

        for relay in range(1, 13):
            setpoint = _parse_float(_send(f"SP{relay}?"))
            hysteresis = _parse_float(_send(f"SH{relay}?"))
            direction = _send(f"SD{relay}?").strip().upper()
            enable = _send(f"EN{relay}?" ).strip().upper()
            status = _send(f"SS{relay}?" ).strip().upper()
            edev.publish(f"Relay{relay}Setpoint", setpoint, ifChanged=True)
            edev.publish(f"Relay{relay}Hysteresis", hysteresis, ifChanged=True)
            edev.publish(f"Relay{relay}Direction", direction, ifChanged=True)
            edev.publish(f"Relay{relay}Enable", enable, ifChanged=True)
            edev.publish(f"Relay{relay}Status", status, ifChanged=True)
    except Exception as exc:
        _handle_error("poll MKS 946", exc)


def periodic_update():
    try:
        unit = _send("U?").strip()
        unit_map = {"TORR": "Torr", "MBAR": "MBAR", "PASCAL": "PASCAL", "MICRON": "Micron"}
        edev.publish("PressureUnit", unit_map.get(unit.upper(), unit), ifChanged=True)
        modules = _send("MT")
        edev.publish("InstrumentModel", f"MKS 946: {modules.strip()}", ifChanged=True)
    except Exception as exc:
        _handle_error("periodic MKS 946 update", exc)


def serverStateChanged(new_state: str):
    if new_state == "Start":
        edev.printi("MKS 946 server start requested")
        try:
            _open_visa()
        except Exception as exc:
            _handle_error("connecting to MKS 946", exc)
    elif new_state == "Stop":
        edev.printi("MKS 946 server stop requested")
    elif new_state == "Exit":
        edev.printi("MKS 946 server exit requested")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog=f"{__version__}, epicsdev:{edev.__version__}",
    )
    parser.add_argument("-a", "--autosave", nargs="?", const="", default="", help="Autosave control")
    parser.add_argument("-c", "--recall", action="store_false", help="Disable restoring autosave values")
    parser.add_argument("-i", "--instance", default="0", help="Device instance")
    parser.add_argument("-p", "--putlogPV", nargs="?", const="putlog:dump", default="putlog:dump", help="PV used for put logging")
    parser.add_argument("-v", "--verbose", action="count", default=0, help="Increase verbosity")
    parser.add_argument("--resource", default=DEFAULT_RESOURCE, help="TCPIP SOCKET resource")
    parser.add_argument("--address", type=address_number, default=DEFAULT_ADDRESS, help="MKS 946 controller address (1–253)")
    parser.add_argument("--timeout", type=float, default=2.0, help="VISA operation timeout in seconds")
    parser.add_argument("--simulation", action="store_true", help="Run with simulated readings without hardware")
    parser.add_argument("device", nargs="?", default="vac_mks946:", help="PV prefix before the instance")
    args = parser.parse_args()
    args.prefix = f"{args.device}{args.instance}:"
    return args


def main() -> None:
    C_.pargs = _parse_args()
    C_.PvDefs = myPVDefs()

    providers = edev.init_epicsdev(
        C_.pargs.prefix,
        C_.PvDefs,
        C_.pargs.verbose,
        serverStateChanged,
        None,
        C_.pargs.autosave,
        C_.pargs.recall,
        C_.pargs.putlogPV,
    )
    edev.publish("VERSION", __version__)
    edev.set_server("Start")
    server = edev.Server(providers=[providers])
    edev.printi(f"Server for {C_.pargs.prefix} started")

    try:
        while True:
            state = edev.serverState()
            if state.startswith("Exit"):
                break
            if not state.startswith("Stop"):
                poll()
            if not edev.sleep():
                periodic_update()
    except KeyboardInterrupt:
        edev.set_server("Exit")
    finally:
        if C_.visa is not None:
            C_.visa.close()
    edev.printi("Server exited")


if __name__ == "__main__":
    main()
