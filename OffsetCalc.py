import tkinter as tk
from tkinter import ttk, messagebox
import serial
import serial.tools.list_ports
import threading
import time
import re

printer = None
BAUDRATE = 250000
SERIAL_TIMEOUT = 1.0

# Standardwerte (im Fenster änderbar)
BED_SIZE_X = 220.0
BED_SIZE_Y = 220.0
BLTOUCH_OFFSET_X = 0.0
BLTOUCH_OFFSET_Y = -25.0
BED_TEMP = 60.0
NOZZLE_TEMP = 200.0
HEAT_SOAK_SEC = 180
BED_MARGIN = 5.0
SAFE_LIFT = 2.0
FEED_Z = 300
FEED_XY = 4000

z_probe = None
z_paper = None
relative_mode = False
cfg = None


def log(text):
    line = str(text) + "\n"

    def insert():
        output.insert(tk.END, line)
        output.see(tk.END)

    # Tkinter darf nur im Hauptthread beschrieben werden
    if threading.current_thread() is threading.main_thread():
        insert()
    else:
        root.after(0, insert)


def set_widgets_state(widgets, state):
    def apply():
        for widget in widgets:
            widget.config(state=state)

    if threading.current_thread() is threading.main_thread():
        apply()
    else:
        root.after(0, apply)


def get_ports():
    return [port.device for port in serial.tools.list_ports.comports()]


def refresh_ports():
    ports = get_ports()
    port_combo["values"] = ports
    if ports:
        port_combo.current(0)


def connect_printer():
    global printer
    port = port_combo.get()

    if not port:
        messagebox.showerror("Fehler", "Bitte einen COM-Port auswählen.")
        return

    try:
        if printer is not None and printer.is_open:
            printer.close()

        printer = serial.Serial(port, BAUDRATE, timeout=SERIAL_TIMEOUT)
        time.sleep(3)

        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and printer.in_waiting:
            line = printer.readline().decode(errors="ignore").strip()
            if line:
                log(line)

        log("")
        log("====================================")
        log(f"Verbunden mit {port}")
        log(f"Baudrate: {BAUDRATE}")
        log("====================================")
        log("")
        set_widgets_state([btn_start], "normal")

    except Exception as e:
        messagebox.showerror("Verbindungsfehler", str(e))


def send_gcode(command, wait_ok=True, timeout=15):
    """Sendet Gcode und wartet maximal 'timeout' Sekunden auf ein 'ok'."""
    if printer is None:
        log("Keine Verbindung zum Drucker.")
        return []

    log(f">>> {command}")
    responses = []

    try:
        printer.reset_input_buffer()
        printer.write((command + "\n").encode())
    except Exception as e:
        log(f"Serieller Fehler beim Senden: {e}")
        return responses

    if not wait_ok:
        return responses

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            line = printer.readline().decode(errors="ignore").strip()
        except Exception as e:
            log(f"Serieller Fehler: {e}")
            break

        if line:
            log(line)
            responses.append(line)
            if line.lower().startswith("ok"):
                return responses

    log(f"WARNUNG: Kein 'ok' auf '{command}' innerhalb von {timeout}s erhalten.")
    return responses


def get_position():
    responses = send_gcode("M114")
    log("----- M114 DEBUG -----")
    for line in responses:
        log(f"M114 RAW -> {line}")
        match = re.search(r"X:([-+]?\d*\.?\d+)\s+Y:([-+]?\d*\.?\d+)\s+Z:([-+]?\d*\.?\d+)", line)
        if match:
            x = float(match.group(1))
            y = float(match.group(2))
            z = float(match.group(3))
            log(f"DEBUG PARSED -> X={x:.3f} Y={y:.3f} Z={z:.3f}")
            return x, y, z

    log("DEBUG -> Keine Positionsdaten gefunden.")
    return None, None, None


def read_float(var, name):
    try:
        return float(str(var.get()).replace(",", "."))
    except ValueError:
        raise ValueError(f"{name}: bitte eine gültige Zahl eingeben.")


