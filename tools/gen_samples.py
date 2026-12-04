"""Write the synthetic sample headers and the expected JSON report.

Run from the project root: python tools/gen_samples.py
The headers are written from zero for this project. They are not Marlin source.
"""
import io
import os
import sys
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MAIN = """\
/**
 * Demo printer configuration (synthetic sample for marlin-config-diff).
 * Written from zero. Not Marlin source.
 */
#define CONFIGURATION_H_VERSION 02010300

// ---- Machine ----
#define MOTHERBOARD BOARD_DEMO_ONE
#define SERIAL_PORT 0
#define BAUDRATE 250000
//#define CUSTOM_MACHINE_NAME "DEMO Printer"

/* A note block. The line below is inside a comment, so it is not a define.
#define FAKE_IN_COMMENT 1
*/

// ---- Temperature ----
#define TEMP_SENSOR_0 1
#define TEMP_SENSOR_BED 1
#define TEMP_SENSOR_CHAMBER 0
#define HEATER_0_MINTEMP 5
#define BED_MINTEMP 5
#define HEATER_0_MAXTEMP 275
#define BED_MAXTEMP 150
#define HOTEND_OVERSHOOT 15
#define BED_OVERSHOOT 10

// ---- Safety ----
#define THERMAL_PROTECTION_HOTENDS
#define THERMAL_PROTECTION_BED
#define THERMAL_PROTECTION_CHAMBER
#define PREVENT_COLD_EXTRUSION
#define EXTRUDE_MINTEMP 170
#define PREVENT_LENGTHY_EXTRUDE
#define MIN_SOFTWARE_ENDSTOPS
#define MAX_SOFTWARE_ENDSTOPS

// ---- Motion ----
#define DEFAULT_AXIS_STEPS_PER_UNIT   { 80, 80, 400, 500 }
#define DEFAULT_MAX_FEEDRATE          { 300, 300, 5, 25 }
#define DEFAULT_MAX_ACCELERATION      { 3000, 3000, 100, 10000 }
#define X_BED_SIZE 200
#define Y_BED_SIZE 200
#define DEMO_TRAVEL_LIMITS \\
  { 220, \\
    220, \\
    250 }
#define DEMO_CLAMP(v) ((v) < 0 ? 0 : (v))

// ---- Display ----
#ifdef DEMO_PANEL
  #define LCD_LANGUAGE en
#else
  #define LCD_LANGUAGE de
#endif
"""

ADV = """\
/**
 * Demo advanced configuration (synthetic sample for marlin-config-diff).
 * Written from zero. Not Marlin source.
 */
#define CONFIGURATION_ADV_H_VERSION 02010300

// ---- Thermal protection ----
#if ENABLED(THERMAL_PROTECTION_HOTENDS)
  #define THERMAL_PROTECTION_PERIOD 40        // (seconds)
  #define THERMAL_PROTECTION_HYSTERESIS 4     // (degC)
  #define WATCH_TEMP_PERIOD 40                // (seconds)
  #define WATCH_TEMP_INCREASE 2               // (degC)
#endif

#if ENABLED(THERMAL_PROTECTION_BED)
  #define THERMAL_PROTECTION_BED_PERIOD 20
  #define THERMAL_PROTECTION_BED_HYSTERESIS 2
  #define WATCH_BED_TEMP_PERIOD 60
  #define WATCH_BED_TEMP_INCREASE 2
#endif

// ---- Planner ----
#define BLOCK_BUFFER_SIZE 16
#define DEFAULT_MINIMUMFEEDRATE 0.0
#define DEFAULT_MINTRAVELFEEDRATE 0.0
#define MINIMUM_PLANNER_SPEED 0.05f

// ---- Extruder ----
#define EXTRUDE_MAXLENGTH 200
#define DEMO_RETRACT_LENGTH 2

// ---- Serial ----
#define MAX_CMD_SIZE 96
#define BUFSIZE 4
#define TX_BUFFER_SIZE 0

// ---- Fans and residency ----
#define FAN_KICKSTART_TIME 100
#define FAN_MIN_PWM 50
#define DEMO_FAN_SPEED_ARRAY { 0, 128, 255 }
#define TEMP_RESIDENCY_TIME 10
#define TEMP_WINDOW 1
#define TEMP_HYSTERESIS 3
#define DEMO_RUNOUT_DISTANCE 7.5
#define DEMO_NOTE "url http://demo.invalid // not a comment"
//#define DEMO_REPORT_TEMP
//#define DEMO_REPORT_PERIOD 4

// ---- Misc ----
#define DEMO_MOTOR_CURRENT_ARRAY { 800, 800, 800, 800 }
#define DEMO_NAME "demo advanced"
//#define DEMO_EXTRA_FEATURE
//#define DEMO_EXTRA_LEVEL 3
"""


