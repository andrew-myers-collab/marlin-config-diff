/**
 * Demo advanced configuration (synthetic sample for marlin-config-diff).
 * Written from zero. Not Marlin source.
 */
#define CONFIGURATION_ADV_H_VERSION 02010208

// ---- Thermal protection ----
#if ENABLED(THERMAL_PROTECTION_HOTENDS)
  #define THERMAL_PROTECTION_PERIOD 120       // (seconds)
  #define THERMAL_PROTECTION_HYSTERESIS 4     // (degC)
  #define WATCH_TEMP_PERIOD 40                // (seconds)
  #define WATCH_TEMP_INCREASE 1               // (degC)
#endif

#if ENABLED(THERMAL_PROTECTION_BED)
  #define THERMAL_PROTECTION_BED_PERIOD 20
  #define THERMAL_PROTECTION_BED_HYSTERESIS 2
  #define WATCH_BED_TEMP_PERIOD 60
  #define WATCH_BED_TEMP_INCREASE 2
#endif

// ---- Planner ----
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