def read_settings():
    """Werte aus dem UI lesen und die Messpunkte berechnen."""
    try:
        bed_x = read_float(bed_x_var, "Bett X")
        bed_y = read_float(bed_y_var, "Bett Y")
        off_x = read_float(off_x_var, "BLTouch Offset X")
        off_y = read_float(off_y_var, "BLTouch Offset Y")
        bed_temp = read_float(bed_temp_var, "Betttemperatur")
        nozzle_temp = read_float(nozzle_temp_var, "Düsentemperatur")
        soak = int(read_float(soak_var, "Heat-Soak"))
    except ValueError as e:
        messagebox.showerror("Eingabefehler", str(e))
        return None

    if bed_x <= 0 or bed_y <= 0:
        messagebox.showerror("Eingabefehler", "Bettmaße müssen größer als 0 sein.")
        return None
    if not 0 <= bed_temp <= 110:
        messagebox.showerror("Eingabefehler", "Betttemperatur muss zwischen 0 und 110 °C liegen.")
        return None
    if heat_nozzle_var.get() and not 0 <= nozzle_temp <= 300:
        messagebox.showerror("Eingabefehler", "Düsentemperatur muss zwischen 0 und 300 °C liegen.")
        return None
    if not 0 <= soak <= 600:
        messagebox.showerror("Eingabefehler", "Heat-Soak muss zwischen 0 und 600 s liegen.")
        return None

    center = center_var.get()
    if center:
        # Der BLTouch soll in der Bettmitte auslösen.
        probe_x, probe_y = bed_x / 2, bed_y / 2
    else:
        try:
            probe_x = read_float(manual_x_var, "Messpunkt X")
            probe_y = read_float(manual_y_var, "Messpunkt Y")
        except ValueError as e:
            messagebox.showerror("Eingabefehler", str(e))
            return None

    # Düse so positionieren, dass der BLTouch über dem Messpunkt steht.
    nozzle_x = probe_x - off_x
    nozzle_y = probe_y - off_y
    # Im Papiertest steht die Düse auf dem Messpunkt, der BLTouch sitzt dann versetzt.
    probe_at_paper_x = probe_x + off_x
    probe_at_paper_y = probe_y + off_y

    for label, px, py in (
        ("BLTouch-Messpunkt", probe_x, probe_y),
        ("Düsen-Position beim Triggern", nozzle_x, nozzle_y),
        ("BLTouch im Papiertest", probe_at_paper_x, probe_at_paper_y),
    ):
        if not (BED_MARGIN <= px <= bed_x - BED_MARGIN and
                BED_MARGIN <= py <= bed_y - BED_MARGIN):
            messagebox.showerror(
                "Messpunkt außerhalb des Betts",
                f"{label}: X{px:.1f} / Y{py:.1f}\n"
                f"Erlaubt: {BED_MARGIN:.0f}..{bed_x - BED_MARGIN:.0f} / "
                f"{BED_MARGIN:.0f}..{bed_y - BED_MARGIN:.0f} mm"
            )
            return None

    return {
        "bed_x": bed_x,
        "bed_y": bed_y,
        "off_x": off_x,
        "off_y": off_y,
        "bed_temp": bed_temp,
        "nozzle_temp": nozzle_temp,
        "heat_nozzle": heat_nozzle_var.get(),
        "wait_temp": wait_temp_var.get(),
        "soak": soak,
        "center": center,
        "cooldown": cooldown_var.get(),
        "probe_x": probe_x,
        "probe_y": probe_y,
        "nozzle_x": nozzle_x,
        "nozzle_y": nozzle_y,
    }


def move_z(delta):
    """Relative Z-Bewegung. Negativ = Düse runter, positiv = Düse hoch."""
    if printer is None:
        log("Keine Verbindung zum Drucker.")
        return
    if not relative_mode:
        messagebox.showwarning(
            "Hinweis",
            "Z-Buttons sind erst nach 'Kalibrierung starten' aktiv (G91)."
        )
        return
    send_gcode(f"G1 Z{delta:+.3f} F{FEED_Z}")


def set_relative_mode(value):
    global relative_mode
    relative_mode = value


def abort_calibration(reason):
    log(f"ABBRUCH: {reason}")
    send_gcode("G90", timeout=5)
    set_relative_mode(False)
    send_gcode("M211 S1", timeout=5)
    send_gcode("M280 P0 S160", timeout=5)
    send_gcode("M420 S1", timeout=5)
    set_widgets_state(calibration_buttons, "disabled")
    set_widgets_state([btn_start], "normal")

    if threading.current_thread() is threading.main_thread():
        messagebox.showerror("Kalibrierung abgebrochen", reason)
    else:
        root.after(0, lambda r=reason: messagebox.showerror("Kalibrierung abgebrochen", r))


