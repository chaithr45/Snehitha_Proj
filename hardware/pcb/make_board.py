#!/usr/bin/env python3
"""
Worker Safety carrier board v1: generates the KiCad PCB from this script.

A 2-layer, 46 x 37 mm board that carries
  U1  Seeed XIAO ESP32S3 on 2.54 mm headers (USB-C, LiPo charger and antenna on the XIAO)
  J2  GY-521 (MPU6050) module on its 8-pin header
  J3  4-pin header for a MAX30102 module on a cable (finger or wrist)
  BZ1 12 mm active buzzer, J7 coin vibration motor, each switched by an AO3400 MOSFET
  SW1 "I'm OK" / setup button, LED1 status LED
  J4  JST-PH battery connector, J5 power switch (or jumper 1-2), J6 wires to the XIAO's
      BAT pads, R7/R8 battery-voltage divider

Run with KiCad's Python (KiCad 7):   /usr/bin/python3 hardware/pcb/make_board.py
It writes worker_safety_carrier.kicad_pcb next to this file; build.sh then runs the
design-rule check and exports Gerbers, drill files, BOM and placement files.

XIAO ESP32S3 pins (GPIO from Espressif's arduino-esp32 variants/XIAO_ESP32S3/pins_arduino.h):
  top row (USB to the left):    5V  GND  3V3  D10/GPIO9  D9/GPIO8  D8/GPIO7  D7/GPIO44
  bottom row:                   D0/GPIO1 D1/GPIO2 D2/GPIO3 D3/GPIO4 D4/GPIO5 D5/GPIO6 D6/GPIO43
Used:  SDA=GPIO8 (D9)  SCL=GPIO7 (D8)  buzzer=GPIO44 (D7)  motor=GPIO9 (D10)
       button=GPIO4 (D3)  LED=GPIO5 (D4)  battery sense=GPIO1 (D0)
(firmware/sdkconfig.defaults.xiao_esp32s3 sets the same pins)
The 15.24 mm spacing of the XIAO's two pin rows is assumed (0.6"; the XIAO is 21 x 17.8 mm
wide): check it with a 1:1 print before ordering (see README.md).
"""
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = "/usr/share/kicad/footprints/"
OUT = os.path.join(HERE, "worker_safety_carrier.kicad_pcb")
W, H = 46.0, 37.0                 # board size, mm
OX, OY = 100.0, 80.0              # board origin on the KiCad sheet
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


board = pcbnew.CreateEmptyBoard()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(MM(0.2))
nc.SetTrackWidth(MM(0.25))
nc.SetViaDiameter(MM(0.6))
nc.SetViaDrill(MM(0.3))
ds.m_MinClearance = MM(0.15)
ds.m_TrackMinWidth = MM(0.15)
ds.m_ViasMinSize = MM(0.5)
ds.m_MinThroughDrill = MM(0.3)
ds.m_CopperEdgeClearance = MM(0.3)
ds.m_HoleClearance = MM(0.25)
ds.SetAuxOrigin(pcbnew.VECTOR2I(MM(OX), MM(OY + H)))   # placement origin: bottom-left corner

NETS = {}


def net(name):
    if name not in NETS:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        NETS[name] = n
    return NETS[name]


PARTS = {}      # ref -> footprint
BOM = []        # (ref, value, footprint, part, note)


def place(ref, lib, name, x, y, rot, value, pins, part="", note=""):
    fp = pcbnew.FootprintLoad(LIB + lib + ".pretty", name)
    assert fp is not None, (lib, name)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetVisible(False)      # drawn by place_labels() instead
    fp.Value().SetVisible(False)
    board.Add(fp)
    for pad in fp.Pads():
        n = pins.get(pad.GetNumber())
        if n:
            pad.SetNet(net(n))
    PARTS[ref] = fp
    BOM.append((ref, value, f"{lib}:{name}", part, note))
    return fp


