# Installation

These files were developed against AD5X Z-Mod 1.7.2-5, native Klipper 12. Inspect
your installed implementation before use on a different version or model.

## Four-edge purge only

1. Save a private copy of `mod_data/user.cfg` and the current purge macro.
2. Upload `macros/safe_line_purge.cfg` to `mod_data/safe_line_purge.cfg` in Fluidd.
3. Upload `extras/ad5x_purge.py` to `mod_data/ad5x_purge.py`. On the compatible
   native Klipper 12 installation, create this link over SSH:
   `ln -s /usr/data/config/mod_data/ad5x_purge.py /usr/prog/klipper/klippy/extras/ad5x_purge.py`.
   Inspect an existing destination first; do not overwrite another module.
   The macro include contains `[ad5x_purge]`, which loads this helper.
4. Append `[include safe_line_purge.cfg]` after existing vendor/custom includes.
5. Finish or intentionally cancel any active job, including a heat soak, and
   restart Klipper while idle. Confirm Ready and the new LINE_PURGE description.
   A configuration RESTART loads a newly added Python module. Later Python edits
   need a full Klipper process restart to replace its imported code.
6. With the intended object's polygons/brim bounds loaded, call
   `LINE_PURGE DRY_RUN=1`. To check the fallback against a stored file directly,
   use `PLAN_EDGE_PURGE DRY_RUN=1 FILE="example.gcode"`. Neither command moves or
   heats anything. The explicit FILE override is forbidden for a real purge.
7. Qualify the actual purge on a clear bed under supervision before a large job.

The macro requires Z-Mod's `_CLIENT_VARIABLE`, `_KAMP_Settings`, `_TEST_MIN_MAX`,
`_DISABLE_SENSOR`, `_ENABLE_SENSOR`, and `ZEXCLUDE` helpers, plus exclude-object
support and a configured extruder. Firmware retraction is optional.

The tested baseline uses a 220 x 220 mm usable bed, purge height 0.8 mm, amount
30 mm of filament over a 30 mm XY stroke, 20 mm margin, tip distance 0 mm, flow
setting 12, and Smart Park height 5 mm. Read the actual settings from your printer.
The minimum bed inset is 3 mm or the nominal bead half-width plus 1 mm, whichever
is greater. A nonzero tip-distance extrusion can make a larger stationary deposit
than this simple bead estimate; it needs physical checking.

The toolpath fallback requires zero tip distance and zero XY G-code offsets.
It scans low layers through purge height plus 0.5 mm, protecting extrusion,
ordinary travel and the installed timelapse parking corridor. Complete Orca
print-sequence metadata and complete layer markers are required. Absolute XY
`G2`/`G3` I/J arcs in G17 use the configured `[gcode_arcs] resolution`, including
full circles and helical Z moves. Orca's P1 is accepted; R-format arcs, other
planes/turn counts, custom motion macros and unknown transforms fail closed. By-layer reads are limited
to 16 MiB of prefix and 512 KiB of footer, 300,000 path segments and 40 seconds
of planning, with periodic Klipper reactor yields. Square obstacle
buffers make the reported clearance a conservative geometric lower bound.
Planning is only used when the simpler outer-band placement cannot fit.
The last plan is cached in memory for reuse by the real startup after a dry run.
Each use hashes the inspected prefix and footer again and checks bed, purge and
timelapse settings; changed content or settings forces fresh planning. The cache
is cleared by a restart. On the small native CPU, a first complex-file scan can
take tens of seconds; a cached decision needs only the content verification.

By-object jobs are scanned through `END_PRINT` and the end of the file. Every
declared object must appear with low-layer extrusion, and the parser includes
later brims and descents between objects. High absolute moves use a bounded
bulk scan; low moves and all modal changes still receive detailed parsing.
Sequential limits are 256 MiB per file, 16 MiB of detailed parsing, 300,000 low
paths and 240 seconds. The cached result hashes the whole file on every reuse.
This can take longer than a by-layer prefix scan; a nonmoving dry run can prepare
the cache before starting the job with the same settings.

Sequential `T0` through `T3` changes are supported with the reviewed screenless
AD5X restore macros, `use_trash_on_print` other than 2, and no extra IFS purge.
They must occur outside an active object, in absolute XYZ / relative E mode,
at Z at least 5 mm and at least 1 mm above the scanned purge envelope. Other
sequential tool changes are rejected. By-layer low `T0` through `T3` changes also
require trash mode 1 and unchanged reviewed maintenance macros: lift 5 mm before
XY movement, return while raised, then descend at the original point. That return
point is protected. Changing from skipped relative-E motion to absolute
E requires an explicit `G92 E` reset. This extension plans clearance for the
startup bead; slicer head-clearance rules still govern collisions between parts.

Rollback: remove just this include and restart while idle. Preserve later edits.
Do not invoke `_LINE_PURGE` or `_RUN_VALIDATED_PURGE` directly; their arguments
must come from the placement checks.

