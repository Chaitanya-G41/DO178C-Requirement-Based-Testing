"""Draft host ABI catalogue for all 20 AP_Math requirements; no approvals.

Source function bodies are exact excerpts. Host containers, build flags and error
handling are explicit adaptations, NOT a native ArduPilot dependency tree.
"""
import argparse
import json
import re
import shutil
import time
from pathlib import Path

from agent1.core import atomic_json, now, validate_schema
from agent2.core import digest, local
from tools.smoke_kinematic import function_slice

ROOT = Path(__file__).resolve().parents[1]

HELPERS = [
    ("AP_Math.h", "template <typename T>\ninline bool is_positive(const T fVal1)"),
    ("AP_Math.h", "template <typename T>\ninline bool is_negative(const T fVal1)"),
    ("ftype.h", "inline bool is_zero(const float x)"),
    ("ftype.h", "inline bool is_zero(const double x)"),
    ("AP_Math.h", "static inline constexpr float sq(const float val)"),
    ("AP_Math.h", "inline float norm(const float first, const float second)"),
    ("AP_Math.h", "static inline constexpr float rad_to_cd(float rad)"),
    ("AP_Math.h", "static inline constexpr double radians(double deg)"),
    ("AP_Math.h", "static inline constexpr float radians(float deg)"),
    ("AP_Math.h", "template<typename A, typename B>\nstatic inline auto MIN("),
    ("AP_Math.h", "template<typename A, typename B>\nstatic inline auto MAX("),
    ("AP_Math.cpp", "template <typename T>\nfloat safe_sqrt(const T v)"),
    ("AP_Math.cpp", "template <typename T>\nT constrain_value_line("),
    ("AP_Math.cpp", "float wrap_2PI(const float radian)"),
    ("AP_Math.cpp", "template <typename T>\nT wrap_PI(const T radian)"),
]
VECTORS = [("vector2.cpp", signature) for signature in [
    "template <typename T>\nT Vector2<T>::length_squared() const",
    "template <typename T>\nT Vector2<T>::length(void) const",
    "template <typename T>\nbool Vector2<T>::limit_length(T max_length)",
    "template <typename T>\nT Vector2<T>::operator *(const Vector2<T> &v) const",
    "template <typename T>\nVector2<T> &Vector2<T>::operator +=(const Vector2<T> &v)",
    "template <typename T>\nVector2<T> Vector2<T>::operator /(const T num) const",
    "template <typename T>\nVector2<T> Vector2<T>::operator *(const T num) const",
    "template <typename T>\nVector2<T> Vector2<T>::operator -(const Vector2<T> &v) const",
    "template <typename T>\nVector2<T> Vector2<T>::operator +(const Vector2<T> &v) const",
    "template <typename T>\nVector2<T> Vector2<T>::normalized() const",
]] + [("vector2.h", "template<> inline bool Vector2<float>::is_zero(void) const")]
FUNCTIONS = [
    ("location.h", "template <typename T>\nfloat get_horizontal_distance("),
    ("location.cpp", "float get_bearing_rad("), ("location.cpp", "float get_bearing_cd("),
    ("location.cpp", "bool check_lat(float lat)"), ("location.cpp", "bool check_lng(float lng)"),
    ("location_double.cpp", "void wgsllh2ecef("), ("location_double.cpp", "void wgsecef2llh("),
    ("control.cpp", "void shape_accel(float accel_desired, float& accel,"),
    ("control.cpp", "void shape_accel_xy(const Vector2f& accel_desired, Vector2f& accel,"),
    ("control.cpp", "void shape_vel_accel(float vel_desired, float accel_desired,"),
    ("control.cpp", "void shape_vel_accel_xy(const Vector2f& vel_desired, const Vector2f& accel_desired,"),
    ("control.cpp", "void shape_pos_vel_accel(postype_t pos_desired,"),
    ("control.cpp", "void shape_angle_vel_accel(float angle_desired,"),
    ("control.cpp", "bool limit_accel_xy(const Vector2f& vel_norm,"),
    ("control.cpp", "bool limit_accel_corner_xy(const Vector2f& vel,"),
    ("control.cpp", "float sqrt_controller(float error,"),
    ("control.cpp", "Vector2f sqrt_controller(const Vector2f& error,"),
    ("control.cpp", "float sqrt_controller_accel(float error,"),
    ("control.cpp", "float kinematic_limit(Vector3f direction,"),
    ("control.cpp", "float kinematic_limit(float dir_xy,"),
    ("control.cpp", "void rc_input_to_roll_pitch_rad(float roll_in_norm,"),
]