def xiao(ref, x0, y_top, pins_top, pins_bottom):
    """XIAO on headers: two rows of 7 PTH pads, 2.54 mm pitch, rows 15.24 mm apart.
    x0 = first pad (the USB end), y_top = top row."""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("WorkerSafety", "Seeed_XIAO_ESP32S3_THT"))
    fp.SetReference(ref)
    fp.SetValue("XIAO ESP32S3")
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    fp.SetPosition(P(x0, y_top))
    names = [(f"T{i + 1}", i * 2.54, 0.0, n) for i, n in enumerate(pins_top)] + \
            [(f"B{i + 1}", i * 2.54, 15.24, n) for i, n in enumerate(pins_bottom)]
    for num, dx, dy, n in names:
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT if num in ("T1", "B1") else pcbnew.PAD_SHAPE_CIRCLE)
        pad.SetSize(pcbnew.VECTOR2I(MM(1.7), MM(1.7)))
        pad.SetDrillSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
        pad.SetLayerSet(pad.PTHMask())
        pad.SetPos0(pcbnew.VECTOR2I(MM(dx), MM(dy)))      # KiCad 7: saved position is relative
        pad.SetPosition(P(x0 + dx, y_top + dy))
        fp.Add(pad)
        if n:
            pad.SetNet(net(n))
    PARTS[ref] = fp
    BOM.append((ref, "Seeed XIAO ESP32S3", "custom: 2 x 7 pins, 2.54 mm, rows 15.24 mm apart",
                "Seeed Studio XIAO ESP32S3 + two 1x7 2.54 mm pin headers", "solder headers to the XIAO"))
    return fp


def pad_xy(ref, num):
    for pad in PARTS[ref].Pads():
        if pad.GetNumber() == num:
            p = pad.GetPosition()
            return (round(pcbnew.ToMM(p.x) - OX, 3), round(pcbnew.ToMM(p.y) - OY, 3))
    raise KeyError((ref, num))


def track(netname, pts, w=0.25, layer=pcbnew.F_Cu):
    pts = [pad_xy(*p) if isinstance(p[0], str) else p for p in pts]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x1, y1))
        t.SetEnd(P(x2, y2))
        t.SetWidth(MM(w))
        t.SetLayer(layer)
        t.SetNet(net(netname))
        board.Add(t)


def via(netname, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y))
    v.SetWidth(MM(0.6))
    v.SetDrill(MM(0.3))
    v.SetNet(net(netname))
    board.Add(v)


def text(s, x, y, size=0.9, layer=pcbnew.F_SilkS, angle=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    t.SetTextAngleDegrees(angle)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def silk_rect(x1, y1, x2, y2, layer=pcbnew.F_SilkS, w=0.15):
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(layer)
        s.SetWidth(MM(w))
        board.Add(s)


def outline(r=2.0):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        board.Add(s)

    def arc(c, start, mid, end):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(P(*start), P(*mid), P(*end))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        board.Add(s)

    k = r * (1 - 0.70710678)
    seg((r, 0), (W - r, 0))
    seg((W, r), (W, H - r))
    seg((W - r, H), (r, H))
    seg((0, H - r), (0, r))
    arc(None, (W - r, 0), (W - k, k), (W, r))
    arc(None, (W, H - r), (W - k, H - k), (W - r, H))
    arc(None, (r, H), (k, H - k), (0, H - r))
    arc(None, (0, r), (k, k), (r, 0))


def zone(layer):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((0.2, 0.2), (W - 0.2, 0.2), (W - 0.2, H - 0.2), (0.2, H - 0.2)):
        o.Append(MM(OX + x), MM(OY + y))
    z.SetMinThickness(MM(0.25))
    z.SetLocalClearance(MM(0.3))
    z.SetThermalReliefGap(MM(0.3))
    z.SetThermalReliefSpokeWidth(MM(0.45))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)


# --------------------------------------------------------------------------- placement
outline()
xiao("U1", 3.5, 3.6,
     ["", "GND", "+3V3", "MOT_GPIO", "SDA", "SCL", "BUZ_GPIO"],          # 5V, GND, 3V3, D10, D9, D8, D7
     ["VBAT_SENSE", "", "", "BTN", "LED_GPIO", "", ""])                 # D0 .. D6

R_FP, C_FP = ("Resistor_SMD", "R_0805_2012Metric"), ("Capacitor_SMD", "C_0805_2012Metric")
HDR = "Connector_PinHeader_2.54mm"

# GY-521 pin order is VCC GND SCL SDA XDA XCL AD0 INT, left to right with its header at the
# bottom (component side up). Here the module lies below its header, i.e. turned 180 degrees,
# so VCC is at the RIGHT end: J2 is rotated so that pin 1 is at x = 43.98.
place("J2", HDR, "PinHeader_1x08_P2.54mm_Vertical", 43.98, 3.0, 270, "GY-521 (MPU6050)",
      {"1": "+3V3", "2": "GND", "3": "SCL", "4": "SDA"}, "GY-521 MPU6050 module (8-pin header)",
      "solder the module's own header into these holes, VCC in the pad marked VCC; XDA, XCL, AD0, INT unused")
