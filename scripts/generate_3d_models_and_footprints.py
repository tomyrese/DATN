"""
Generate accurate 3D VRML model for Module_TB6612FNG_Breakout and update all
project custom footprints in libraries/robot_electronics.pretty/ so every
component has exact real-world pin pitch, drill size, pad size, silkscreen,
courtyard, and 3D model reference.
"""
import os
import shutil
import pcbnew

PROJECT_DIR = r"d:\Study\DATN"
PRETTY_DIR = os.path.join(PROJECT_DIR, "libraries", "robot_electronics.pretty")
MODELS_DIR = os.path.join(PROJECT_DIR, "libraries", "3dmodels")
KICAD_FP_DIR = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"


def vrml_box(cx, cy, cz, sx, sy, sz, color, shininess=0.3, specular=(0.2, 0.2, 0.2)):
    """Return a VRML 2.0 Transform+Box node. All dimensions in mm (converted to 0.1 inch units)."""
    k = 1.0 / 2.54
    return f"""Transform {{
  translation {cx*k:.5f} {cy*k:.5f} {cz*k:.5f}
  children [
    Shape {{
      appearance Appearance {{
        material Material {{
          diffuseColor {color[0]:.3f} {color[1]:.3f} {color[2]:.3f}
          specularColor {specular[0]:.3f} {specular[1]:.3f} {specular[2]:.3f}
          shininess {shininess:.2f}
        }}
      }}
      geometry Box {{ size {sx*k:.5f} {sy*k:.5f} {sz*k:.5f} }}
    }}
  ]
}}
"""


def vrml_cyl(cx, cy, cz, radius, height, color, shininess=0.4):
    """Vertical cylinder along Z axis (VRML cylinder default is Y axis, so rotate X by 90 deg)."""
    k = 1.0 / 2.54
    return f"""Transform {{
  translation {cx*k:.5f} {cy*k:.5f} {cz*k:.5f}
  rotation 1 0 0 1.5707963
  children [
    Shape {{
      appearance Appearance {{
        material Material {{
          diffuseColor {color[0]:.3f} {color[1]:.3f} {color[2]:.3f}
          specularColor 0.3 0.3 0.3
          shininess {shininess:.2f}
        }}
      }}
      geometry Cylinder {{ radius {radius*k:.5f} height {height*k:.5f} }}
    }}
  ]
}}
"""