def run_initial_sequence():
    global z_probe, z_paper
    z_probe = None
    z_paper = None

    log("")
    log("=== Starte Kalibrierung ===")
    log(f"Bett: {cfg['bed_x']:.0f} x {cfg['bed_y']:.0f} mm")
    where = "Bettmitte" if cfg["center"] else "manueller Messpunkt"
    log(f"BLTouch-Messpunkt: X{cfg['probe_x']:.1f} Y{cfg['probe_y']:.1f} ({where})")
    log(f"Düsenposition zum Triggern: X{cfg['nozzle_x']:.1f} Y{cfg['nozzle_y']:.1f}")
    log("")

    # Beide Temperaturen einstellen und abwarten, damit sich nichts mehr ausdehnt.
    if cfg["bed_temp"] > 0:
        send_gcode(f"M140 S{cfg['bed_temp']:g}")
    if cfg["heat_nozzle"]:
        send_gcode(f"M104 S{cfg['nozzle_temp']:g}")

    if cfg["wait_temp"]:
        if cfg["bed_temp"] > 0:
            send_gcode(f"M190 S{cfg['bed_temp']:g}", timeout=300)
        if cfg["heat_nozzle"]:
            send_gcode(f"M109 S{cfg['nozzle_temp']:g}", timeout=300)
        if cfg["soak"] > 0:
            log(f"Heat-Soak: {cfg['soak']} s warten ...")
            send_gcode(f"G4 S{cfg['soak']}", timeout=cfg["soak"] + 30)
    else:
        log("Hinweis: Aufheizen nicht abgewartet - der Offset kann temperaturbedingt abweichen.")

    # Homing im heißen Zustand, dann Mesh-Kompensation für die Messung abschalten.
    send_gcode("G28", timeout=180)
    send_gcode("M420 S0")
    send_gcode("G90")
    send_gcode(f"G1 Z10 F{FEED_Z}")
    send_gcode(f"G1 X{cfg['nozzle_x']:.3f} Y{cfg['nozzle_y']:.3f} F{FEED_XY}")
    send_gcode(f"G1 F{FEED_Z}")
    send_gcode("M280 P0 S10")
    send_gcode("G91")
    set_relative_mode(True)

    set_widgets_state(z_buttons, "normal")
    set_widgets_state([btn_probe], "normal")
    log("Bereit: Düse mit den Z-Buttons absenken, bis der BLTouch auslöst.")

    root.after(0, lambda: messagebox.showinfo(
        "BLTouch",
        "Die Düse mit den Buttons absenken, bis der BLTouch auslöst und blinkt.\n\n"
        f"Messpunkt: X{cfg['probe_x']:.1f} / Y{cfg['probe_y']:.1f} mm\n"
        "Danach auf 'BLTouch ausgelöst' klicken."
    ))


def start_procedure():
    global cfg
    cfg = read_settings()
    if cfg is None:
        return

    set_widgets_state([btn_start, btn_probe, btn_paper] + z_buttons, "disabled")
    threading.Thread(target=run_initial_sequence, daemon=True).start()


def save_probe_position():
    global z_probe

    # Reihenfolge wie in der Anleitung: erst den Stift zurücksetzen, dann M114 lesen.
    send_gcode("M280 P0 S160")
    x, y, z_probe = get_position()

    log("")
    log("===== BLTouch Trigger DEBUG =====")
    log(f"Trigger X = {x}")
    log(f"Trigger Y = {y}")
    log(f"Trigger Z = {z_probe}")
    log("=================================")
    log("")

    if z_probe is None:
        abort_calibration("BLTouch-Position konnte nicht gelesen werden.")
        return

    send_gcode("G90")
    set_relative_mode(False)

    # Erst sicher anheben, dann zur Düsenposition über dem Messpunkt fahren.
    send_gcode(f"G1 Z{z_probe + SAFE_LIFT:.3f} F{FEED_Z}")
    send_gcode(f"G1 X{cfg['probe_x']:.3f} Y{cfg['probe_y']:.3f} F{FEED_XY}")
    send_gcode(f"G1 Z{z_probe + 0.5:.3f} F{FEED_Z}")

    # Reihenfolge wie in der Anleitung: erst G91, dann Software-Endstops aus.
    send_gcode("G91")
    set_relative_mode(True)
    send_gcode("M211 S0")

    set_widgets_state([btn_probe], "disabled")
    set_widgets_state([btn_paper], "normal")

    messagebox.showinfo(
        "Papier-Test",
        "Fühlerlehre (0,1 mm) oder ein Blatt Papier unter die Düse legen.\n\n"
        "Die Düse weiter absenken, bis es kratzt / sich schwer bewegen lässt.\n\n"
        "Danach auf 'Papierposition speichern' klicken."
    )