for g in list(PARTS["J2"].GraphicalItems()):      # its outline would hide the pin labels; the module covers it
    if g.GetLayer() == pcbnew.F_SilkS:
        PARTS["J2"].Remove(g)
place("J3", HDR, "PinHeader_1x04_P2.54mm_Vertical", 23.0, 7.0, 0, "MAX30102",
      {"1": "+3V3", "2": "GND", "3": "SCL", "4": "SDA"}, "1x4 2.54 mm header or wires",
      "to a MAX30102 module on a short cable (VIN, GND, SCL, SDA)")
place("C1", *C_FP, 9.8, 6.4, 270, "10uF", {"1": "+3V3", "2": "GND"}, "10 uF 10 V X5R 0805")
place("C2", *C_FP, 27.5, 6.2, 0, "100nF", {"1": "+3V3", "2": "GND"}, "100 nF 0805")

# buzzer driver (under the GY-521 module); its GPIO lane runs at y = 8.27
place("R1", *R_FP, 36.5, 8.27, 0, "100", {"1": "BUZ_GPIO", "2": "BUZ_G"}, "100 ohm 0805")
place("R2", *R_FP, 37.2, 10.7, 180, "100k", {"1": "BUZ_G", "2": "GND"}, "100 kohm 0805")
place("Q1", "Package_TO_SOT_SMD", "SOT-23", 41.0, 8.3, 0, "AO3400A",
      {"1": "BUZ_G", "2": "GND", "3": "BUZ_N"}, "AO3400A N-MOSFET SOT-23 (G=1, S=2, D=3)")
place("D1", "Diode_SMD", "D_SOD-123", 44.3, 8.4, 270, "1N4148W", {"1": "+3V3", "2": "BUZ_N"}, "1N4148W SOD-123")
# motor driver; its GPIO lane runs at y = 10.81
place("R3", *R_FP, 36.5, 14.6, 0, "100", {"1": "MOT_GPIO", "2": "MOT_G"}, "100 ohm 0805")
place("R4", *R_FP, 37.2, 17.0, 180, "100k", {"1": "MOT_G", "2": "GND"}, "100 kohm 0805")
place("Q2", "Package_TO_SOT_SMD", "SOT-23", 41.0, 14.8, 0, "AO3400A",
      {"1": "MOT_G", "2": "GND", "3": "MOT_N"}, "AO3400A N-MOSFET SOT-23 (G=1, S=2, D=3)")
place("D2", "Diode_SMD", "D_SOD-123", 41.5, 18.6, 0, "1N4148W", {"1": "+3V3", "2": "MOT_N"}, "1N4148W SOD-123")
place("J7", HDR, "PinHeader_1x02_P2.54mm_Vertical", 39.0, 21.6, 90, "MOTOR",
      {"1": "+3V3", "2": "MOT_N"}, "2 solder holes (motor wires)", "coin vibration motor: red to +")

# battery
place("R7", *R_FP, 6.8, 21.6, 0, "220k", {"1": "VBAT_SENSE", "2": "BAT_SW"}, "220 kohm 0805")
place("R8", *R_FP, 3.8, 23.6, 270, "220k", {"1": "VBAT_SENSE", "2": "GND"}, "220 kohm 0805")
place("C3", *C_FP, 1.4, 23.6, 270, "100nF", {"1": "VBAT_SENSE", "2": "GND"}, "100 nF 0805")
place("J6", HDR, "PinHeader_1x02_P2.54mm_Vertical", 6.6, 25.8, 90, "TO XIAO BAT",
      {"1": "BAT_SW", "2": "GND"}, "2 solder holes", "two short wires to the XIAO's BAT+ / BAT- pads underneath")
place("J5", HDR, "PinHeader_1x03_P2.54mm_Vertical", 10.4, 29.6, 0, "POWER",
      {"1": "BAT_SW", "2": "BAT_IN"}, "SPDT slide switch 2.54 mm pitch (middle pin = battery), or a jumper 1-2",
      "ON = middle pin connected to pin 1")
place("J4", "Connector_JST", "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", 3.8, 30.4, 0, "BATTERY",
      {"1": "BAT_IN", "2": "GND"}, "JST S2B-PH-K-S (side entry)",
      "CHECK the battery's wire colours: red must go to the + pin")

