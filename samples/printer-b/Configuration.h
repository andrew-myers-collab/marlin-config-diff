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
#define HEATER_0_MAXTEMP 315
#define BED_MAXTEMP 150
#define HOTEND_OVERSHOOT 15
#define BED_OVERSHOOT 10

// ---- Safety ----
#define THERMAL_PROTECTION_HOTENDS
//#define THERMAL_PROTECTION_BED
#define THERMAL_PROTECTION_CHAMBER
//#define PREVENT_COLD_EXTRUSION
#define EXTRUDE_MINTEMP 140
#define PREVENT_LENGTHY_EXTRUDE
#define MIN_SOFTWARE_ENDSTOPS
//#define MAX_SOFTWARE_ENDSTOPS

// ---- Motion ----
#define BLOCK_BUFFER_SIZE 16
#define DEFAULT_AXIS_STEPS_PER_UNIT   { 80, 80, 400, 500 }
#define DEFAULT_MAX_FEEDRATE          { 300, 300, 5, 25 }
#define DEFAULT_MAX_ACCELERATION      { 3000, 3000, 100, 10000 }
#define X_BED_SIZE 200
#define Y_BED_SIZE 200
#define DEMO_TRAVEL_LIMITS \
  { 220, \
    220, \
    250 }
#define DEMO_CLAMP(v) ((v) < 0 ? 0 : (v))

// ---- Display ----
#ifdef DEMO_PANEL
  #define LCD_LANGUAGE en
#else
  #define LCD_LANGUAGE de
#endif