def binding_catalogue():
    approx = {"kind": "approx", "absolute": 1e-6, "relative": 1e-6}
    exact = {"kind": "exact"}
    mixed = {"kind": "exact", "fields": {"accel": approx, "return": exact}}
    angle_inputs = ["angle_desired", "angle_vel_desired", "angle_accel_desired", "angle", "angle_vel", "angle_accel",
                    "angle_vel_min", "angle_vel_max", "angle_accel_max", "angle_jerk_max", "dt", "limit_total"]
    rows = [
        (1, "distance", ["origin", "destination"], {"origin": 2, "destination": 2}, "result", approx),
        (2, "bearing_rad", ["origin", "destination"], {"origin": 2, "destination": 2}, "result", approx),
        (3, "bearing_cd", ["origin", "destination"], {"origin": 2, "destination": 2}, "result", {"kind": "approx", "absolute": .01, "relative": 1e-6}),
        (4, "llh_to_ecef", ["llh"], {"llh": 3}, "result", {"kind": "approx", "absolute": 1e-5, "relative": 1e-10}),
        (5, "ecef_to_llh", ["ecef"], {"ecef": 3}, "result", {"kind": "exact", "elements": [
            {"kind": "approx", "absolute": 1e-10, "relative": 1e-10},
            {"kind": "approx", "absolute": 1e-10, "relative": 1e-10},
            {"kind": "approx", "absolute": 1e-5, "relative": 1e-10}]}),
        (6, "check_lat", ["lat"], {}, "result", exact),
        (7, "check_lng", ["lng"], {}, "result", exact),
        (8, "shape_accel", ["accel", "accel_desired", "jerk_max", "dt"], {}, "accel_after", approx),
        (9, "shape_accel_xy", ["accel", "accel_desired", "jerk_max", "dt"], {"accel": 2, "accel_desired": 2}, "accel_after", approx),
        (10, "shape_vel_accel", ["vel_desired", "accel_desired", "vel", "accel", "accel_min", "accel_max", "jerk_max", "dt", "limit_total_accel"], {}, "result", approx),
        (11, "shape_vel_accel_xy", ["vel_desired", "accel_desired", "vel", "accel", "accel_max", "jerk_max", "dt", "limit_total_accel"], {k: 2 for k in ("vel_desired", "accel_desired", "vel", "accel")}, "result", approx),
        (12, "shape_angle_vel_accel", angle_inputs, {}, "result", approx),
        (13, "shape_angle_vel_accel", angle_inputs, {}, "result", approx),
        (14, "limit_accel_xy", ["vel_norm", "accel", "accel_max"], {"vel_norm": 2, "accel": 2}, "result", mixed),
        (15, "limit_accel_corner_xy", ["vel", "accel", "accel_max"], {"vel": 2, "accel": 2}, "result", mixed),
        (16, "sqrt_controller", ["error", "p", "second_ord_lim", "dt"], {}, "result", approx),
        (17, "sqrt_controller", ["error", "p", "second_ord_lim", "dt"], {}, "result", approx),
        (18, "kinematic_vector", ["direction", "max_xy", "max_z_neg", "max_z_pos"], {"direction": 3}, "result", approx),
        (19, "kinematic_vector", ["direction", "max_xy", "max_z_neg", "max_z_pos"], {"direction": 3}, "result", approx),
        (20, "roll_pitch", ["roll_in_norm", "pitch_in_norm", "angle_max_rad", "angle_limit_rad"], {}, "result", approx),
    ]
    result = {}
    for index, entry, inputs, dimensions, output, policy in rows:
        contracts = {}
        for name in inputs:
            dtype = "float64" if entry in {"llh_to_ecef", "ecef_to_llh"} else "boolean" if name.startswith("limit_total") else "float32"
            contract = {"kind": "vector" if name in dimensions else "boolean" if dtype == "boolean" else "scalar", "numeric_type": dtype}
            if name in dimensions:
                contract["length"] = dimensions[name]
            contracts[name] = contract
        result[f"REQ-APMATH-{index:03}"] = {"entry": entry, "inputs": inputs, "input_contracts": contracts, "comparators": {output: policy}}
        if entry in {"shape_accel", "shape_accel_xy"}:
            result[f"REQ-APMATH-{index:03}"]["comparators"]["accel_delta_norm"] = {"kind": "upper_bound", "absolute": 1e-6}
    return result