# button, LED
place("SW1", "Button_Switch_THT", "SW_PUSH_6mm", 15.0, 26.6, 0, "BUTTON", {"1": "BTN", "2": "GND"},
      "6 x 6 mm tactile switch, through-hole")
place("R5", *R_FP, 17.0, 23.4, 0, "10k", {"1": "BTN", "2": "+3V3"}, "10 kohm 0805")
place("R6", *R_FP, 25.0, 22.5, 0, "470", {"1": "LED_GPIO", "2": "LED_A"}, "470 ohm 0805")
place("LED1", "LED_SMD", "LED_0805_2012Metric", 28.6, 22.5, 180, "LED", {"1": "GND", "2": "LED_A"},
      "LED 0805 (any colour)")

# buzzer
place("BZ1", "Buzzer_Beeper", "Buzzer_12x9.5RM7.6", 35.7, 30.0, 0, "BUZZER", {"1": "+3V3", "2": "BUZ_N"},
      "12 mm active buzzer, 3 V (pins 7.6 mm apart)", "longer leg / + mark to the + pad")

# --------------------------------------------------------------------------- routing
# F.Cu carries most signals; B.Cu carries the 3V3 distribution, two GPIO lanes and BUZ_N.
# Both layers are filled with GND afterwards.
V3, PWR = "+3V3", 0.4
# 3V3: top lane to J3 and the GY-521, local decoupling, then down under the XIAO on B.Cu
track(V3, [("U1", "T3"), (8.58, 1.4), (23.0, 1.4), (43.98, 1.4), ("J2", "1")], PWR)
track(V3, [(23.0, 1.4), ("J3", "1")], PWR)
track(V3, [("U1", "T3"), (8.58, 5.45), ("C1", "1")], PWR)
track(V3, [("J3", "1"), (26.55, 7.0), ("C2", "1")], PWR)
track(V3, [("U1", "T3"), (8.58, 5.0), (7.31, 5.0), (7.31, 21.0)], 0.3, pcbnew.B_Cu)
track(V3, [(7.31, 21.0), (19.2, 21.0), (35.7, 21.0), ("J7", "1")], PWR, pcbnew.B_Cu)
track(V3, [(35.7, 21.0), ("BZ1", "1")], PWR, pcbnew.B_Cu)
track(V3, [("R5", "2"), (19.2, 23.4)], 0.3)
via(V3, 19.2, 23.4)
track(V3, [(19.2, 23.4), (19.2, 21.0)], 0.3, pcbnew.B_Cu)
track(V3, [("J2", "1"), (43.98, 4.6), (44.3, 5.0), ("D1", "1")], 0.3)
track(V3, [("D2", "1"), (39.0, 19.6), ("J7", "1")], 0.3)

# I2C: SCL on the upper lane, SDA on the lower one, both through J3 to the GY-521. SCL
# crosses under SDA on B.Cu to reach its pin, which is right of SDA's.
track("SCL", [("U1", "T6"), (16.2, 12.08), ("J3", "3"), (31.28, 12.08)])
via("SCL", 31.28, 12.08)
track("SCL", [(31.28, 12.08), (31.28, 13.3), (38.9, 13.3), ("J2", "3")], 0.25, pcbnew.B_Cu)
track("SDA", [("U1", "T5"), (13.66, 14.62), ("J3", "4"), (33.82, 14.62), (33.82, 4.6), (36.36, 4.6), ("J2", "4")])

# buzzer: GPIO44 on a B.Cu lane (between J3 pins 1 and 2) to the driver under the module
track("BUZ_GPIO", [("U1", "T7"), (18.74, 8.27), (34.6, 8.27)], 0.25, pcbnew.B_Cu)
via("BUZ_GPIO", 34.6, 8.27)
track("BUZ_GPIO", [(34.6, 8.27), ("R1", "1")])
track("BUZ_G", [("R1", "2"), (38.6, 8.27), (38.6, 7.35), ("Q1", "1")])
track("BUZ_G", [(38.6, 8.27), ("R2", "1")])
track("BUZ_N", [("Q1", "3"), (42.9, 8.3), (42.9, 10.05), ("D1", "2"), (44.95, 10.05), (44.95, 11.3)], 0.4)
via("BUZ_N", 44.95, 11.3)
track("BUZ_N", [(44.95, 11.3), (44.95, 30.0), ("BZ1", "2")], 0.4, pcbnew.B_Cu)

