"""USB MODE: read the ESP32 through the USB cable - no Wi-Fi, no phone, no firewall, no device key.

server.py starts this automatically. It looks for an ESP32 on the USB/COM ports, says "FARMAIR_USB" to it,
and stores every "FARMAIR_JSON {...}" line the ESP32 prints in the database (with date + time).

Run it alone (without the dashboard) with:  python usb_bridge.py
Needs the 'pyserial' package (1_SETUP_FIRST_TIME.bat installs it).
IMPORTANT: only ONE program can use the COM port. Close the Arduino Serial Monitor while this runs,
and close the black server window before you upload new code to the ESP32.
"""
import json
import time

import database

try:
    import serial
    from serial.tools import list_ports
except ImportError:          # pyserial not installed
    serial = None

# Chips used on ESP32 boards: CP210x (Silicon Labs), CH340/CH9102 (WCH), FTDI, Espressif native USB
KNOWN_VIDS = {0x10C4, 0x1A86, 0x0403, 0x303A}
KNOWN_NAMES = ("CP210", "CH340", "CH910", "USB-SERIAL", "USB SERIAL", "UART", "ESP32")

STATE = {"available": serial is not None, "status": "starting", "port": None, "readings": 0,
         "last_reading": None, "message": ""}


def _set(status, message, port=None):
    STATE.update(status=status, message=message, port=port)


def candidate_ports():
    found = []
    for p in list_ports.comports():
        name = f"{p.description or ''} {p.manufacturer or ''}".upper()
        if p.vid in KNOWN_VIDS or any(k in name for k in KNOWN_NAMES):
            found.append(p.device)
    return found


def handle_line(line, validate, ser, log):
    """One line from the ESP32. Returns True if it was a reading."""
    if not line.startswith("FARMAIR_JSON "):
        if "Farm Air Monitor starting" in line:          # ESP32 restarted -> ask for USB mode again
            ser.write(b"FARMAIR_USB\n")
        return False
    try:
        reading = validate(json.loads(line[len("FARMAIR_JSON "):]))
    except ValueError as exc:
        log(f"   USB: ignored a bad reading ({exc})")
        return False
    reading["ip"] = None
    saved = database.save_reading(reading)
    STATE["readings"] += 1
    STATE["last_reading"] = saved["recorded_at"]
    try:
        ser.write(f"FARMAIR_STATUS {saved['status']}\n".encode())   # ESP32 switches its LEDs
    except Exception:  # noqa: BLE001 - LEDs are optional
        pass
    log(f"[{saved['recorded_at']}] USB {saved['device_id']}: T={saved['temperature_c']}C H={saved['humidity_pct']}% "
        f"CO={saved['co_raw']} GAS={saved['gas_raw']} -> {saved['status']}")
    return True


def open_port(device):
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = device, 115200, 0.5
    ser.dtr = False          # keep EN and BOOT released -> opening the port does not reset
    ser.rts = False          # the ESP32 into download mode
    ser.open()
    return ser


def use_port(ser, validate, log, handshake_seconds=45):
    """Handshake + read loop on an open port. Returns when the ESP32 disappears or is not ours."""
    device = ser.port
    deadline, last_ping, ok = time.time() + handshake_seconds, 0.0, False
    _set("searching", f"talking to {device} ...", device)
    while time.time() < deadline:
        if time.time() - last_ping > 2:
            ser.write(b"FARMAIR_USB\n")
            last_ping = time.time()
        line = ser.readline().decode("utf-8", "replace").strip()
        if line.startswith("FARMAIR_USB_OK") or line.startswith("FARMAIR_JSON"):
            ok = True
            handle_line(line, validate, ser, log)
            break
    if not ok:
        _set("no_firmware", f"{device} answered but is not running farm_air_monitor.ino (upload it)", device)
        return
    _set("connected", f"ESP32 connected by USB on {device}", device)
    log(f"   USB mode: ESP32 connected on {device} - readings come through the cable")
    last_data = time.time()
    while True:
        line = ser.readline().decode("utf-8", "replace").strip()
        if line and handle_line(line, validate, ser, log):
            last_data = time.time()
        elif time.time() - last_data > 15:          # quiet for a while -> remind it (it may have restarted)
            ser.write(b"FARMAIR_USB\n")
            if time.time() - last_data > 60:
                _set("lost", f"no data from {device} for 60 s", device)
                return


def run(validate, log=print):
    """Forever: find an ESP32 on USB, read it, and start again if it is unplugged."""
    if serial is None:
        _set("unavailable", "pyserial is not installed (run 1_SETUP_FIRST_TIME.bat, or: py -m pip install pyserial)")
        return
    busy_reported = set()
    while True:
        ports = candidate_ports()
        if not ports:
            _set("waiting", "no ESP32 on USB - plug the ESP32 into this laptop")
        for device in ports:
            try:
                ser = open_port(device)
            except (serial.SerialException, OSError):
                _set("busy", f"{device} is busy: close the Arduino IDE Serial Monitor (only one program can use it)", device)
                if device not in busy_reported:
                    log(f"   USB: {device} is busy - close the Arduino Serial Monitor")
                    busy_reported.add(device)
                continue
            busy_reported.discard(device)
            try:
                use_port(ser, validate, log)
            except (serial.SerialException, OSError):
                _set("waiting", f"{device} was unplugged")
                log(f"   USB: {device} disconnected")
            except Exception as exc:  # noqa: BLE001 - keep USB mode alive whatever happens
                _set("waiting", f"{device}: {type(exc).__name__}: {exc} - retrying")
                log(f"   USB: unexpected problem on {device}: {type(exc).__name__}: {exc} - retrying in 3 s")
            finally:
                try:
                    ser.close()
                except Exception:  # noqa: BLE001
                    pass
        time.sleep(3)


if __name__ == "__main__":
    import server        # same checks as Wi-Fi readings
    database.init_db()
    print("USB bridge: looking for the ESP32 on the USB ports (Ctrl+C to stop)...", flush=True)
    try:
        run(server.validate_reading, lambda m: print(m, flush=True))
    except KeyboardInterrupt:
        pass
    print(STATE["message"])
