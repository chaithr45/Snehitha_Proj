# Worker Safety carrier board v1

A 46 × 37 mm, 2-layer board that turns the breadboard prototype into one small wearable
unit. It carries a **Seeed XIAO ESP32S3** (USB-C, LiPo charger and antenna socket on the
XIAO), the **GY-521 (MPU6050)** module, a header for a **MAX30102** on a short cable, a
buzzer, a vibration motor, the "I'm OK" button, a status LED, a JST battery connector,
a power switch and a battery-voltage divider.

| Top | Bottom |
|---|---|
| ![Top](img/top.png) | ![Bottom](img/bottom.png) |

Why a carrier and not one fully integrated board: the radio, USB, charger and antenna are
on the XIAO (already certified and tested), so the custom board has only simple parts that
are easy to solder by hand and very likely to work the first time. A fully integrated v2
(ESP32-S3 module, MPU6050 chip and charger on one board) can follow once v1 works.

## 1. Before you order: check the XIAO pin spacing (2 minutes)

The XIAO footprint assumes its two pin rows are **15.24 mm (0.6") apart**. This could not
be checked against Seeed's drawing from here, so check it yourself:

1. Print [`fab/print_1to1.pdf`](fab/print_1to1.pdf) at **100 % / "Actual size"** (not "Fit to page").
2. Measure the scale bar under the board with a ruler: it must be exactly 40 mm.
3. Put the XIAO (with or without its headers) on the paper over **U1**, USB-C toward
   "USB-C". Every pin of both rows must sit on a pad.

If the pins do not line up, do not order: tell us the measured row spacing and the board
file is regenerated (one number in `make_board.py`).

## 2. Order the PCB

Upload **[`fab/worker_safety_carrier_gerbers.zip`](fab/worker_safety_carrier_gerbers.zip)**
(Gerbers + drill file) to the PCB maker and use:

| Setting | Value |
|---|---|
| Layers | **2** |
| Dimensions | **46 × 37 mm** (read automatically from the files) |
| Quantity | 5 (the minimum) |
| Thickness | 1.6 mm |
| Material | FR-4 (standard TG is fine) |
| Surface finish | **HASL** (with lead is fine for a prototype) |
| Copper | 1 oz |
| Min track / spacing | 6/6 mil or larger (the board uses 0.25 mm tracks, 0.2 mm spacing) |
| Min hole | 0.3 mm (vias 0.3 mm drill / 0.6 mm pad) |
| Via covering | Tented |
| Solder mask / silkscreen | any colour / white |
| Everything else | default (no castellated holes, no edge plating, no stencil needed) |

Everything is hand-solderable. **No soldering iron?** See the next section.

### No soldering: let the PCB maker assemble it

Turn on **assembly** in the order form and upload:

* BOM: [`fab/assembly_bom.csv`](fab/assembly_bom.csv) (manufacturer part numbers; through-hole
  parts marked THT; J6 marked DNP = do not place)
* Placement: [`fab/positions.csv`](fab/positions.csv) (surface-mount parts, origin = the
  board's bottom-left corner, mm)

They solder all the small parts, the button, the buzzer and the battery socket, and fit
**female pin sockets** for the XIAO and the GY-521 and pin headers for the MAX30102, the
motor and the power jumper. Then nothing needs soldering on your side:

* buy the **XIAO ESP32S3 pre-soldered** (pins already attached) and plug it into U1, USB-C
  toward the board edge marked "USB-C";
* buy a **GY-521 with its pins already soldered** (pins pointing down from the side without
  components) and plug it into J2 lying over "GY-521 above", components up, its VCC/GND/SCL/SDA
  on the pads labelled VCC/GND/SCL/SDA;
* connect the MAX30102 (pre-soldered pins) to J3 with **4 female-to-female jumper wires**:
  3V3 (square pad) to VIN, then GND, SCL, SDA;
* put the jumper cap on J5 pins 1-2, and power the board from a **USB power bank** through
  the XIAO's USB-C (the LiPo needs two wires soldered to the XIAO's battery pads; leave it
  for later).

If they offer it, you can also send them the XIAO and GY-521 to solder on directly.
Ask them to confirm through-hole assembly and part availability before paying.

## 3. Parts for one board

| Ref | Part | Qty |
|---|---|---|
| U1 | **Seeed Studio XIAO ESP32S3** (with its antenna) + two 1×7 2.54 mm headers (female headers on the carrier let you remove it) | 1 |
| J2 | GY-521 MPU6050 module (comes with its 8-pin header) | 1 |
| J3 | MAX30102 module, 4 wires (or a 1×4 header) | 1 |
| BZ1 | 12 mm **active** buzzer, 3 V, pins 7.6 mm apart (a 5 V one also beeps, more quietly) | 1 |
| J7 | Coin vibration motor, 3 V, with wires | 1 |
| Q1, Q2 | AO3400A N-MOSFET, SOT-23 | 2 |
| D1, D2 | 1N4148W diode, SOD-123 | 2 |
| R1, R3 | 100 Ω, 0805 | 2 |
| R2, R4 | 100 kΩ, 0805 | 2 |
| R5 | 10 kΩ, 0805 | 1 |
| R6 | 470 Ω, 0805 | 1 |
| R7, R8 | 220 kΩ, 0805 | 2 |
| C1 | 10 µF 10 V, 0805 | 1 |
| C2, C3 | 100 nF, 0805 | 2 |
| LED1 | LED, 0805, any colour | 1 |
| SW1 | 6 × 6 mm tactile switch, through-hole | 1 |
| J5 | Small SPDT slide switch with 2.54 mm pin spacing, **or** a 1×3 header and a jumper on pins 1-2 | 1 |
| J4 | JST PH 2-pin side-entry socket, S2B-PH-K-S | 1 |
| J6 | 2 short thin wires (to the XIAO's battery pads) | – |
| – | 3.7 V LiPo, 300-600 mAh, with a **JST PH 2.0 mm** plug | 1 |

Resistors, capacitors and diodes are cheapest as small assortment kits. Buy a few spares
of the tiny parts.

## 4. Assemble

Solder the small parts first, then the tall ones:

1. **0805 resistors and capacitors** (values above; they have no polarity).
2. **Q1, Q2** (three pads, only fits one way). **D1, D2**: the stripe on the diode goes to
   the end marked by the bar on the silkscreen. **LED1**: the cathode (marked on the LED,
   usually a green dot or line) goes to the right, toward the closed end of the outline.
3. **SW1**, **J5** (switch or header), **J4** (JST socket, opening toward the board edge).
4. **BZ1**: its **+** leg (the longer one, or the side marked +) in the hole marked **+**.
5. **XIAO**: solder the headers to the XIAO, then the XIAO onto U1 with the USB-C at the
   board edge marked "USB-C" (or solder female headers to the carrier and plug it in).
   Attach the antenna that came with it to the XIAO's antenna socket.
6. **Battery wires (J6)**: two short wires from **J6** to the **BAT+ / BAT−** pads under
   the XIAO. The square pad of J6 is **+**. Do this before plugging the XIAO in if you use
   female headers.
7. **GY-521**: put its 8-pin header through **J2** with the module lying over the area
   marked "GY-521 above", components facing up. Its **VCC, GND, SCL, SDA** pins must land on
   the pads labelled VCC, GND, SCL, SDA on the board (VCC is the square pad at the right
   end). Compare with the labels printed on your module **before soldering**: if they do not
   match, do not solder it there; connect those four pins with wires instead.
8. **Motor**: red wire to the hole marked **+** at "MOTOR", blue/black to the other.
9. **MAX30102**: four wires from J3 (square pad = 3V3, then GND, SCL, SDA) to the module's
   VIN, GND, SCL, SDA, about 10-20 cm long so it can sit on a fingertip.

**Battery polarity.** JST PH batteries are not all wired the same way. Before plugging the
battery in, check that its **red** wire goes to the pin marked **+** (next to "BAT"). If it
is the other way round, swap the two contacts in the plug (lift the small plastic tab with
a needle) — a reversed LiPo destroys the XIAO's charger.

## 5. First power-up

1. Without the battery and with the XIAO out (or before soldering it): measure resistance
   between J3 pins 1 and 2 (3V3 and GND). It must not be a short (0 Ω).
2. Plug the XIAO's USB-C into the computer. J3 pins 1-2 should read 3.3 V.
3. Flash the firmware (next section). The LED blinks fast: the device is in setup mode.
   Continue with [HARDWARE.md](../../HARDWARE.md#5-set-up-the-device-from-your-phone).
4. Battery: plug it in, slide J5 to ON (or fit the jumper on pins 1-2). The XIAO charges it
   whenever USB is connected **and** the switch is on; its charge LED shows charging.

## 6. Firmware for this board

The carrier uses different pins from the DevKit wiring in HARDWARE.md, so it has its own
build, `worker_safety_xiao_esp32s3.bin`:

* **From the browser**: `python webapp/get_firmware.py`, then in the web app's Setup page
  use the install button for "Worker Safety carrier board". If the browser cannot connect,
  hold the XIAO's **B** (boot) button while plugging in the USB cable.
* **Build it yourself** (ESP-IDF 5.5):

  ```bash
  cd firmware
  idf.py -B build_xiao -D SDKCONFIG=build_xiao/sdkconfig -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.xiao_esp32s3" set-target esp32s3 build flash monitor
  ```

| Function | XIAO pin | GPIO |
|---|---|---|
| I2C SDA (GY-521, MAX30102) | D9 | 8 |
| I2C SCL | D8 | 7 |
| Buzzer (via Q1) | D7 | 44 |
| Vibration motor (via Q2) | D10 | 9 |
| Button SW1 (to GND, 10 kΩ pull-up) | D3 | 4 |
| Status LED | D4 | 5 |
| Battery voltage (VBAT / 2) | D0 | 1 |

Logs go to the XIAO's USB-C port (`idf.py monitor`). The battery divider (R7/R8 on GPIO 1)
is wired for battery-level reporting; the current firmware does not read it yet.

## 7. Files

| File | What |
|---|---|
| `make_board.py` | Generates the whole board (placement, routing, ground pours, labels) with KiCad 7's Python API |
| `drc.py` | Design-rule check: fails on any error or unrouted connection |
| `build.sh` | Runs both, then exports everything in `fab/` (and the pictures in `img/`) |
| `worker_safety_carrier.kicad_pcb` | The board; opens in KiCad 7 or newer |
| `fab/worker_safety_carrier_gerbers.zip` | **Upload this to the PCB maker** |
| `fab/print_1to1.pdf` | Actual-size print for the XIAO check and as an assembly drawing |
| `fab/bom.csv`, `fab/positions.csv` | Parts list and SMD positions (assembly service only) |

Regenerate after a change: `hardware/pcb/build.sh` (needs KiCad 7; the pictures also need
Node.js with Playwright). The current board passes DRC with 0 errors and 0 unconnected pads.

**Not certified.** This is a research prototype: no reverse-battery protection (check the
polarity as described above), and the XIAO's 3.3 V regulator supplies everything.