# motor: GPIO9 on a B.Cu lane (between J3 pins 2 and 3)
track("MOT_GPIO", [("U1", "T4"), (11.12, 10.81), (34.6, 10.81)], 0.25, pcbnew.B_Cu)
via("MOT_GPIO", 34.6, 10.81)
track("MOT_GPIO", [(34.6, 10.81), (34.6, 14.6), ("R3", "1")])
track("MOT_G", [("R3", "2"), (38.6, 14.6), (38.6, 13.85), ("Q2", "1")])
track("MOT_G", [(38.6, 14.6), ("R4", "1")])
track("MOT_N", [("Q2", "3"), (43.15, 14.8), ("D2", "2"), (41.54, 20.0), ("J7", "2")], 0.4)

# button, LED, battery
track("BTN", [("U1", "B4"), (11.12, 23.4), (15.0, 23.4), ("R5", "1")])
track("BTN", [(15.0, 23.4), ("SW1", "1")])
track("BTN", [(15.0, 26.6), (21.5, 26.6)])          # the switch's second "1" pad
track("LED_GPIO", [("U1", "B5"), (13.66, 20.2), (24.088, 20.2), ("R6", "1")])
track("LED_A", [("R6", "2"), ("LED1", "2")])
track("VBAT_SENSE", [("U1", "B1"), (3.5, 21.6), (3.8, 21.9), ("R8", "1")])
track("VBAT_SENSE", [(3.8, 21.9), (3.8, 21.6), ("R7", "1")])
track("VBAT_SENSE", [("R8", "1"), ("C3", "1")])
track("BAT_SW", [("R7", "2"), (7.7, 23.0), (6.6, 24.2), ("J6", "1"), (6.6, 28.1), (10.4, 28.1), ("J5", "1")], 0.4)
track("BAT_IN", [("J4", "1"), (3.8, 29.0), (8.6, 29.0), (8.6, 32.14), ("J5", "2")], 0.5)

# GND vias next to the SMD ground pads
for r, n, x, y in (("C1", "2", 9.8, 8.6), ("C2", "2", 28.45, 7.4), ("R2", "2", 36.288, 12.0),
                   ("Q1", "2", 40.06, 10.5), ("R4", "2", 36.288, 18.3), ("Q2", "2", 40.06, 17.0),
                   ("R8", "2", 3.8, 25.7), ("C3", "2", 1.4, 25.7), ("LED1", "1", 30.8, 22.5)):
    track("GND", [(r, n), (x, y)], 0.4)
    via("GND", x, y)
for x, y in ((1.5, 1.5), (1.3, 35.6), (33.0, 35.6), (22.4, 18.6), (31.5, 25.6)):
    via("GND", x, y)          # stitching between the two ground pours

# --------------------------------------------------------------------------- silkscreen
def rel_box(b, grow=0.0):
    return (pcbnew.ToMM(b.GetX()) - OX - grow, pcbnew.ToMM(b.GetY()) - OY - grow,
            pcbnew.ToMM(b.GetRight()) - OX + grow, pcbnew.ToMM(b.GetBottom()) - OY + grow)


def silk_obstacles(side):
    """Everything a label on `side` (F_SilkS or B_SilkS) must not cover: pads, vias, silkscreen."""
    cu = pcbnew.F_Cu if side == pcbnew.F_SilkS else pcbnew.B_Cu
    obs = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.IsOnLayer(cu):
                obs.append(("box", rel_box(pad.GetBoundingBox(), 0.25)))
        for g in fp.GraphicalItems():
            if g.GetLayer() != side:
                continue
            if hasattr(g, "GetShape") and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                c = g.GetCenter()
                obs.append(("ring", (pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY,
                                     pcbnew.ToMM(g.GetRadius()), pcbnew.ToMM(g.GetWidth()) / 2 + 0.25)))
            else:
                obs.append(("box", rel_box(g.GetBoundingBox(), 0.25)))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            obs.append(("box", rel_box(t.GetBoundingBox(), 0.15)))
    for d in board.GetDrawings():
        if d.GetLayer() == side:
            obs.append(("box", rel_box(d.GetBoundingBox(), 0.25)))
    return obs