## Optional thermal soak

Upload `macros/optional_print_soak.cfg` to mod_data and include it from user.cfg.
It overrides START_PRINT, KAMP, _FULL_BED_LEVEL, CANCEL_PRINT and RESUME using the
inspected vendor bodies plus soak hooks. Review these dependencies after updates.

Use the two startup lines from `examples/orca-large-print.gcode` in a separate
Orca printer preset and re-slice. Keep the normal preset for prints without the
extra wait. The soak requires screenless mode, PRINT_LEVELING=1 and MESH_TEST=0.
It cleans once, brings the bed and nozzle to probing conditions, pauses for the
selected interval, and resumes automatically into a fresh mesh. Manual Resume is
blocked during the wait; Cancel disarms it. Twenty minutes is a configurable
starting point from one printer's measurements, not a universal equilibrium time.

When both updated purge files and this updated soak include are installed,
`PRINT_SOAK` runs `_PURGE_PREFLIGHT` before any preparation or wait, even with
`MINUTES=0`. Existing Orca startup lines do not need re-slicing for this change.
The check does not move or heat anything and stops the job immediately if purge
placement fails. Successful fallback geometry is cached, then content/settings
are verified again at the real purge. Disabled priming and other selected purge
algorithms are respected. A job without `PRINT_SOAK` retains its ordinary startup.
Activate all updated files together while idle; the Python edit requires a full
Klipper process restart as described above.

## Timelapse parking away from the camera

This override requires the installed Moonraker timelapse plugin, its setup/camera
macros, native PAUSE/RESUME base commands and Z-Mod's bed limits. Save the current
`user.cfg` and Fluidd timelapse settings before changing them.

1. Upload `macros/safe_timelapse.cfg` to `mod_data/safe_timelapse.cfg` and append
   `[include safe_timelapse.cfg]` after the vendor timelapse configuration.
2. For a camera at the front-right, select **Custom**, X **10**, Y **210**, and
   delta Z **2** in Fluidd's timelapse settings. This parks at the opposite
   back-left corner, 10 mm inside the 220 x 220 mm bed boundaries. These
   settings persist in Moonraker's database. Avoid the stock corner presets:
   they use extended machine limits that enter maintenance areas. If preferred,
   the actual bed center can still be selected as Custom X110 Y110.
3. Restart Klipper while idle. Confirm `GET_TIMELAPSE_SETUP` reports the custom
   coordinates and `_SAFE_TIMELAPSE_PARK DRY_RUN=1` reports the route without
   movement. The dry run is valid while cold and unhomed.
4. Qualify an actual frame on a cleared bed under supervision before a job.

The macro lifts **before** XY movement, pauses for the existing camera workflow,
returns XY at the raised height, and only then lowers. It saves/restores native
G-code state. Native RESUME reaches a position already restored, avoiding its
usual simultaneous XYZ return. Configured XY offsets are preserved, with the
park destination interpreted in machine coordinates.

At the default settings, the first-purge exit at Z5 parks at Z7, and a frame at
layer Z0.25 travels at Z2.25, above the normal 0.8 mm purge bead. The configured
delta Z can be increased in Fluidd; `variable_min_lift` in this include supplies
a 2 mm safety floor, and `variable_min_travel_z` supplies an absolute Z2 floor.
Separate Z moves use
`variable_z_speed: 10.0` mm/s, while XY retains the Fluidd travel speed. The
macro skips frames rather than reducing clearance near the Z limit. It reserves
the absolute loaded-mesh envelope plus 1 mm below that limit. Unhomed axes,
source/destination outside the usable bed and existing pauses also skip a frame.
A cancelled or abandoned frame cannot trigger an automatic return/resume.

Orca's existing layer G-code can stay as:

```gcode
_SET_TIMELAPSE_SETUP PARK_ENABLE=True
TIMELAPSE_TAKE_FRAME
```

The first line enables parking, the second takes the frame. Neither line selects
the location. `PARK_ENABLE=False` requests frames while printing continues, with
no `M400`, added motion, retraction, pause or capture-completion wait. The camera
capture runs asynchronously, so the head may be moving or obscure the image.
Parked captures retain `M400` to finish the park move before requesting a frame.
An Orca line enabling
parking overrides a Fluidd parking-off choice on each layer, but does not change
the custom coordinates or lift. The existing purge-path planner conservatively
protects the old low XY corridor even though this override now raises first.

Rollback: remove only `[include safe_timelapse.cfg]`, restore the saved Fluidd
settings and restart while idle. Recheck compatibility after plugin updates.

## Timelapse renderer helper path

