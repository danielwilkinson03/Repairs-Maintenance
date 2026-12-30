"""Plain names, groups, camera views and upkeep tasks for the sedan."""
import json

SIDES = (("front_left", "Front left"), ("front_right", "Front right"), ("rear_left", "Rear left"), ("rear_right", "Rear right"))
UNDER = ["underbody"]
PARTS = []


def add(id, name, group, *hidden):
    PARTS.append({"id": id, "name": name, "group": group, **({"hiddenBy": list(hidden)} if hidden else {})})


for s, n in SIDES:
    add(f"tire_{s}", f"{n} tire", "Tires and brakes")
for s, n in SIDES:
    add(f"brake_pads_{s}", f"{n} brake pads", "Tires and brakes", f"wheel_{s}")
for s, n in SIDES:
    add(f"brake_rotor_{s}", f"{n} brake disc", "Tires and brakes", f"wheel_{s}")
add("spare_tire", "Spare tire", "Tires and brakes", "trunk")
for id, name in (("engine_oil", "Engine oil"), ("coolant", "Coolant"), ("brake_fluid", "Brake fluid"),
                 ("washer_fluid", "Washer fluid")):
    add(id, name, "Fluids", "hood")
add("transmission_fluid", "Transmission fluid", "Fluids", *UNDER)
add("engine_air_filter", "Engine air filter", "Filters", "hood")
add("cabin_air_filter", "Cabin air filter", "Filters", "hood")
add("oil_filter", "Oil filter", "Filters", *UNDER)
add("fuel_filter", "Fuel filter", "Filters", *UNDER)
for id, name in (("battery_12v", "12-volt battery"), ("spark_plugs", "Spark plugs"), ("drive_belt", "Drive belt"),
                 ("timing_belt", "Timing belt"), ("water_pump", "Water pump"), ("alternator", "Alternator"),
                 ("ac_compressor", "Air conditioning compressor"), ("radiator", "Radiator"),
                 ("radiator_hoses", "Radiator hoses")):
    add(id, name, "Engine", "hood")
for s in ("left", "right"):
    n = s.capitalize()
    add(f"front_strut_{s}", f"{n} front strut", "Steering and suspension", f"wheel_front_{s}")
    add(f"rear_shock_{s}", f"{n} rear shock absorber", "Steering and suspension", f"wheel_rear_{s}")
    add(f"front_suspension_{s}", f"{n} front lower arm and ball joint", "Steering and suspension", f"wheel_front_{s}")
    add(f"rear_suspension_{s}", f"{n} rear suspension arms", "Steering and suspension", f"wheel_rear_{s}")
    add(f"cv_axle_{s}", f"{n} drive axle", "Steering and suspension", f"wheel_front_{s}", *UNDER)
add("steering", "Steering and wheel alignment", "Steering and suspension", *UNDER)
add("exhaust", "Exhaust and muffler", "Exhaust", *UNDER)
add("catalytic_converter", "Catalytic converter", "Exhaust", *UNDER)
for s in ("left", "right"):
    n = s.capitalize()
    add(f"headlight_{s}", f"{n} headlight", "Lights and visibility")
    add(f"taillight_{s}", f"{n} taillight", "Lights and visibility")
    add(f"wiper_{s}", f"{n} wiper blade", "Lights and visibility")
add("airbags", "Airbags", "Safety", "door_front_left")
add("seat_belts", "Seat belts", "Safety", "door_front_left", "door_rear_left")
add("license_plate", "Registration and inspection", "Paperwork")

COVERS = [("hood", "Hood"), ("trunk", "Trunk lid"), ("underbody", "Underbody panels")]
COVERS += [(f"door_{s}", f"{n} door") for s, n in SIDES] + [(f"wheel_{s}", f"{n} wheel") for s, n in SIDES]