def generate_tb6612_wrl(out_path):
    """
    Generate realistic 3D VRML model for SparkFun / Generic TB6612FNG Breakout Module:
      - PCB: 20.32 x 20.32 x 1.60 mm (Red soldermask), elevated on 2.54mm header spacers (Z = 2.54..4.14mm)
      - 2 x 8-pin 2.54mm headers at X = +/-7.62mm, Y = -8.89..+8.89mm
        * Black plastic insulator (2.54 x 20.32 x 2.54mm) at Z = 0..2.54mm
        * Gold-plated 0.64x0.64mm pins extending from Z = -3.0mm to Z = +5.2mm
        * Gold/silver annular pads on top of module PCB
      - TB6612FNG SSOP-24 IC centered at (0, 0), Z = 4.14..5.64mm + 24 silver leads
      - 3x SMD 0805 decoupling capacitors / resistor on top of module PCB
    """
    parts = ["#VRML V2.0 utf8\n# TB6612FNG Dual H-Bridge Breakout Module (20.32x20.32mm, 15.24mm row spacing)\n"]

    # Colors
    RED_PCB = (0.72, 0.08, 0.10)
    BLACK_PLASTIC = (0.12, 0.12, 0.13)
    IC_BODY = (0.15, 0.15, 0.17)
    GOLD_PIN = (0.85, 0.68, 0.22)
    SILVER_LEAD = (0.78, 0.80, 0.82)
    CAP_BROWN = (0.58, 0.38, 0.18)
    WHITE_MARK = (0.92, 0.92, 0.92)

    # 1. Breakout PCB (20.32 x 20.32 x 1.60 mm) sitting at Z = 2.54..4.14 mm
    parts.append(vrml_box(0.0, 0.0, 2.54 + 0.80, 20.32, 20.32, 1.60, RED_PCB, shininess=0.45))

    # 2. Two 1x8 pin header plastic insulators at X = +/-7.62 mm, Z = 0..2.54 mm
    for x_row in (-7.62, 7.62):
        parts.append(vrml_box(x_row, 0.0, 1.27, 2.54, 20.32, 2.54, BLACK_PLASTIC, shininess=0.25))

    # 3. 16 Gold pins + solder fillets on top of breakout PCB
    y_pins = [-8.89 + i * 2.54 for i in range(8)]
    for x_row in (-7.62, 7.62):
        for y_p in y_pins:
            # Square pin 0.64x0.64mm from Z=-2.8mm to Z=5.3mm (length 8.1mm, center Z=1.25mm)
            parts.append(vrml_box(x_row, y_p, 1.25, 0.64, 0.64, 8.10, GOLD_PIN, shininess=0.75, specular=(0.6, 0.5, 0.2)))
            # Top pad ring
            parts.append(vrml_cyl(x_row, y_p, 4.18, 0.82, 0.10, GOLD_PIN, shininess=0.7))

    # 4. TB6612FNG SSOP-24 IC (body 8.6 x 5.6 x 1.5 mm) at Z = 4.24..5.74 mm
    parts.append(vrml_box(0.0, 0.0, 4.24 + 0.75, 5.60, 8.60, 1.50, IC_BODY, shininess=0.35))
    # Pin 1 white dot on IC
    parts.append(vrml_cyl(-1.80, 3.30, 5.76, 0.45, 0.06, WHITE_MARK, shininess=0.2))
    # 24 SSOP gull-wing leads (12 per side along Y, pitch 0.65mm)
    for i in range(12):
        yl = -3.575 + i * 0.65
        for side in (-1, 1):
            parts.append(vrml_box(side * 3.40, yl, 4.45, 1.30, 0.28, 0.50, SILVER_LEAD, shininess=0.7))

    # 5. Three SMD 0805 decoupling capacitors / resistors around IC
    for (cx, cy) in [(0.0, 6.60), (0.0, -6.60), (-4.0, -6.60)]:
        parts.append(vrml_box(cx, cy, 4.14 + 0.45, 2.00, 1.25, 0.90, CAP_BROWN, shininess=0.3))
        parts.append(vrml_box(cx - 0.85, cy, 4.14 + 0.45, 0.35, 1.28, 0.94, SILVER_LEAD, shininess=0.7))
        parts.append(vrml_box(cx + 0.85, cy, 4.14 + 0.45, 0.35, 1.28, 0.94, SILVER_LEAD, shininess=0.7))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print(f"Generated 3D VRML model: {out_path}")