def overlap(box, obs):
    x1, y1, x2, y2 = box
    m = 0.6                                  # silk-to-edge margin, mm
    if x1 < m or y1 < m or x2 > W - m or y2 > H - m:
        return 1e6
    for cx, cy in ((2.0, 2.0), (W - 2.0, 2.0), (2.0, H - 2.0), (W - 2.0, H - 2.0)):   # rounded corners
        nx, ny = min(max(cx, x1), x2), min(max(cy, y1), y2)
        if (nx < 2.0 or nx > W - 2.0) and (ny < 2.0 or ny > H - 2.0) and ((nx - cx) ** 2 + (ny - cy) ** 2) ** 0.5 > 2.0 - m:
            return 1e6
    total = 0.0
    for kind, o in obs:
        if kind == "box":
            dx = min(x2, o[2]) - max(x1, o[0])
            dy = min(y2, o[3]) - max(y1, o[1])
            if dx > 0 and dy > 0:
                total += dx * dy + 0.01
        else:
            cx, cy, r, t = o
            nx, ny = min(max(cx, x1), x2), min(max(cy, y1), y2)
            near = ((nx - cx) ** 2 + (ny - cy) ** 2) ** 0.5
            far = max(((px - cx) ** 2 + (py - cy) ** 2) ** 0.5 for px in (x1, x2) for py in (y1, y2))
            if near <= r + t and far >= r - t:
                total += 1.0
    return total


def anchor_box(a):
    if isinstance(a, str):                            # footprint
        return rel_box(PARTS[a].GetBoundingBox(False, False)), True
    if isinstance(a[0], str):                         # (ref, pad number)
        for pad in PARTS[a[0]].Pads():
            if pad.GetNumber() == a[1]:
                return rel_box(pad.GetBoundingBox()), False
        raise KeyError(a)
    return (a[0], a[1], a[0], a[1]), True             # point


def place_labels(labels, size=0.8, side=pcbnew.F_SilkS):
    """Put each (anchor, text) label where it covers no pad, via or other silkscreen: the usual
    spots next to the anchor first (above, below, beside, rotated beside), then the nearest free
    spot. A pad anchor (polarity marks) only gets spots above, below or left of that pad."""
    obs = silk_obstacles(side)
    for anchor, s in labels:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetLayer(side)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(0.15))
        t.SetPosition(P(0, 0))
        if side == pcbnew.B_SilkS:
            t.SetMirrored(True)
        bx = rel_box(t.GetBoundingBox())
        w, h = bx[2] - bx[0], bx[3] - bx[1]
        (x1, y1, x2, y2), roam = anchor_box(anchor)
        mx, my, g = (x1 + x2) / 2, (y1 + y2) / 2, 0.3

        def box(cx, cy, a):
            hw, hh = (w / 2, h / 2) if a == 0 else (h / 2, w / 2)
            return (cx - hw, cy - hh, cx + hw, cy + hh)

        above, below, left = (mx, y1 - g - h / 2, 0), (mx, y2 + g + h / 2, 0), (x1 - g - w / 2, my, 0)
        if roam:
            preferred = [above, below, (x2 + g + w / 2, my, 0), left,
                         (x2 + g + h / 2, my, 90), (x1 - g - h / 2, my, 90),
                         (x1 + w / 2, y1 - g - h / 2, 0), (x2 - w / 2, y1 - g - h / 2, 0),
                         (x1 + w / 2, y2 + g + h / 2, 0), (x2 - w / 2, y2 + g + h / 2, 0), (mx, my, 0)]
        elif isinstance(anchor[0], str):
            preferred = [above, below, left]
        else:
            preferred = [(mx, my, 0)]
        best = next((c for c in preferred if overlap(box(*c), obs) == 0), None)
        if best is None and roam:              # nearest free spot within 6 mm
            grid = [(mx + i * 0.25, my + j * 0.25, a) for i in range(-24, 25) for j in range(-24, 25) for a in (0, 90)]
            grid.sort(key=lambda c: (c[0] - mx) ** 2 + (c[1] - my) ** 2 + (0.5 if c[2] else 0))
            best = next((c for c in grid if overlap(box(*c), obs) == 0), None)
        if best is None:
            best = min(preferred, key=lambda c: overlap(box(*c), obs))
            print(f"warning: label {s!r} overlaps other items")
        if os.environ.get("PRINT_LABELS"):
            print(f"  {s!r:40} at ({best[0]:.2f}, {best[1]:.2f}) {best[2]} deg")
        t.SetPosition(P(best[0], best[1]))
        t.SetTextAngleDegrees(best[2])
        board.Add(t)
        obs.append(("box", box(*best)))