def save_paper_position():
    global z_paper
    x, y, z_paper = get_position()

    log("")
    log("===== Papier DEBUG =====")
    log(f"Papier X = {x}")
    log(f"Papier Y = {y}")
    log(f"Papier Z = {z_paper}")
    log("========================")
    log("")

    if z_paper is None:
        abort_calibration("Papierposition konnte nicht gelesen werden.")
        return

    # Marlin-M851: Düsenhöhe minus BLTouch-Triggerhöhe (typischerweise negativ).
    z_offset = round(z_paper - z_probe, 3)

    log("")
    log("===== Offset Berechnung =====")
    log(f"BLTouch Trigger Z : {z_probe}")
    log(f"Papierposition Z  : {z_paper}")
    log(f"Berechnung        : {z_paper} - {z_probe}")
    log(f"Ergebnis          : {z_offset}")
    log("=============================")
    log("")

    if abs(z_offset) > 10:
        abort_calibration(f"Unplausibler Offset berechnet: {z_offset} mm")
        return

    try:
        send_gcode(f"M851 Z{z_offset}")
        send_gcode("M500")
        send_gcode("G90")
        set_relative_mode(False)

        # Wie in der Anleitung: G28 noch mit deaktivierten Software-Endstops.
        send_gcode("G28", timeout=180)
    finally:
        # Danach Endstops (und Leveling) auf jeden Fall wiederherstellen.
        send_gcode("M211 S1")
        send_gcode("M420 S1", timeout=5)

    # G29 mit aktiven Software-Endstops, anschließend Mesh sichern.
    send_gcode("G29", timeout=300)
    send_gcode("M500")

    if cfg["cooldown"]:
        send_gcode("M104 S0")
        send_gcode("M140 S0")

    set_widgets_state(calibration_buttons, "disabled")
    set_widgets_state([btn_start], "normal")

    messagebox.showinfo(
        "Fertig",
        f"Kalibrierung erfolgreich abgeschlossen!\n\n"
        f"Z-Offset wurde auf {z_offset} mm gesetzt und dauerhaft gespeichert."
    )


def on_close():
    if printer is not None:
        try:
            send_gcode("G90", timeout=5)
            send_gcode("M211 S1", timeout=5)
            send_gcode("M280 P0 S160", timeout=5)
            send_gcode("M420 S1", timeout=5)
            send_gcode("M104 S0", timeout=5)
            send_gcode("M140 S0", timeout=5)
            printer.close()
        except Exception:
            pass
    root.destroy()


# ---------------- UI ----------------

root = tk.Tk()
root.title("BLTouch Z-Offset Assistent")
root.geometry("980x920")

top_frame = tk.LabelFrame(root, text="Verbindung", padx=8, pady=8)
top_frame.pack(fill="x", padx=10, pady=6)

tk.Label(top_frame, text="COM-Port:").grid(row=0, column=0, padx=5, sticky="w")
port_combo = ttk.Combobox(top_frame, width=20)
port_combo.grid(row=0, column=1, padx=5)
tk.Button(top_frame, text="Aktualisieren", command=refresh_ports).grid(row=0, column=2, padx=5)
tk.Button(top_frame, text="Verbinden", command=connect_printer).grid(row=0, column=3, padx=5)

param_frame = tk.LabelFrame(root, text="Einstellungen", padx=8, pady=8)
param_frame.pack(fill="x", padx=10, pady=6)

bed_x_var = tk.StringVar(value=str(BED_SIZE_X))
bed_y_var = tk.StringVar(value=str(BED_SIZE_Y))
off_x_var = tk.StringVar(value=str(BLTOUCH_OFFSET_X))
off_y_var = tk.StringVar(value=str(BLTOUCH_OFFSET_Y))
manual_x_var = tk.StringVar(value=str(BED_SIZE_X / 2))
manual_y_var = tk.StringVar(value=str(BED_SIZE_Y / 2))
bed_temp_var = tk.StringVar(value=str(BED_TEMP))
nozzle_temp_var = tk.StringVar(value=str(NOZZLE_TEMP))
soak_var = tk.StringVar(value=str(HEAT_SOAK_SEC))

