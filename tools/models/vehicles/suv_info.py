"""Plain names, groups, camera views and upkeep tasks for the compact SUV."""
import json

import sedan_info
from sedan_info import BRAKES, SHOP, SIDES, SUGGESTED, every, says

UNDER = ["underbody"]
PARTS = []


def add(id, name, group, *hidden):
    PARTS.append({"id": id, "name": name, "group": group, **({"hiddenBy": list(hidden)} if hidden else {})})


# Same parts as the sedan, except where the car differs.
GONE = {"timing_belt", "fuel_filter", "cabin_air_filter", "spare_tire", "license_plate", "seat_belts"}
for p in sedan_info.PARTS:
    if p["id"] not in GONE:
        PARTS.append(dict(p))
add("intercooler_coolant", "Intercooler coolant", "Fluids", "hood")
add("cabin_air_filter", "Cabin air filter", "Filters", "door_front_right")
add("spare_tire", "Spare tire", "Tires and brakes", "tailgate")
add("brake_lines", "Brake lines", "Tires and brakes", *UNDER)
add("fuel_lines", "Fuel lines", "Engine", *UNDER)
add("wiper_rear", "Rear wiper blade", "Lights and visibility")
add("seat_belts", "Seat belts", "Safety", "door_front_left", "door_rear_left")
add("key_fob", "Key fob battery", "Electronics", "door_front_left")
add("license_plate", "Registration and inspection", "Paperwork")

COVERS = [("hood", "Hood"), ("tailgate", "Tailgate"), ("underbody", "Underbody panels")]
COVERS += [(f"door_{s}", f"{n} door") for s, n in SIDES] + [(f"wheel_{s}", f"{n} wheel") for s, n in SIDES]

VIEWS = [
    {"id": "under_hood", "name": "Under the hood", "target": [0.0, 0.80, 1.55], "distance": 2.6, "yaw": 0, "pitch": 52},
    {"id": "front_left_wheel", "name": "Front left wheel", "target": [0.8, 0.40, 1.35], "distance": 2.0, "yaw": 70, "pitch": 12},
    {"id": "rear_left_wheel", "name": "Rear left wheel", "target": [0.8, 0.40, -1.35], "distance": 2.0, "yaw": 110, "pitch": 12},
    {"id": "underneath", "name": "Underneath", "target": [0.0, 0.3, 0.0], "distance": 6.5, "yaw": 60, "pitch": -48},
    {"id": "inside", "name": "Inside", "target": [0.0, 0.95, 0.2], "distance": 3.0, "yaw": 112, "pitch": 16},
    {"id": "cargo", "name": "Cargo area", "target": [0.0, 0.85, -1.8], "distance": 2.8, "yaw": 180, "pitch": 30},
]

CREDITS = [
    {"title": "Mazda CX-5, modified: badges and wheels removed, stretched, lights and grille redone, parts added. Not affiliated with or endorsed by any car maker",
     "author": "tnnv", "license": "CC BY 4.0", "url": "https://sketchfab.com/3d-models/0ca0354c7b2a41bbb84c835ff046e8e5", "retrieved": "2026-12-30"},
    {"title": "Volvo S90 Recharge (Free), modified: only the cabin, wheels and wipers are used, unbranded, simplified and refitted",
     "author": "lazercar", "license": "CC BY 4.0", "url": "https://sketchfab.com/3d-models/9462b07c10244fd4a28d86846dc9e3a9", "retrieved": "2026-12-30"},
    {"title": "Objaverse 1.0 (the copies of both car models that were used)", "author": "Allen Institute for AI", "license": "ODC-By 1.0",
     "url": "https://huggingface.co/datasets/allenai/objaverse", "retrieved": "2026-12-30"},
    {"title": "Engine bay, suspension, exhaust, cargo area, lamps, textures and labels", "author": "Made for this project",
     "license": "Original work", "url": "", "retrieved": "2026-12-30"},
]


def info(nodes):
    ids = {n.removeprefix("part_") for n in nodes if n.startswith("part_")}
    covers = {n.removeprefix("cover_") for n in nodes if n.startswith("cover_")}
    listed = {p["id"] for p in PARTS}
    if ids != listed:
        raise SystemExit(f"Parts without a name: {sorted(ids - listed)}; names without a part: {sorted(listed - ids)}")
    if covers != {c for c, _ in COVERS}:
        raise SystemExit(f"Covers do not match: {sorted(covers ^ {c for c, _ in COVERS})}")
    return {"id": "compact_suv", "name": "Compact SUV", "tracksMileage": True, "parts": PARTS,
            "covers": [{"id": i, "name": n} for i, n in COVERS], "views": VIEWS, "credits": CREDITS}


