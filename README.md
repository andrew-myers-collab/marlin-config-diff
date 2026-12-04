# marlin-config-diff

[![ci](https://github.com/andrew-myers-collab/marlin-config-diff/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/marlin-config-diff/actions/workflows/ci.yml)

Marlin 3D-printer firmware is configured through thousands of `#define` lines in two C header files, `Configuration.h` and `Configuration_adv.h`. A line-based text diff cannot show that one changed line turned off thermal runaway protection. This tool parses two sets of these headers, reports each define as changed, enabled, disabled, added, removed, or moved, and flags changes that weaken safety settings with a severity and a rule ID. Python 3 standard library only.

## Quick start

```
python -m marlin_config_diff diff samples/stock samples/printer-b --fail-on none
python -m marlin_config_diff risks samples/stock samples/printer-b
python -m unittest discover -s tests -t .
```

Other commands: `show PATH [--enabled-only] [--grep REGEX] [--format text|csv|json]` lists parsed defines; `version PATH` prints each version macro raw and decoded (`CONFIGURATION_H_VERSION 02010300 = 2.1.3.0`). `diff` and `risks` take `--format text|md|csv|json`, `--fail-on critical|high|warning|info|none`, and `--out FILE`. `diff` also takes `--show changes|all`. OLD and NEW are both files or both directories; in a directory only the two standard file names are read.

## Sample output

Output of the first quick-start command:

```
marlin-config-diff: samples/stock -> samples/printer-b

Configuration.h  changed 2  enabled 0  disabled 3  added 0  removed 0  moved 1
Configuration_adv.h  changed 3  enabled 0  disabled 0  added 0  removed 0  moved 0

CHANGED   Configuration.h:23      HEATER_0_MAXTEMP                                                     275 -> 315
DISABLED  Configuration.h:30      THERMAL_PROTECTION_BED                                               on -> off
DISABLED  Configuration.h:32      PREVENT_COLD_EXTRUSION                                               on -> off
CHANGED   Configuration.h:33      EXTRUDE_MINTEMP                                                      170 -> 140
DISABLED  Configuration.h:36      MAX_SOFTWARE_ENDSTOPS                                                on -> off
MOVED     Configuration.h:39      BLOCK_BUFFER_SIZE                                                    from Configuration_adv.h:23
CHANGED   Configuration_adv.h:5   CONFIGURATION_ADV_H_VERSION                                          02010300 -> 02010208
CHANGED   Configuration_adv.h:9   THERMAL_PROTECTION_PERIOD  [if ENABLED(THERMAL_PROTECTION_HOTENDS)]  40 -> 120
CHANGED   Configuration_adv.h:12  WATCH_TEMP_INCREASE  [if ENABLED(THERMAL_PROTECTION_HOTENDS)]        2 -> 1

RISKS (9)
CRITICAL  RISK002   THERMAL_PROTECTION_BED disabled while TEMP_SENSOR_BED = 1  (Configuration.h:30)
HIGH      RISK004   PREVENT_COLD_EXTRUSION disabled  (Configuration.h:32)
HIGH      RISK006   HEATER_0_MAXTEMP raised 275 -> 315  (Configuration.h:23)
HIGH      RISK010   MAX_SOFTWARE_ENDSTOPS disabled  (Configuration.h:36)
WARNING   RISK005   EXTRUDE_MINTEMP lowered 170 -> 140  (Configuration.h:33)
WARNING   RISK007   THERMAL_PROTECTION_PERIOD raised 40 -> 120  (Configuration_adv.h:9)
WARNING   RISK008   WATCH_TEMP_INCREASE lowered 2 -> 1  (Configuration_adv.h:12)
WARNING   VER001    CONFIGURATION_ADV_H_VERSION differs: 02010300 (2.1.3.0) -> 02010208 (2.1.2.8)  (Configuration_adv.h:5)
WARNING   VER002    new side: CONFIGURATION_H_VERSION 02010300 differs from CONFIGURATION_ADV_H_VERSION 02010208  (Configuration_adv.h:5)
```

## Change statuses

| Status | Meaning |
|---|---|
| ADDED | Key only in NEW. |
| REMOVED | Key only in OLD. |
| MOVED | Key in both sides but in a different file (directory mode). A state or value change is shown on the same row. |
| ENABLED | `//#define` became `#define`. |
| DISABLED | `#define` became `//#define` (or `#undef`). |
| CHANGED | On in both, values not equal (`275` equals `275.0`; array spacing is ignored). |
| UNCHANGED | Everything else. Shown with `--show all`, which also reports value changes on disabled lines. |

A key is the define name plus its guard text. A disabled line is present with state `off`; it is never treated as absent.

## Risk rules

Safety rules compare the effective state of a name: on when any record of that name is on, with the value of the last on record. A name that is absent counts as off.

| ID | Severity | Names | Fires when |
|---|---|---|---|
| RISK001 | critical | THERMAL_PROTECTION_HOTENDS | on in OLD, off in NEW |
| RISK002 | critical | THERMAL_PROTECTION_BED | on to off, and NEW TEMP_SENSOR_BED is not 0 |
| RISK003 | high | THERMAL_PROTECTION_CHAMBER | on to off, and NEW TEMP_SENSOR_CHAMBER is not 0 |
| RISK004 | high | PREVENT_COLD_EXTRUSION | on to off |
| RISK005 | warning | EXTRUDE_MINTEMP | number decreased |
| RISK006 | high | HEATER_0..7_MAXTEMP, BED_MAXTEMP, CHAMBER_MAXTEMP | number increased |
| RISK007 | warning | THERMAL_PROTECTION_PERIOD, _HYSTERESIS, WATCH_TEMP_PERIOD, THERMAL_PROTECTION_BED_PERIOD, _BED_HYSTERESIS, WATCH_BED_TEMP_PERIOD | number increased |
| RISK008 | warning | WATCH_TEMP_INCREASE, WATCH_BED_TEMP_INCREASE | number decreased |
| RISK009 | high | HEATER_0..7_MINTEMP, BED_MINTEMP | decreased to 0 or less |
| RISK010 | high | MIN_SOFTWARE_ENDSTOPS, MAX_SOFTWARE_ENDSTOPS | on to off |
| RISK011 | warning | TEMP_SENSOR_n, TEMP_SENSOR_BED | value changed |
| RISK012 | warning | HOTEND_OVERSHOOT, BED_OVERSHOOT | number increased |
| RISK013 | warning | PREVENT_LENGTHY_EXTRUDE | on to off |
| RISK014 | info | DEFAULT_AXIS_STEPS_PER_UNIT, DEFAULT_MAX_FEEDRATE, DEFAULT_MAX_ACCELERATION | changed; lists each element as `[i] old -> new` |
| RISK015 | info | MOTHERBOARD, SERIAL_PORT, BAUDRATE | changed |
| RISK099 | info | numeric rules above | a value is an expression, so the rule did not run |
| VER001 | warning | CONFIGURATION_H_VERSION, CONFIGURATION_ADV_H_VERSION | differs between OLD and NEW |
| VER002 | warning | both version macros | differ on one side |
| PARSE001 | warning | n/a | unbalanced `#if`/`#endif` or unclosed block comment |
| PARSE002 | info | n/a | same key twice in one file; the last one wins |

All rules live in one table in `marlin_config_diff/rules.py`. The tool checks only the settings in this table.

## What the parser does and does not do

It joins backslash continuations, removes block comments, and reads `#define`, `//#define`, and `#undef`. It records `#if`/`#ifdef`/`#ifndef`/`#elif`/`#elifdef`/`#elifndef`/`#else`/`#endif` nesting as guard text, and the guard text is part of the key. It never evaluates a condition and never expands a macro, so a define in a branch that a real build would skip still counts. Function-like macros have kind `macro`; their text is compared and no risk rule applies. Input is UTF-8 with a Latin-1 fallback, LF or CRLF.

## Version macro decode

An 8-digit value `MMmmppbb` decodes to `MM.mm.pp.bb`: `02010300` is `2.1.3.0`. Other text decodes to `unknown`.

## Use as a build gate

Exit code 0: no finding at or above `--fail-on` (default `high`). Exit 1: one or more such findings. Exit 2: usage error, missing file, or a file that is not text.

```
python -m marlin_config_diff risks stock/ mine/ --fail-on high || exit 1
```

Parse findings and version findings count toward the gate like any other finding.

## Limits

- No `Config.h` or `config.ini` formats (Marlin 2.1.3 and later minimal setups), no `pins_*.h` or board files.
- Guards are not evaluated, so a disabled branch still counts.
- CSV output of `diff` lists changes only; risk findings are in text, Markdown, and JSON, or in `risks --format csv`.
- The rule table is fixed; there are no user rule files.

## Design notes

`parser.py` builds `Define` records, `values.py` normalizes and compares values, `differ.py` pairs records by (name, guard), `rules.py` holds the rule table, `report.py` renders, and `cli.py` ties them together. `tools/gen_samples.py` rewrites every sample and `samples/expected/printer-b.json`. The printer-b `Configuration_adv.h` has CRLF line ends on purpose; `.gitattributes` marks it `-text` so git keeps them.

All data is synthetic. Sample headers are written from zero and are not Marlin source.

This tool reports changes; it does not make a printer safe.