def change(text, subs):
    """Apply (old, new) text swaps. Each old text must occur exactly once."""
    for old, new in subs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def write(path, text, crlf=False):
    path = os.path.join(ROOT, "samples", path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = text.replace("\n", "\r\n") if crlf else text
    with open(path, "wb") as fh:
        fh.write(data.encode("utf-8"))


def main():
    write("stock/Configuration.h", MAIN)
    write("stock/Configuration_adv.h", ADV)

    a = change(MAIN, [
        ("#define BAUDRATE 250000", "#define BAUDRATE 115200"),
        ('//#define CUSTOM_MACHINE_NAME "DEMO Printer"', '#define CUSTOM_MACHINE_NAME "DEMO Printer"'),
        ("{ 80, 80, 400, 500 }", "{ 80, 80, 400, 93 }"),
        ("#define X_BED_SIZE 200", "#define X_BED_SIZE 220"),
        ("#define Y_BED_SIZE 200", "#define Y_BED_SIZE 220"),
    ])
    write("printer-a/Configuration.h", a)
    write("printer-a/Configuration_adv.h", ADV)

    b = change(MAIN, [
        ("#define THERMAL_PROTECTION_BED\n", "//#define THERMAL_PROTECTION_BED\n"),
        ("#define HEATER_0_MAXTEMP 275", "#define HEATER_0_MAXTEMP 315"),
        ("#define PREVENT_COLD_EXTRUSION\n", "//#define PREVENT_COLD_EXTRUSION\n"),
        ("#define EXTRUDE_MINTEMP 170", "#define EXTRUDE_MINTEMP 140"),
        ("#define MAX_SOFTWARE_ENDSTOPS\n", "//#define MAX_SOFTWARE_ENDSTOPS\n"),
        ("// ---- Motion ----\n", "// ---- Motion ----\n#define BLOCK_BUFFER_SIZE 16\n"),
    ])
    badv = change(ADV, [
        ("02010300", "02010208"),
        ("#define THERMAL_PROTECTION_PERIOD 40 ", "#define THERMAL_PROTECTION_PERIOD 120"),
        ("#define WATCH_TEMP_INCREASE 2 ", "#define WATCH_TEMP_INCREASE 1 "),
        ("#define BLOCK_BUFFER_SIZE 16\n", ""),
    ])
    write("printer-b/Configuration.h", b)
    write("printer-b/Configuration_adv.h", badv, crlf=True)

    broken = change(MAIN, [
        ("#define TEMP_SENSOR_BED 1\n", "#define TEMP_SENSOR_BED 1\n#define TEMP_SENSOR_0 5\n"),
        ("  #define LCD_LANGUAGE de\n#endif\n", "  #define LCD_LANGUAGE de\n"),
    ])
    write("broken/Configuration.h", broken)

    # Write the expected JSON report with the tool itself.
    from marlin_config_diff.cli import main as cli_main

    os.chdir(ROOT)
    os.makedirs("samples/expected", exist_ok=True)
    with redirect_stdout(io.StringIO()):
        cli_main(["diff", "samples/stock", "samples/printer-b", "--format", "json",
                  "--out", "samples/expected/printer-b.json"])


if __name__ == "__main__":
    main()