def nissan(page, name, interval):
    return says(f"Nissan: 2022 Rogue {name} schedule",
                f"https://maintenance-schedules.nissanusa.com/maintenance-schedules/2022/rogue/components/{page}/?LocaleID=en_US&RegionID=1", interval)


# The maker's schedule for a 2022 Rogue in standard driving conditions.
MAKER = {
    "oil": nissan("engine-oil-and-filter", "engine oil and filter", every(12, miles=7500)),
    "rotation": nissan("tires", "tires", every(6, miles=3750)),
    "brakes": nissan("brake-pads-rotors", "brake pads and rotors", every(12, miles=7500)),
    "brake_fluid": nissan("brake-fluid", "brake fluid", every(24, miles=15000)),
    # First change at 105,000 miles or 84 months, then this. The app holds one interval, so the shorter is used.
    "coolant": nissan("engine-coolant", "engine coolant", every(60, miles=75000)),
    "cvt": nissan("cvt-transmission-fluid", "CVT fluid", every(12, miles=7500)),
    "air_filter": nissan("engine-air-filter", "engine air filter", every(48, miles=30000)),
    "cabin_filter": nissan("in-cabin-microfilter", "in-cabin microfilter", every(18, miles=11250)),
    "spark_plugs": nissan("spark-plugs", "spark plugs", every(None, miles=105000)),
    # Checks begin at 30,000 miles or 48 months, then repeat at this interval.
    "belts": nissan("engine-drive-belts", "engine drive belts", every(12, miles=7500)),
    "key_fob": nissan("intelligent-key-battery", "Intelligent Key battery", every(18, miles=11250)),
    "suspension": nissan("axle-suspension-parts", "axle and suspension", every(24, miles=15000)),
    "exhaust": nissan("exhaust-system", "exhaust system", every(24, miles=15000)),
    "steering": nissan("steering-gear-and-linkage", "steering gear and linkage", every(24, miles=15000)),
    "axle_boots": nissan("drive-shaft-boots", "drive shaft boots", every(12, miles=7500)),
    "brake_lines": nissan("brake-lines-cables", "brake lines and cables", every(12, miles=7500)),
    "fuel_lines": nissan("fuel-lines-connections", "fuel lines", every(24, miles=15000)),
}