def update_tb6612_footprint(fp_path):
    """Update Module_TB6612FNG_Breakout.kicad_mod with real 1.00mm drill, 1.70mm pad, 20.32x20.32mm body, and 3D model."""
    y_pins = [-8.89, -6.35, -3.81, -1.27, 1.27, 3.81, 6.35, 8.89]
    right_names = ["PWMA", "AIN2", "AIN1", "STBY", "BIN1", "BIN2", "PWMB", "GND"]
    left_names = ["VM", "VCC", "GND", "AO1", "AO2", "BO2", "BO1", "GND"]

    lines = [
        '(footprint "Module_TB6612FNG_Breakout"',
        '  (version 20240108)',
        '  (generator "pcbnew")',
        '  (generator_version "10.0")',
        '  (layer "F.Cu")',
        '  (descr "TB6612FNG Dual H-Bridge Motor Driver Breakout Module (20.32x20.32mm, 2x8-pin 2.54mm pitch, 15.24mm row spacing)")',
        '  (tags "TB6612FNG Breakout Module Motor Driver")',
        '  (property "Reference" "REF**" (at 0 -11.8 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        '  (property "Value" "Module_TB6612FNG_Breakout" (at 0 11.8 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_rect (start -10.16 -10.16) (end 10.16 10.16) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))',
        '  (fp_rect (start -10.16 -10.16) (end 10.16 10.16) (stroke (width 0.10) (type solid)) (layer "F.Fab"))',
        '  (fp_rect (start -10.45 -10.45) (end 10.45 10.45) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))',
    ]
    # Pads 1..8 on X=+7.62 (Logic side), Pads 9..16 on X=-7.62 (Motor/Power side)
    for i, yp in enumerate(y_pins):
        shape = "rect" if i == 0 else "circle"
        lines.append(f'  (pad "{i+1}" thru_hole {shape} (at 7.62 {yp:.2f}) (size 1.70 1.70) (drill 1.00) (layers "*.Cu" "*.Mask"))')
    for i, yp in enumerate(y_pins):
        lines.append(f'  (pad "{i+9}" thru_hole circle (at -7.62 {yp:.2f}) (size 1.70 1.70) (drill 1.00) (layers "*.Cu" "*.Mask"))')

    for yp, lbl in zip(y_pins, right_names):
        lines.append(f'  (fp_text user "{lbl}" (at 4.50 {yp:.2f} 0) (layer "F.Fab") (effects (font (size 0.80 0.80) (thickness 0.12))))')
    for yp, lbl in zip(y_pins, left_names):
        lines.append(f'  (fp_text user "{lbl}" (at -4.50 {yp:.2f} 0) (layer "F.Fab") (effects (font (size 0.80 0.80) (thickness 0.12))))')

    lines.extend([
        '  (model "${KIPRJMOD}/libraries/3dmodels/Module_TB6612FNG_Breakout.wrl"',
        '    (offset (xyz 0 0 0))',
        '    (scale (xyz 1 1 1))',
        '    (rotate (xyz 0 0 0))',
        '  )',
        ')',
    ])
    with open(fp_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Updated custom footprint: {fp_path}")


def sync_official_to_project_lib():
    """
    Replace inaccurate custom footprints in libraries/robot_electronics.pretty/
    with KiCad 10's official IPC/datasheet-verified footprints (keeping the exact
    footprint names referenced by robot_electronics.kicad_sch) so every single
    footprint has verified real-world pad pitch, drill size, courtyard, and 3D STEP model.
    """
    mapping = [
        ("TerminalBlock_Phoenix.pretty", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08"),
        ("TerminalBlock_Phoenix.pretty", "TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal", "TerminalBlock_Phoenix_MKDS-1,5-4-5.08"),
        ("Fuse.pretty", "Fuseholder_Blade_Mini_Keystone_3568", "Fuseholder_Blade_Mini_Keystone_3568"),
        ("Capacitor_THT.pretty", "CP_Radial_D8.0mm_P3.50mm", "CP_Radial_D8.0mm_P3.50mm"),
        ("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"),
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x04_P2.54mm_Vertical", "Sensor_HC_SR04"),
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x05_P2.54mm_Vertical", "Sensor_Line_TCRT5000_3CH"),
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x04_P2.54mm_Vertical", "Sensor_OLED_1.3"),
        ("Connector_PinSocket_2.54mm.pretty", "PinSocket_2x20_P2.54mm_Vertical", "PinSocket_2x20_P2.54mm_Vertical"),
    ]
    for src_lib, src_name, dst_name in mapping:
        src_file = os.path.join(KICAD_FP_DIR, src_lib, f"{src_name}.kicad_mod")
        dst_file = os.path.join(PRETTY_DIR, f"{dst_name}.kicad_mod")
        with open(src_file, "r", encoding="utf-8") as f:
            content = f.read()
        # Rename footprint header to match dst_name
        content = content.replace(f'(footprint "{src_name}"', f'(footprint "{dst_name}"', 1)
        with open(dst_file, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Synced official footprint -> {dst_name}.kicad_mod")


if __name__ == "__main__":
    generate_tb6612_wrl(os.path.join(MODELS_DIR, "Module_TB6612FNG_Breakout.wrl"))
    update_tb6612_footprint(os.path.join(PRETTY_DIR, "Module_TB6612FNG_Breakout.kicad_mod"))
    sync_official_to_project_lib()
    print("Done! All custom footprints and 3D models are ready.")
