# AP_Math requirements draft

Review update (2026-12-01): the user explicitly approved requirements 001–018. The table below preserves the original draft presentation; authoritative approval records are in `data/requirements/records`. Requirements 019–020 remain drafts. See [test review and approval guide](AP_MATH_TEST_REVIEW.md) for generated candidates and unresolved execution blockers.

## Design note

AP_Math supplies reusable numerical operations for ArduPilot. The selected interfaces cover two-dimensional position and bearing calculations, WGS84 coordinate conversion, motion-command shaping, acceleration limits, and controller transforms. Inputs are vectors, coordinates, scalar gains, limits, time steps, and desired/current motion values. Outputs are scalar values, vectors, Boolean flags, or references modified in place. `control.h` documents jerk, acceleration, and velocity limits. These functions have no module-wide operational state. Some calls modify caller-owned values, which form their relevant local state. The requirements below apply only to the named functions and their documented input domains. Numerical tolerances, invalid-input policy, and platform configuration require human confirmation before approval.

The source is the local AP_Math snapshot. Its upstream ArduPilot revision is unverified: `d2745570ede347eb86cbdf29aaf272321fcc1c4f` identifies the enclosing research project, not an ArduPilot commit. Header comments were examined before implementations. Evidence JSON under `data/evidence` carries the source comment, file hash and line citation; requirement JSON under `data/requirements/ap_math_drafts` links that evidence. These are local documentation claims requiring source-authority review. See `docs/AP_MATH_TEST_REVIEW.md` for approval instructions and test-generation blockers.

| ID | EARS | Source function | Proposed requirement | Review |
| --- | --- | --- | --- | --- |
| REQ-APMATH-001 | Ubiquitous | `get_horizontal_distance` | AP_Math shall return the straight-line horizontal distance between two positions expressed in matching units. | Draft — Pending Human Review |
| REQ-APMATH-002 | Ubiquitous | `get_bearing_rad` | AP_Math shall return the bearing from origin to destination in radians. | Draft — Pending Human Review |
| REQ-APMATH-003 | Ubiquitous | `get_bearing_cd` | AP_Math shall return the bearing from origin to destination in centidegrees. | Draft — Pending Human Review |
| REQ-APMATH-004 | Ubiquitous | `wgsllh2ecef` | AP_Math shall convert WGS84 latitude, longitude, and height to Earth-centered Earth-fixed coordinates. | Draft — Pending Human Review |
| REQ-APMATH-005 | Ubiquitous | `wgsecef2llh` | AP_Math shall convert WGS84 Earth-centered Earth-fixed coordinates to latitude, longitude, and height. | Draft — Pending Human Review |
| REQ-APMATH-006 | Event-driven | `check_lat` | When a latitude value is checked, AP_Math shall report whether it is within the accepted latitude range. | Draft — Pending Human Review |
| REQ-APMATH-007 | Event-driven | `check_lng` | When a longitude value is checked, AP_Math shall report whether it is within the accepted longitude range. | Draft — Pending Human Review |
| REQ-APMATH-008 | Ubiquitous | `shape_accel` | AP_Math shall move the current acceleration toward the desired acceleration with a rate of change bounded by jerk_max over dt. | Draft — Pending Human Review |
| REQ-APMATH-009 | Ubiquitous | `shape_accel_xy` | AP_Math shall move the current two-dimensional acceleration toward the desired acceleration with a rate of change bounded by jerk_max over dt. | Draft — Pending Human Review |
| REQ-APMATH-010 | Optional feature | `shape_vel_accel` | Where total acceleration limiting is enabled, AP_Math shall constrain the total acceleration to the supplied minimum and maximum bounds. | Draft — Pending Human Review |
| REQ-APMATH-011 | Optional feature | `shape_vel_accel_xy` | Where total acceleration limiting is enabled, AP_Math shall constrain the two-dimensional total acceleration after combining correction and feedforward. | Draft — Pending Human Review |
| REQ-APMATH-012 | Optional feature | `shape_angle_vel_accel` | Where total angular velocity limiting is enabled, AP_Math shall constrain the total angular velocity command to angle_vel_max. | Draft — Pending Human Review |
| REQ-APMATH-013 | Optional feature | `shape_angle_vel_accel` | Where total angular acceleration limiting is enabled, AP_Math shall constrain the total angular acceleration command to angle_accel_max. | Draft — Pending Human Review |
| REQ-APMATH-014 | Unwanted behavior | `limit_accel_xy` | If the two-dimensional acceleration magnitude exceeds accel_max, AP_Math shall limit its magnitude to accel_max and report that it modified the acceleration. | Draft — Pending Human Review |
| REQ-APMATH-015 | Unwanted behavior | `limit_accel_corner_xy` | If the acceleration vector exceeds accel_max during a braking request, AP_Math shall prioritize braking and limit the final magnitude to accel_max. | Draft — Pending Human Review |
| REQ-APMATH-016 | State-driven | `sqrt_controller` | While the position error is in the controller's linear region, AP_Math shall produce a proportional correction rate. | Draft — Pending Human Review |
| REQ-APMATH-017 | State-driven | `sqrt_controller` | While the position error is beyond the controller's linear region, AP_Math shall shape the correction rate with a square-root response limited by second_ord_lim. | Draft — Pending Human Review |
| REQ-APMATH-018 | Unwanted behavior | `kinematic_limit` | If the supplied direction is zero, AP_Math shall return zero as the allowable magnitude. | Draft — Pending Human Review |
| REQ-APMATH-019 | Unwanted behavior | `kinematic_limit` | If any supplied directional limit is zero, AP_Math shall return zero as the allowable magnitude. | Draft — Pending Human Review |
| REQ-APMATH-020 | Ubiquitous | `rc_input_to_roll_pitch_rad` | AP_Math shall convert normalized roll and pitch inputs to roll and pitch angles in radians subject to the supplied lean-angle limits. | Draft — Pending Human Review |

## EARS validation and review checklist

All 20 statements use the corresponding EARS prefix and `shall`. Their JSON records are validated with Agent 1's existing `ears_structure_errors` and JSON Schema. EARS syntax validation does not establish semantic correctness.

- Confirm each comment is an authoritative statement of intended behavior for the chosen ArduPilot revision.
- Confirm numerical tolerances, coordinate conventions, valid input ranges, and invalid-input behavior before approval.
- Check boundary values, zero values, sign conventions, and feature-flag combinations against design evidence.
- Check the requirement-to-function mapping and whether the behavior is observable in the intended harness.
- Mark ambiguous items `clarification_required`, record the question and reviewer, and leave all others as drafts until a human approves them.