def silk_lines(*pts, w=0.15):
    for a, b in zip(pts, pts[1:]):
        sh = pcbnew.PCB_SHAPE(board)
        sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sh.SetStart(P(*a))
        sh.SetEnd(P(*b))
        sh.SetLayer(pcbnew.F_SilkS)
        sh.SetWidth(MM(w))
        board.Add(sh)


# XIAO outline (21 x 17.8 mm; the right edge is drawn 0.25 mm in so it clears J3's outline)
silk_lines((0.62, 19.2), (0.62, 2.32), (21.37, 2.32), (21.37, 20.12), (2.6, 20.12))   # gap for C3's label
text("U1  XIAO ESP32S3", 11.12, 17.0, 1.0)
text("USB-C", 1.9, 11.2, 0.8, angle=90)
# GY-521 outline: sides and bottom only (its header row is the top), with a gap around D2
silk_lines((24.6, 4.7), (24.6, 18.0), (38.6, 18.0), w=0.12)
silk_lines((44.0, 18.0), (45.6, 18.0), (45.6, 4.7), w=0.12)
text("GY-521 above", 30.0, 16.6, 0.8)
text("Worker Safety v1", 21.0, 35.6, 0.8)
place_labels([(("J4", "1"), "+"), (("J7", "1"), "+")], size=1.0)     # the buzzer footprint has its own
place_labels([(("J2", "1"), "VCC"), (("J2", "2"), "GND"), (("J2", "3"), "SCL"), (("J2", "4"), "SDA")])
place_labels([("C3", "C3"), ("R8", "R8"), ("R7", "R7"),          # crowded corner first
              ("J2", "J2"), ("J3", "J3 MAX30102"), ("J4", "BAT"), ("J5", "J5 POWER"),
              ("J6", "J6 XIAO BAT"), ("J7", "MOTOR"), ("SW1", "SW1 OK"), ("BZ1", "BZ1"),
              ("LED1", "LED1"), ("Q1", "Q1"), ("Q2", "Q2"), ("D1", "D1"), ("D2", "D2"),
              ("R1", "R1"), ("R2", "R2"), ("R3", "R3"), ("R4", "R4"), ("R5", "R5"), ("R6", "R6"),
              ("C1", "C1"), ("C2", "C2")])
place_labels([((26.0, 34.4), "github.com/chaithr45/Snehitha_Proj"), ((26.0, 33.0), "Worker Safety carrier v1")],
             side=pcbnew.B_SilkS)

# scale bar for the 1:1 print (drawing layer only: not in the Gerbers)
sb = pcbnew.PCB_SHAPE(board)
sb.SetShape(pcbnew.SHAPE_T_SEGMENT)
sb.SetStart(P(0, H + 4))
sb.SetEnd(P(40, H + 4))
sb.SetLayer(pcbnew.Dwgs_User)
sb.SetWidth(MM(0.3))
board.Add(sb)
for x in (0, 10, 20, 30, 40):
    tick = pcbnew.PCB_SHAPE(board)
    tick.SetShape(pcbnew.SHAPE_T_SEGMENT)
    tick.SetStart(P(x, H + 3))
    tick.SetEnd(P(x, H + 5))
    tick.SetLayer(pcbnew.Dwgs_User)
    tick.SetWidth(MM(0.3))
    board.Add(tick)
text("40 mm when printed at 100 % (actual size). Board 46 x 37 mm.", 20.0, H + 7, 1.2, pcbnew.Dwgs_User)
text("Lay the XIAO on its pin row over U1: every pin must sit on a pad.", 20.0, H + 9.5, 1.2, pcbnew.Dwgs_User)

zone(pcbnew.F_Cu)
zone(pcbnew.B_Cu)
pcbnew.SaveBoard(OUT, board)
# The zone filler needs a board loaded from disk (project and connectivity set up)
board = pcbnew.LoadBoard(OUT)
board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)

with open(os.path.join(HERE, "bom.csv"), "w") as f:
    f.write("Reference,Value,Footprint,Part,Note\n")
    for row in BOM:
        f.write(",".join('"' + str(c).replace('"', "'") + '"' for c in row) + "\n")
print("wrote", OUT)

if __name__ == "__main__" and os.environ.get("PRINT_PADS"):
    for ref, fp in PARTS.items():
        print(ref, [(p.GetNumber(), pad_xy(ref, p.GetNumber())) for p in fp.Pads()])
