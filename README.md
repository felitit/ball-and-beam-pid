# Ball and Beam

ESP32-controlled ball-and-beam rig: a 14 mm steel ball is positioned on a 500 mm beam by a servo, with a desktop application for calibration, tuning and plotting.

![Ball on the beam](docs/assets/rig.png)

## Overview

The firmware runs the control loop at 100 Hz on the ESP32. One core reads the sensors every 2 ms, the other runs the state observer, the PID controller and the servo output every 10 ms. The PC application talks to the board over USB serial at 230400 baud; the line protocol is defined in [docs/protocol.md](docs/protocol.md).

![Control loop](docs/assets/control-loop.png)

Ball position is measured with a resistance wire read through a 16-bit ADC: the ball closes the circuit between the wire and a conductive rod. A VL53L0X time-of-flight sensor gives a second measurement near one end of the beam. A fixed-gain Kalman observer combines the two and estimates velocity.

## Features

- PID control with output filter, friction compensation and end-of-beam protection
- Position source selectable at run time: wire, ToF, or both fused
- PySide6 application with live plots, step/ramp/square/sine references, step metrics and a setup wizard
- Simulated device (`--fake`) that speaks the same protocol, so the application and tests run without hardware
- Parametric CadQuery model of the printed parts, with STL, 3MF and an assembly guide

## Status

The rig is built and runs closed loop, but it does not hold the ball reliably. In a 15 s balance run the estimated position stayed within 15 mm of the target 47.7 % of the time. The most likely cause is the wire contact: readings are clean while the ball is at rest and scatter by hundreds of millimetres while the servo moves. There is no independent position measurement, so the figure above refers to the observer estimate. Identification and model validation are incomplete for the same reason.

Details are in the [project report](docs/report/project-report-tr.pdf) and the [engineering summary](docs/report/engineering-summary-tr.pdf) (both in Turkish).

## Hardware

| Component | Model | Qty | Notes |
| :--- | :--- | :---: | :--- |
| Microcontroller | ESP32 DevKit | 1 | Control loop |
| ADC | ADS1115 | 1 | Wire voltage, I2C |
| Distance sensor | VL53L0X | 1 | Mounted at one end |
| Servo | MG996R | 1 | 30 mm crank and push rod |
| Position element | Ni80 28 AWG wire, 3 mm conductive rod | 1 each | The two rails |
| Ball | 14 mm steel | 1 | |
| Bearing | 623ZZ | 2 | Beam pivot |

Pin assignment and power wiring: [docs/mekanik/kablolama.md](docs/mekanik/kablolama.md). Purchasing notes: [docs/mekanik/tedarik.md](docs/mekanik/tedarik.md).

## Layout

| Path | Contents |
| :--- | :--- |
| `ballbeam/` | PC application: protocol, simulator, observer, identification, GUI |
| `firmware/` | PlatformIO project for the ESP32 |
| `tests/` | Python tests |
| `tools/` | Observer design, identification, validation, test vector generation |
| `mechanical/` | CadQuery model and generated print files |
| `docs/` | Protocol, model, mechanical notes, reports |

Most documents and code comments are in Turkish.

## Getting started

Python 3.12 or newer. Commands are for Windows PowerShell.

```powershell
git clone https://github.com/felitit/ball-and-beam-pid.git
cd ball-and-beam-pid
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

Run the application against the simulated device:

```powershell
.venv\Scripts\python app.py --fake
```

Run it against the board:

```powershell
.venv\Scripts\python app.py --port COM3
```

### Firmware

PlatformIO is required. The native tests use `zig c++` as the host compiler, installed into the same virtual environment.

```powershell
.venv\Scripts\python -m pip install ziglang
cd firmware
pio test -e native
pio run -e esp32dev
pio run -e esp32dev -t upload
```

Some boards need the BOOT button held to enter download mode.

### Tests

```powershell
.venv\Scripts\python -m pytest -q
```

### Mechanical parts

The CAD scripts use a separate environment; see [mechanical/README.md](mechanical/README.md). The assembly guide is [MONTAJ_KILAVUZU.pdf](mechanical/out/kilavuz/MONTAJ_KILAVUZU.pdf).

## Roadmap

- [ ] Contactless position sensor covering the whole beam
- [ ] Servo with a narrower dead band
- [ ] Repeat identification and model validation with the new sensor

## License

MIT, see [LICENSE](LICENSE).