The inspected timelapse plugin's `ffmpeg` launcher called
`/usr/data/zmod/zmod/.shell/zremote.sh`, which did not exist inside Moonraker's
chroot. Its helper was installed at `/opt/config/mod/.shell/zremote.sh`.
[`timelapse-ffmpeg-helper-path.patch`](../patches/timelapse-ffmpeg-helper-path.patch)
changes only that path in `mod_data/plugins/timelapse/ffmpeg`.

Before applying it, confirm the error in Moonraker's log, verify the replacement
helper exists, and back up the launcher. Preserve its executable permissions.
Run the launcher's `-version` check from Moonraker's environment; the native
encoder must be reachable through the helper. No printer or Moonraker restart
is needed because the launcher is read at each render. A plugin update can
replace this file; inspect the installed version before reapplying the patch.

Completed MP4s appear in Fluidd's Timelapse file list. On this installation they
are stored at `/usr/data/gcodes/timelapse/`, also visible inside Moonraker as
`/root/printer_data/gcodes/timelapse/`.

Keep frame archives until the output is verified. The inspected renderer uses
a numbered image sequence: gaps can truncate a video, and its last-frame
duplication uses the file count rather than the largest existing frame number.
For recovery, preserve the original directory and archive, then make a separate
working copy with consecutive frame numbers in chronological order while the
printer is idle. This path patch does not change that renderer behavior.

## Faster timelapse encoding

The benchmarked encoder settings are saved in
[`examples/timelapse-render-settings.json`](../examples/timelapse-render-settings.json):

```json
{
  "constant_rate_factor": 21,
  "extraoutputparams": "-preset ultrafast"
}
```

Back up the response from `GET /machine/timelapse/settings` before posting these
two fields to `POST /machine/timelapse/settings` on Moonraker. Review any existing
extra output parameters before replacing that string. Read the settings back,
and verify the two values in `GET /server/database/item?namespace=timelapse&key=config`.
The installed plugin persists them in Moonraker's database; they are not
`user.cfg` or Orca G-code settings. They apply to newly started renders without
a printer restart. An already-running encode keeps its original command.

The comparison used the same 60 archived 1280 x 720 photos, sampled in three
consecutive 20-frame sections from early, middle, and late in a print. Tests ran
sequentially on the printer's installed FFmpeg 4.0.2/libx264, with two encoder
threads at CPU priority 19. Frame rate remained 30 fps and GOP remained 5.

| Encoder | Seconds for 60 frames | Speed vs baseline | File size vs baseline | Full-frame SSIM |
| --- | ---: | ---: | ---: | ---: |
| medium, CRF 23 | 158.3 | 1.00x | 1.00x | 0.97590 |
| veryfast, CRF 23 | 71.3 | 2.22x | 0.99x | 0.97381 |
| superfast, CRF 23 | 37.8 | 4.19x | 1.13x | 0.97392 |
| ultrafast, CRF 21 | 21.7 | 7.30x | 2.57x | 0.97834 |

SSIM was measured against the original photos normalized to limited-range
yuv420p. The printed-part crop also improved from 0.97193 to 0.97620; enlarged
details looked comparable. This does not guarantee identical perceived quality
on every future scene. A roughly 9-10 minute full render, scaled from a previous
68-minute run, is an estimate, not a full-job timing verification.

These settings change encoding only. Parking, frame capture, video resolution,
frame rate, and the plugin's existing GOP are unaffected. Restore the backed-up
values through the same settings endpoint to roll back; the inspected defaults
were CRF 23 and an empty extra-parameters string. Retain the private Moonraker
database backup and this example when updating or reinstalling the plugin.

## Probe module

`probe/probe.py` replaces `/usr/prog/klipper/klippy/extras/probe.py` only on the
verified compatible native Klipper installation. Keep the original file and
compare it with `baselines/probe.before-fast-probe.py` and the patch first. Add
the probe settings from the example only after the compatible module is present.
A full Klipper process restart is needed to reload Python; a configuration
restart may retain the imported module. Do this while idle, then check Ready and
the loaded options before a supervised probe test.

`first_probe_extra_retract_dist` adds to sample_retract_dist after the discarded
fast contact only. Fixed mode does not poll the load-cell pin. Adaptive mode uses
the MCU endstop-release move with a maximum distance and optional extra clearance.
The archived configuration selected fixed mode after limited adaptive comparisons.

## Nine-point stock mesh check

This is a separate optional replacement for MESH_TEST=3, not an additional step
in the fresh-mesh soak path. It overrides _FIND_POINT and _TEST_POINT and retains
the native _PROBE_POINT and _MESH_TEST flow. It chooses a 3 x 3 set of actual mesh
nodes, subtracts the saved mesh height at each corresponding location, and
applies the mean correction once. Each point still obeys the native 0.310 mm
limit. Screenless native Klipper 12 and a loaded mesh of at least 5 x 5 are required.
Installing the include does not enable MESH_TEST=3; the archived setup left it at 0.

IFS distance and force limit values in the example document separate local tuning
choices. They are not required by the purge fix and are not universal defaults.
