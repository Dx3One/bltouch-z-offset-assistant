# BLTouch Z-Offset Assistent

Ein kleines Desktop-Tool (Python/Tkinter) zur geführten Ermittlung des **BLTouch Z-Offsets** für 3D-Drucker mit Marlin-kompatibler Firmware.

Die Anwendung verbindet sich per USB/Seriell mit dem Drucker, führt Schritt für Schritt durch den Messablauf und berechnet am Ende den Z-Offset (`M851`). Auf Wunsch wird der Wert gespeichert und anschließend ein neues Mesh-Leveling gestartet.

![Screenshot der Anwendung](screenshot.png)

## Funktionen

- Grafische Oberfläche mit Tkinter (kein Terminal-Workflow nötig)
- Auswahl des seriellen Ports (automatisch erkannt, aktualisierbar)
- Konfigurierbare Parameter:
  - Bettgröße (X/Y)
  - BLTouch-Offset (X/Y)
  - Messpunkt: Bettmitte oder manuelle Koordinaten
  - Bett- und Düsentemperatur
  - Heat-Soak-Zeit
  - Optionen für Aufheizen/Abwarten/Abkühlen
- Geführter Ablauf mit Z-Jog-Buttons (1.00 / 0.10 / 0.02 mm)
- Live-Log der gesendeten G-Codes und Druckerantworten
- Berechnung und Setzen des Z-Offsets (`M851`) inkl. Speichern (`M500`)
- Optionales automatisches Bed-Leveling (`G29`) nach dem Speichern

## Voraussetzungen

- 3D-Drucker mit **Marlin-kompatibler** Firmware und BLTouch/3DTouch
- USB-Verbindung zum Drucker
- Python 3 (für den Start aus dem Quellcode)
- Python-Pakete:
  - `pyserial`
  - `tkinter` (unter Linux meist als Systempaket)

> Hinweis: Die Anwendung sendet direkt G-Codes an den Drucker und bewegt Achsen. **Nur unter Aufsicht verwenden** und den Drucker während der Kalibrierung im Blick behalten.

## Installation

### Linux (Debian / Ubuntu)

```bash
chmod +x install_deps_debian.sh
./install_deps_debian.sh
```

Das Skript installiert `python3`, `python3-pip`, `python3-tk` und die Python-Pakete `pyserial` und `pyinstaller`.

### Linux (Arch / Omarchy)

```bash
chmod +x install_deps_arch.sh
./install_deps_arch.sh
```

### Windows

1. [Python 3](https://www.python.org/downloads/) installieren (bei der Installation "Add Python to PATH" aktivieren).
2. Abhängigkeiten installieren:

```powershell
python -m pip install --upgrade pyserial pyinstaller
```

`tkinter` ist bei der offiziellen Python-Installation für Windows normalerweise bereits enthalten.

## Starten

### Aus dem Quellcode

```bash
python3 OffsetCalc.py
```

Unter Windows:

```powershell
python OffsetCalc.py
```

## Verwendung

1. Drucker per USB verbinden und Anwendung starten.
2. **COM-Port** auswählen und auf **Verbinden** klicken.
3. Drucker-/BLTouch-Parameter prüfen (Bettgröße, Offsets, Temperaturen, Messpunkt).
4. **Kalibrierung starten** klicken.
5. Die Anwendung heizt (optional), führt ein Homing aus und fährt den Messpunkt an.
6. Düse mit den Z-Buttons absenken, bis der BLTouch auslöst, dann **BLTouch ausgelöst** klicken.
7. Fühlerlehre (0,1 mm) oder Papier unter die Düse legen und Düse absenken, bis leichter Widerstand spürbar ist.
8. **Papierposition speichern** klicken.
9. Der Z-Offset wird berechnet, gesetzt (`M851`), gespeichert (`M500`) und ein Bed-Leveling (`G29`) ausgeführt.

Der berechnete Offset entspricht: `Z_papier - Z_trigger` (bei Marlin typischerweise ein negativer Wert).

## Build (optional)

### Linux

```bash
chmod +x build_linux.sh
./build_linux.sh
```

Ausgabe: `dist/OffsetCalc`

## Hinweise / Sicherheit

- Vor dem Start sicherstellen, dass Bettgröße und BLTouch-Offsets korrekt sind.
- Während des Papiertests werden die Software-Endstops temporär deaktiviert (`M211 S0`) und danach wieder aktiviert.
- Der Ablauf setzt/überschreibt den Z-Offset auf dem Drucker und speichert Einstellungen im EEPROM (`M500`).
- Bei ungewöhnlichen Werten oder Problemen den Vorgang abbrechen und den Druckerzustand prüfen.

## Lizenz

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE).