def upkeep():
    """What to track on each part. Only sourced intervals are filled in (see docs/MODELS.md)."""
    known = {**SUGGESTED, **MAKER}
    tasks = []

    def task(id, part, name, action, batch=None, pro=None, due=None):
        tasks.append({"id": id, "part": part, "name": name, "action": action,
                      **({"suggested": known[due]} if due else {}),
                      **({"batch": batch} if batch else {}), **({"professional": pro} if pro else {})})
    names = {p["id"]: p["name"] for p in PARTS}
    low = lambda part: names[part][0].lower() + names[part][1:]
    for s, _ in SIDES:
        task(f"replace_tire_{s}", f"tire_{s}", f"Replace {low('tire_' + s)}", "replace", "tires", SHOP["tires"])
        task(f"rotate_tire_{s}", f"tire_{s}", f"Rotate {low('tire_' + s)}", "service", "tire_rotation", SHOP["tires"], "rotation")
        task(f"check_pressure_{s}", f"tire_{s}", f"Check {low('tire_' + s)} pressure and tread", "inspect", "tire_pressure", due="tire_check")
        for part, batch in (("brake_pads", "brake_pads"), ("brake_rotor", "brake_discs")):
            task(f"inspect_{part}_{s}", f"{part}_{s}", f"Check {low(f'{part}_{s}')}", "inspect", "brake_check", BRAKES, "brakes")
            task(f"replace_{part}_{s}", f"{part}_{s}", f"Replace {low(f'{part}_{s}')}", "replace", batch, BRAKES)
    task("inspect_spare_tire", "spare_tire", "Check spare tire pressure and condition", "inspect", "tire_pressure", due="tire_check")
    task("change_engine_oil", "engine_oil", "Change engine oil", "replace", "oil_change", SHOP["lift"], "oil")
    task("replace_oil_filter", "oil_filter", "Replace oil filter", "replace", "oil_change", SHOP["lift"], "oil")
    task("check_engine_oil_level", "engine_oil", "Check engine oil level", "inspect", "fluid_levels", due="monthly")
    task("check_coolant_level", "coolant", "Check coolant level, with the engine off and cool", "inspect", "fluid_levels", due="monthly")
    task("replace_coolant", "coolant", "Replace coolant", "replace", None, SHOP["cooling"], "coolant")
    task("check_intercooler_coolant", "intercooler_coolant", "Check intercooler coolant level, with the engine off and cool", "inspect")
    task("replace_brake_fluid", "brake_fluid", "Replace brake fluid", "replace", None, BRAKES, "brake_fluid")
    task("inspect_brake_lines", "brake_lines", "Check brake lines", "inspect", None, BRAKES, "brake_lines")
    task("refill_washer_fluid", "washer_fluid", "Check and refill washer fluid", "service", "fluid_levels", due="monthly")
    task("inspect_transmission_fluid", "transmission_fluid", "Check transmission (CVT) fluid", "inspect", None, SHOP["lift"], "cvt")
    task("replace_transmission_fluid", "transmission_fluid", "Replace transmission (CVT) fluid", "replace", None, SHOP["lift"])
    task("inspect_fuel_lines", "fuel_lines", "Check fuel lines", "inspect", None, SHOP["fuel"], "fuel_lines")
    task("replace_engine_air_filter", "engine_air_filter", "Replace engine air filter", "replace", due="air_filter")
    task("replace_cabin_air_filter", "cabin_air_filter", "Replace cabin air filter", "replace", due="cabin_filter")
    task("replace_spark_plugs", "spark_plugs", "Replace spark plugs", "replace", due="spark_plugs")
    task("test_battery", "battery_12v", "Test 12-volt battery", "inspect", None, SHOP["electrical"], "battery_test")
    task("replace_battery_12v", "battery_12v", "Replace 12-volt battery", "replace", None, SHOP["electrical"])
    task("inspect_drive_belt", "drive_belt", "Check drive belt", "inspect", None, None, "belts")
    task("replace_drive_belt", "drive_belt", "Replace drive belt", "replace")
    task("inspect_radiator_hoses", "radiator_hoses", "Check radiator hoses", "inspect", None, None, "belts_hoses")
    for id, pro in (("radiator_hoses", "cooling"), ("water_pump", "cooling"), ("radiator", "cooling"), ("alternator", "electrical"), ("ac_compressor", "ac_compressor")):
        task(f"replace_{id}", id, f"Replace {low(id)}", "replace", None, SHOP[pro])
    task("replace_key_fob_battery", "key_fob", "Replace key fob battery", "replace", due="key_fob")
    for s in ("left", "right"):
        for id in ("front_strut", "rear_shock", "front_suspension", "rear_suspension"):
            task(f"inspect_{id}_{s}", f"{id}_{s}", f"Check {low(f'{id}_{s}')}", "inspect", "suspension_check", SHOP["lift"], "suspension")
        task(f"replace_front_strut_{s}", f"front_strut_{s}", f"Replace {low('front_strut_' + s)}", "replace", "front_struts", SHOP["spring"])
        task(f"replace_rear_shock_{s}", f"rear_shock_{s}", f"Replace {low('rear_shock_' + s)}", "replace", "rear_shocks", SHOP["lift"])
        task(f"inspect_cv_axle_{s}", f"cv_axle_{s}", f"Check {low('cv_axle_' + s)} boots", "inspect", "axle_check", SHOP["lift"], "axle_boots")
        for id in ("headlight", "taillight"):
            task(f"check_{id}_{s}", f"{id}_{s}", f"Check {low(f'{id}_{s}')} works", "inspect", "light_check")
            task(f"replace_{id}_{s}", f"{id}_{s}", f"Replace {low(f'{id}_{s}')}", "replace", f"{id}s", SHOP["electrical"])
        task(f"replace_wiper_{s}", f"wiper_{s}", f"Replace {low('wiper_' + s)}", "replace", "wipers", due="wipers")
    task("replace_wiper_rear", "wiper_rear", "Replace rear wiper blade", "replace", "wipers", due="wipers")
    task("inspect_steering", "steering", "Check steering gear and linkage", "inspect", "suspension_check", SHOP["steering"], "steering")
    task("check_alignment", "steering", "Check wheel alignment", "inspect", None, SHOP["steering"], "yearly")
    task("inspect_exhaust", "exhaust", "Check exhaust and muffler", "inspect", None, SHOP["lift"], "exhaust")
    task("replace_catalytic_converter", "catalytic_converter", "Replace catalytic converter", "replace", None, SHOP["lift"])
    task("inspect_airbags", "airbags", "Check for airbag recalls", "inspect", None, SHOP["airbags"], "recalls")
    task("inspect_seat_belts", "seat_belts", "Check seat belts for wear", "inspect", None, SHOP["seat_belts"])
    task("renew_registration", "license_plate", "Renew registration", "service")
    task("state_inspection", "license_plate", "Pass vehicle inspection", "inspect")
    return json.dumps({"tasks": tasks}, indent=2, ensure_ascii=False) + "\n"