center_var = tk.BooleanVar(value=True)
heat_nozzle_var = tk.BooleanVar(value=True)
wait_temp_var = tk.BooleanVar(value=True)
cooldown_var = tk.BooleanVar(value=True)

r = 0
tk.Label(param_frame, text="Bett X (mm):").grid(row=r, column=0, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=bed_x_var, width=8).grid(row=r, column=1, padx=4)
tk.Label(param_frame, text="Bett Y (mm):").grid(row=r, column=2, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=bed_y_var, width=8).grid(row=r, column=3, padx=4)
tk.Label(param_frame, text="BLTouch Offset X:").grid(row=r, column=4, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=off_x_var, width=8).grid(row=r, column=5, padx=4)
tk.Label(param_frame, text="Offset Y:").grid(row=r, column=6, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=off_y_var, width=8).grid(row=r, column=7, padx=4)

r += 1
tk.Checkbutton(
    param_frame,
    text="Messpunkt = Bettmitte (BLTouch löst in der Mitte aus)",
    variable=center_var
).grid(row=r, column=0, columnspan=8, sticky="w", padx=4, pady=3)

r += 1
tk.Label(param_frame, text="Messpunkt X, falls manuell:").grid(row=r, column=0, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=manual_x_var, width=8).grid(row=r, column=1, padx=4)
tk.Label(param_frame, text="Messpunkt Y:").grid(row=r, column=2, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=manual_y_var, width=8).grid(row=r, column=3, padx=4)

r += 1
tk.Label(param_frame, text="Bett °C:").grid(row=r, column=0, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=bed_temp_var, width=8).grid(row=r, column=1, padx=4)
tk.Label(param_frame, text="Düse °C:").grid(row=r, column=2, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=nozzle_temp_var, width=8).grid(row=r, column=3, padx=4)
tk.Label(param_frame, text="Heat-Soak (s):").grid(row=r, column=4, sticky="w", padx=4)
tk.Entry(param_frame, textvariable=soak_var, width=8).grid(row=r, column=5, padx=4)

r += 1
tk.Checkbutton(param_frame, text="Düse aufheizen", variable=heat_nozzle_var).grid(
    row=r, column=0, columnspan=3, sticky="w", padx=4
)
tk.Checkbutton(param_frame, text="Temperaturen abwarten", variable=wait_temp_var).grid(
    row=r, column=3, columnspan=3, sticky="w", padx=4
)
tk.Checkbutton(param_frame, text="Nachher abkühlen", variable=cooldown_var).grid(
    row=r, column=6, columnspan=2, sticky="w", padx=4
)

control_frame = tk.LabelFrame(root, text="Ablauf", padx=8, pady=8)
control_frame.pack(fill="x", padx=10, pady=6)

btn_start = tk.Button(
    control_frame, text="Kalibrierung starten", command=start_procedure,
    width=30, height=2, state="disabled"
)
btn_start.pack(pady=8)

z_frame = tk.LabelFrame(control_frame, text="Z-Bewegung (nur nach Start / G91)", padx=8, pady=8)
z_frame.pack(pady=6)

down_frame = tk.Frame(z_frame)
down_frame.pack(side="left", padx=25)
up_frame = tk.Frame(z_frame)
up_frame.pack(side="right", padx=25)

tk.Label(down_frame, text="Absenken (Düse ↓)").pack()
tk.Label(up_frame, text="Anheben (Düse ↑)").pack()

z_buttons = []
for step in (1.0, 0.1, 0.02):
    z_buttons.append(tk.Button(
        down_frame, text=f"-{step:.2f} mm", width=14,
        state="disabled", command=lambda s=step: move_z(-s)
    ))
    z_buttons[-1].pack(pady=3)
    z_buttons.append(tk.Button(
        up_frame, text=f"+{step:.2f} mm", width=14,
        state="disabled", command=lambda s=step: move_z(s)
    ))
    z_buttons[-1].pack(pady=3)

btn_probe = tk.Button(
    control_frame, text="BLTouch ausgelöst", width=30, height=2,
    state="disabled", command=save_probe_position
)
btn_probe.pack(pady=8)

btn_paper = tk.Button(
    control_frame, text="Papierposition speichern", width=30, height=2,
    state="disabled", command=save_paper_position
)
btn_paper.pack(pady=8)

calibration_buttons = z_buttons + [btn_probe, btn_paper]

output = tk.Text(root, width=115, height=24)
output.pack(padx=10, pady=10)

root.protocol("WM_DELETE_WINDOW", on_close)
refresh_ports()
root.mainloop()