VIEWS = [
    {"id": "under_hood", "name": "Under the hood", "target": [0.0, 0.72, 1.75], "distance": 2.6, "yaw": 0, "pitch": 52},
    {"id": "front_left_wheel", "name": "Front left wheel", "target": [0.8, 0.40, 1.61], "distance": 2.0, "yaw": 70, "pitch": 12},
    {"id": "rear_left_wheel", "name": "Rear left wheel", "target": [0.8, 0.40, -1.33], "distance": 2.0, "yaw": 110, "pitch": 12},
    {"id": "underneath", "name": "Underneath", "target": [0.0, 0.3, 0.0], "distance": 6.5, "yaw": 60, "pitch": -48},
    {"id": "inside", "name": "Inside", "target": [0.0, 0.85, 0.2], "distance": 3.0, "yaw": 112, "pitch": 16},
    {"id": "trunk", "name": "Trunk", "target": [0.0, 0.7, -1.8], "distance": 2.8, "yaw": 180, "pitch": 38},
]

CREDITS = [
    {"title": "Volvo S90 Recharge (Free), modified: badges and lettering removed, simplified, recolored, screens redrawn, parts added. Not affiliated with or endorsed by the car's maker", "author": "lazercar", "license": "CC BY 4.0",
     "url": "https://sketchfab.com/3d-models/9462b07c10244fd4a28d86846dc9e3a9", "retrieved": "2026-12-30"},
    {"title": "Objaverse 1.0 (the copy of the car model that was used)", "author": "Allen Institute for AI", "license": "ODC-By 1.0",
     "url": "https://huggingface.co/datasets/allenai/objaverse", "retrieved": "2026-12-30"},
    {"title": "Engine bay, suspension, exhaust, trunk, textures and labels", "author": "Made for this project",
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
    return {"id": "sedan", "name": "Sedan", "tracksMileage": True, "parts": PARTS,
            "covers": [{"id": i, "name": n} for i, n in COVERS], "views": VIEWS, "credits": CREDITS}


BRAKES = "Brakes stop the car. Unless you are trained to work on them, have a repair shop do it."
SHOP = {
    "timing_belt": "The engine can be ruined if this is fitted wrongly. Have a repair shop do it.",
    "ac_compressor": "The refrigerant is under high pressure and must be handled by a certified technician.",
    "airbags": "You can look up recalls yourself. Leave any airbag repair to a trained technician, because an airbag can go off and injure you.",
    "seat_belts": "You can look the belts over yourself. Leave replacing them to a trained technician, because many hold small explosive charges.",
    "cooling": "Hot coolant is under pressure and can scald you. Never open the system while the engine is hot. If you aren't sure of the work, have a repair shop do it.",
    "tires": "The car must be safely lifted and the wheels tightened correctly. A tire shop can do it.",
    "steering": "Alignment needs a shop's measuring equipment, and loose steering parts are dangerous.",
    "spring": "Springs are held under great force and can injure you. Have a repair shop do it.",
    "lift": "This is under the car, which must be safely lifted. Have a repair shop do it.",
    "electrical": "Car batteries and wiring can burn, spark or shock. If you aren't sure of the work, have a repair shop do it.",
    "fuel": "Fuel lines are pressurized and can catch fire. Have a repair shop do it.",
}


def every(count, unit="months", miles=None):
    return {**({"every": {"count": count, "unit": unit}} if count else {}), **({"miles": miles} if miles else {})}


def says(title, url, interval, checked="2026-12-30"):
    return {**interval, "source": {"title": title, "url": url, "checked": checked}}


# Advice that holds for cars in general. Where a source gives a range, the shorter end is used.
# Brakes, tires and electrical items may only use a manufacturer or official source (docs/SECURITY.md).
# Left without an interval because it depends on the exact car (its manual decides) or no such source was found: oil,
# coolant and transmission fluid changes, filters, spark plugs, belts, water pump, light checks, and parts replaced
# when worn, such as tires, brake pads and the battery.
NHTSA_TIRES = ("NHTSA: Tire Safety Ratings and Awareness", "https://www.nhtsa.gov/vehicle-safety/tires")
AAA_LIST = ("AAA: Time-Stamped Car Maintenance Checklist", "https://www.aaa.com/autorepair/articles/time-stamped-car-maintenance-checklist")
AAA_TIPS = ("AAA: 10 Car Maintenance Tips to Help Prevent Major Repairs",
            "https://www.aaa.com/autorepair/articles/10-car-maintenance-tips-to-help-prevent-major-repairs")
BOSCH_BRAKES = ("Bosch Car Service: Brake Service", "https://www.boschcarservice.com/ie/en/services/brake-service/brake-repair/")
SUGGESTED = {
    "tire_check": says(*NHTSA_TIRES, every(1)),  # pressure of all tires and the spare, and tread, at least monthly
    "tire_rotation": says(*NHTSA_TIRES, every(None, miles=5000)),  # 5,000 to 8,000 miles
    "monthly": says(*AAA_LIST, every(1)),  # fluid levels
    "yearly": says(*AAA_LIST, every(12, miles=12000)),  # suspension, steering, alignment; 12,000 to 15,000 miles
    "belts_hoses": says(*AAA_TIPS, every(6)),  # twice a year
    "battery_test": says("Interstate Batteries: FAQs", "https://www.interstatebatteries.com/support/faqs", every(6)),  # semiannually
    "brakes": says(*BOSCH_BRAKES, every(12)),  # at least once a year; covers discs and pads
    "brake_fluid": says(*BOSCH_BRAKES, every(24)),  # every two years
    "air_filter": says(*AAA_TIPS, every(None, miles=7500)),  # inspect about every 7,500 miles
    "wipers": says("Car Care Council: Vehicle Systems Overview", "https://carcare.org/car-care-resource/vehicle-systems-overview",
                   every(6)),  # check and change about every six months
    "exhaust": says("CDC: Carbon Monoxide Poisoning Basics", "https://www.cdc.gov/carbon-monoxide/about/index.html",
                    every(12)),  # have a mechanic check it every year
    "recalls": says("NHTSA: Vehicle Safety Recalls Week", "https://www.nhtsa.gov/recalls/vehicle-safety-recalls-week",
                    every(6)),  # at least twice a year
}


def upkeep():
    """What to track on each part. Only sourced intervals are filled in (see docs/MODELS.md)."""
    tasks = []

    def task(id, part, name, action, batch=None, pro=None, due=None):
        tasks.append({"id": id, "part": part, "name": name, "action": action,
                      **({"suggested": SUGGESTED[due]} if due else {}),
                      **({"batch": batch} if batch else {}), **({"professional": pro} if pro else {})})
    names = {p["id"]: p["name"] for p in PARTS}
    low = lambda part: names[part][0].lower() + names[part][1:]
    for s, _ in SIDES:
        task(f"replace_tire_{s}", f"tire_{s}", f"Replace {low('tire_' + s)}", "replace", "tires", SHOP["tires"])
        task(f"rotate_tire_{s}", f"tire_{s}", f"Rotate {low('tire_' + s)}, if the car's manual allows it", "service", "tire_rotation", SHOP["tires"], "tire_rotation")
        task(f"check_pressure_{s}", f"tire_{s}", f"Check {low('tire_' + s)} pressure and tread", "inspect", "tire_pressure", due="tire_check")
        for part in ("brake_pads", "brake_rotor"):
            task(f"inspect_{part}_{s}", f"{part}_{s}", f"Check {low(f'{part}_{s}')}", "inspect", "brake_check", BRAKES, "brakes")
        task(f"replace_brake_pads_{s}", f"brake_pads_{s}", f"Replace {low('brake_pads_' + s)}", "replace", "brake_pads", BRAKES)
        task(f"replace_brake_rotor_{s}", f"brake_rotor_{s}", f"Replace {low('brake_rotor_' + s)}", "replace", "brake_discs", BRAKES)
    task("inspect_spare_tire", "spare_tire", "Check spare tire pressure and condition", "inspect", "tire_pressure", due="tire_check")
    task("change_engine_oil", "engine_oil", "Change engine oil", "replace", "oil_change", SHOP["lift"])
    task("replace_oil_filter", "oil_filter", "Replace oil filter", "replace", "oil_change", SHOP["lift"])
    task("replace_brake_fluid", "brake_fluid", "Replace brake fluid", "replace", None, BRAKES, "brake_fluid")
    task("refill_washer_fluid", "washer_fluid", "Check and refill washer fluid", "service", "fluid_levels", due="monthly")
    task("check_engine_oil_level", "engine_oil", "Check engine oil level", "inspect", "fluid_levels", due="monthly")
    task("check_coolant_level", "coolant", "Check coolant level, with the engine off and cool", "inspect", "fluid_levels", due="monthly")
    task("replace_transmission_fluid", "transmission_fluid", "Replace transmission fluid", "replace", None, SHOP["lift"])
    task("replace_fuel_filter", "fuel_filter", "Replace fuel filter", "replace", None, SHOP["fuel"])
    for id in ("coolant", "engine_air_filter", "cabin_air_filter", "battery_12v", "spark_plugs", "drive_belt",
               "water_pump", "alternator", "radiator", "radiator_hoses"):
        task(f"replace_{id}", id, f"Replace {low(id)}", "replace",
             pro=SHOP["electrical"] if id in ("battery_12v", "alternator") else
             SHOP["cooling"] if id in ("coolant", "water_pump", "radiator", "radiator_hoses") else None)
    task("test_battery", "battery_12v", "Test 12-volt battery", "inspect", None, SHOP["electrical"], "battery_test")
    task("inspect_engine_air_filter", "engine_air_filter", "Check engine air filter", "inspect", due="air_filter")
    task("inspect_drive_belt", "drive_belt", "Check drive belt", "inspect", "belts_and_hoses", due="belts_hoses")
    task("inspect_radiator_hoses", "radiator_hoses", "Check radiator hoses", "inspect", "belts_and_hoses", due="belts_hoses")
    task("replace_timing_belt", "timing_belt", "Replace timing belt", "replace", None, SHOP["timing_belt"])
    task("replace_ac_compressor", "ac_compressor", "Replace air conditioning compressor", "replace", None, SHOP["ac_compressor"])
    for s in ("left", "right"):
        task(f"replace_front_strut_{s}", f"front_strut_{s}", f"Replace {low('front_strut_' + s)}", "replace", "front_struts", SHOP["spring"])
        task(f"replace_rear_shock_{s}", f"rear_shock_{s}", f"Replace {low('rear_shock_' + s)}", "replace", "rear_shocks", SHOP["lift"])
        for id in ("front_strut", "rear_shock", "front_suspension", "rear_suspension"):
            task(f"inspect_{id}_{s}", f"{id}_{s}", f"Check {low(f'{id}_{s}')}", "inspect", "suspension_check", SHOP["lift"], "yearly")
        task(f"inspect_cv_axle_{s}", f"cv_axle_{s}", f"Check {low('cv_axle_' + s)}", "inspect", "axle_check", SHOP["lift"])
        for id in ("headlight", "taillight"):
            task(f"check_{id}_{s}", f"{id}_{s}", f"Check {low(f'{id}_{s}')} works", "inspect", "light_check")
        task(f"replace_headlight_{s}", f"headlight_{s}", f"Replace {low('headlight_' + s)}", "replace", "headlights", SHOP["electrical"])
        task(f"replace_taillight_{s}", f"taillight_{s}", f"Replace {low('taillight_' + s)}", "replace", "taillights", SHOP["electrical"])
        task(f"replace_wiper_{s}", f"wiper_{s}", f"Replace {low('wiper_' + s)}", "replace", "wipers", due="wipers")
    task("check_steering", "steering", "Check steering and wheel alignment", "inspect", "suspension_check", SHOP["steering"], "yearly")
    task("inspect_exhaust", "exhaust", "Check exhaust and muffler", "inspect", None, SHOP["lift"], "exhaust")
    task("replace_catalytic_converter", "catalytic_converter", "Replace catalytic converter", "replace", None, SHOP["lift"])
    task("inspect_airbags", "airbags", "Check for airbag recalls", "inspect", None, SHOP["airbags"], "recalls")
    task("inspect_seat_belts", "seat_belts", "Check seat belts for wear", "inspect", None, SHOP["seat_belts"])
    task("renew_registration", "license_plate", "Renew registration", "service")
    task("state_inspection", "license_plate", "Pass vehicle inspection", "inspect")
    return json.dumps({"tasks": tasks}, indent=2, ensure_ascii=False) + "\n"