def prepare(root=ROOT, destination="outputs/adapters/ap_math-catalogue"):
    started = time.monotonic()
    root = root.resolve()
    target = local(root, destination)
    if target.exists():
        raise ValueError("Catalogue exists; preserve it and choose a new output")
    math_dir = root / "data/ardupilot/libraries/AP_Math"
    # Resolve every signature before creating output, so a changed source fails closed.
    snippets = {key: function_slice(math_dir / key[0], key[1]) for key in HELPERS + VECTORS + FUNCTIONS}
    definitions = (math_dir / "definitions.h").read_text(encoding="utf-8")
    first, last = definitions.index("#ifdef M_PI"), definitions.index("#define C_TO_KELVIN")
    constants_line = definitions[:first].count("\n") + 1
    constants = f'#line {constants_line} "{(math_dir / "definitions.h").as_posix()}"\n' + definitions[first:last]
    control = (math_dir / "control.cpp").read_text(encoding="utf-8")
    define = re.search(r"^#define LIMIT_ACCEL_XY_MIN_REF[^\n]*", control, re.M)
    if not define:
        raise ValueError("Missing control normalization constant; review source")
    define_line = control[:define.start()].count("\n") + 1
    control_constant = f'#line {define_line} "{(math_dir / "control.cpp").as_posix()}"\n' + define.group() + "\n"
    target.mkdir(parents=True)
    mappings = []
    tracked = {math_dir / name for name, _ in snippets} | {math_dir / "definitions.h"}

    def include(name, chunks, prefix=""):
        payload = "// Exact excerpts; original ArduPilot GPL notices are retained in sources. See COPYING.txt.\n" + prefix
        for original, snippet in chunks:
            original_line = int(re.match(r"#line (\d+)", snippet).group(1))
            generated_first = payload.count("\n") + 2
            body = snippet.split("\n", 1)[1]
            mappings.append({"generated_source": (target / name).relative_to(root).as_posix(),
                             "generated_first": generated_first, "generated_last": generated_first + len(body.splitlines()) - 1,
                             "original_source": original.relative_to(root).as_posix(), "original_first": original_line})
            payload += snippet + "\n"
        (target / name).write_text(payload, encoding="utf-8")

    include("catalogue_constants.inc", [(math_dir / "definitions.h", constants), (math_dir / "control.cpp", control_constant)])
    for name, keys in [("catalogue_helpers.inc", HELPERS), ("catalogue_vectors.inc", VECTORS), ("catalogue_functions.inc", FUNCTIONS)]:
        prototypes = ""
        if keys is FUNCTIONS:
            prototypes = "// Forward declarations only; bodies below are unchanged.\n" + "\n".join(
                snippets[key].split("\n", 1)[1].split("{", 1)[0].strip() + ";" for key in keys) + "\n"
        include(name, [(math_dir / key[0], snippets[key]) for key in keys], prototypes)
    for name in ("catalogue_host.hpp", "catalogue_runner.cpp"):
        shutil.copy2(root / "modules/ap_math" / name, target / name)
    shutil.copy2(root / "data/ardupilot/COPYING.txt", target / "COPYING.txt")
    tracked.update(p for p in target.iterdir() if p.suffix in {".hpp", ".cpp", ".inc"})
    config = {"module": "AP_Math-all-requirements-bounded-host-catalogue", "review_status": "draft", "reviewer": "pending",
              "review_rationale": "Review typed ABI, units, specializations, tolerances, host containers and error substitutions; no approval granted",
              "sources": [(target / "catalogue_runner.cpp").relative_to(root).as_posix()],
              "coverage_sources": [(target / name).relative_to(root).as_posix() for name in ("catalogue_helpers.inc", "catalogue_vectors.inc", "catalogue_functions.inc")],
              "include_dirs": [target.relative_to(root).as_posix()], "source_mappings": mappings,
              "source_hashes": {p.relative_to(root).as_posix(): digest(p) for p in sorted(tracked)}, "bindings": binding_catalogue()}
    validate_schema(config, "module-v1.schema.json")
    atomic_json(target / "module.draft.json", config)
    atomic_json(target / "abi-contracts.json", {"created": now(), "status": "draft", "bindings": config["bindings"],
        "scope": "20 requirement interfaces, 17 distinct executable entries; exact function/helper bodies with explicit host API scaffolding, not full native ArduPilot",
        "substitutions": ["Minimal host Vector2/Vector3 containers, constructors, accessors and dot delegation; selected arithmetic/length methods are exact excerpts",
                          "postype_t=float host specialization; AP_MATH_ALLOW_DOUBLE_FUNCTIONS=1",
                          "INTERNAL_ERROR throws; AP_INTERNALERROR_ENABLED=0 disables production telemetry/logging inside constrain_value_line",
                          "Host standard-library math and ABI, not target firmware floating-point configuration"],
        "review_notes": ["All comparison tolerances are proposals, not approved bounds", "Latitude/longitude bindings select float degrees, not int32 degrees-times-1e7 overloads",
                         "LLH inputs/outputs use radians and metres; inverse conversion has separate per-element angular/height tolerance proposals, all pending review",
                         "shape_angle_vel_accel exposes final angular acceleration only; its internal velocity target is not directly observed, so REQ-APMATH-012 needs observability/contract review",
                         "For jerk-bound requirements, accel_delta_norm is a host-observed metric; review a numeric upper-bound assertion instead of executing prose predicates",
                         "Existing placeholder/prose-oracle candidates remain blocked; no inputs or intended behavior were fabricated"],
        "upstream_revision": None, "implementation_sha256": digest(Path(__file__)),
        "preparation_seconds": time.monotonic() - started,
        "timing_scope": "Local source extraction/config preparation only; not a measured cross-module adaptation or human repair time"})
    return config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="outputs/adapters/ap_math-catalogue")
    args = parser.parse_args()
    cfg = prepare(destination=args.output)
    print(json.dumps({"module": cfg["module"], "review_status": cfg["review_status"], "bindings": len(cfg["bindings"]),
                      "entries": len({b['entry'] for b in cfg['bindings'].values()})}, indent=2))
