"""Generate animation_manifest.json — the single source of truth for all 300 animation entries.

Name lists follow the supplied manifest exactly (001-265) plus 35 original premium
emotes (266-300) completing the Premium VFX Emotes category.
"""
import json, os

CATEGORIES = [
    ("Basic Idle & Movement", [
        "Idle_Normal", "Idle_Breathing", "Idle_Relaxed", "Idle_Alert", "Idle_Combat",
        "Idle_Look_Left", "Idle_Look_Right", "Idle_Look_Up", "Idle_Look_Down",
        "Idle_Check_Weapon", "Walk_Forward", "Walk_Backward", "Walk_Left", "Walk_Right",
        "Walk_Forward_Left", "Walk_Forward_Right", "Walk_Backward_Left", "Walk_Backward_Right",
        "Turn_Left_45", "Turn_Right_45", "Turn_Left_90", "Turn_Right_90",
        "Turn_Left_180", "Turn_Right_180", "Walk_Stop"]),
    ("Running & Sprinting", [
        "Run_Forward", "Run_Backward", "Run_Left", "Run_Right",
        "Run_Forward_Left", "Run_Forward_Right", "Run_Backward_Left", "Run_Backward_Right",
        "Sprint_Forward", "Sprint_Forward_Left", "Sprint_Forward_Right",
        "Sprint_Start", "Sprint_Stop", "Run_To_Sprint", "Sprint_To_Run"]),
    ("Jumping & Landing", [
        "Jump_Start", "Jump_Up", "Jump_Air", "Jump_Forward", "Jump_Backward",
        "Jump_Left", "Jump_Right", "Jump_Run", "Jump_Sprint",
        "Fall_Short", "Fall_Long", "Fall_Free", "Land_Soft", "Land_Hard", "Land_Roll"]),
    ("Crouch Movement", [
        "Stand_To_Crouch", "Crouch_To_Stand", "Crouch_Idle", "Crouch_Forward",
        "Crouch_Backward", "Crouch_Left", "Crouch_Right",
        "Crouch_Forward_Left", "Crouch_Forward_Right", "Crouch_Backward_Left",
        "Crouch_Backward_Right", "Crouch_Turn_Left", "Crouch_Turn_Right",
        "Crouch_Aim", "Crouch_Fire"]),
    ("Prone Movement", [
        "Stand_To_Prone", "Prone_To_Stand", "Crouch_To_Prone", "Prone_To_Crouch",
        "Prone_Idle", "Prone_Forward", "Prone_Backward", "Prone_Left", "Prone_Right",
        "Prone_Aim", "Prone_Fire", "Prone_Reload"]),
    ("Weapon Handling", [
        "Rifle_Idle", "Rifle_Equip", "Rifle_Unequip", "SMG_Idle", "SMG_Equip",
        "SMG_Unequip", "Shotgun_Idle", "Shotgun_Equip", "Shotgun_Unequip",
        "Sniper_Idle", "Sniper_Equip", "Sniper_Unequip", "Pistol_Idle", "Pistol_Equip",
        "Pistol_Unequip", "Dual_Pistol_Idle", "Dual_Pistol_Equip", "LMG_Idle",
        "LMG_Equip", "Weapon_Switch_Primary", "Weapon_Switch_Secondary",
        "Weapon_Holster", "Weapon_Draw", "Weapon_Inspect", "Weapon_Lower"]),
    ("Shooting & Aiming", [
        "Rifle_Hip_Fire", "Rifle_ADS_Fire", "Rifle_Auto_Fire", "SMG_Hip_Fire",
        "SMG_ADS_Fire", "Shotgun_Fire", "Shotgun_Pump", "Sniper_Fire", "Sniper_Bolt",
        "Pistol_Fire", "Dual_Pistol_Fire", "LMG_Fire", "Aim_Start", "Aim_Idle",
        "Aim_End", "Aim_Up", "Aim_Down", "Aim_Left", "Aim_Right", "Recoil_Recovery"]),
    ("Reloading", [
        "Rifle_Reload", "Rifle_Empty_Reload", "SMG_Reload", "SMG_Empty_Reload",
        "Shotgun_Reload_Start", "Shotgun_Insert_Shell", "Shotgun_Reload_End",
        "Double_Barrel_Reload", "Sniper_Reload", "Sniper_Empty_Reload",
        "Pistol_Reload", "Pistol_Empty_Reload", "Dual_Pistol_Reload", "LMG_Reload",
        "Reload_Cancel"]),
    ("Melee Combat", [
        "Fist_Idle", "Punch_Left", "Punch_Right", "Punch_Combo", "Punch_Heavy",
        "Kick_Front", "Melee_Equip", "Melee_Unequip", "Melee_Swing_Left",
        "Melee_Swing_Right", "Melee_Overhead", "Melee_Inspect"]),
    ("Grenade & Gloo Wall", [
        "Grenade_Equip", "Grenade_Hold", "Grenade_Prepare", "Grenade_Aim",
        "Grenade_Throw", "Grenade_Throw_Low", "Grenade_Cancel", "Smoke_Throw",
        "GlooWall_Equip", "GlooWall_Aim", "GlooWall_Place", "GlooWall_Cancel"]),
    ("Medikit & Healing", [
        "Medikit_Take_Out", "Medikit_Start", "Medikit_Use_Loop", "Medikit_Finish",
        "Medikit_Cancel", "Bandage_Use", "Healing_Injection", "Energy_Drink",
        "Mushroom_Eat", "Armor_Repair", "Helmet_Repair", "Healing_Item_Store"]),
    ("Damage & Death", [
        "Hit_Front", "Hit_Back", "Hit_Left", "Hit_Right", "Hit_Head", "Hit_Chest",
        "Hit_Arm_Left", "Hit_Arm_Right", "Hit_Leg_Left", "Hit_Leg_Right",
        "Low_HP_Idle", "Low_HP_Run", "Stagger_Backward", "Stagger_Forward",
        "Death_Front", "Death_Back", "Death_Left", "Death_Right"]),
    ("Knockdown & Revive", [
        "Knockdown_Start", "Knockdown_Idle", "Knockdown_Crawl_Forward",
        "Knockdown_Crawl_Backward", "Knockdown_Crawl_Left", "Knockdown_Crawl_Right",
        "Knockdown_Death", "Revive_Start", "Revive_Loop", "Revive_Finish",
        "Being_Revived", "Self_Revive"]),
    ("Environmental Interaction", [
        "Pickup_Ground", "Pickup_Standing", "Pickup_Weapon", "Pickup_Ammo",
        "Loot_Box_Open", "Loot_Box_Search", "Door_Open", "Door_Close",
        "Window_Vault", "Wall_Vault", "Fence_Vault", "Ladder_Enter",
        "Ladder_Climb_Up", "Ladder_Climb_Down", "Ladder_Exit"]),
    ("Swimming", [
        "Water_Enter", "Water_Exit", "Swim_Idle", "Swim_Forward", "Swim_Backward",
        "Swim_Left", "Swim_Right", "Swim_Fast", "Swim_Dive", "Swim_Surface"]),
    ("Vehicle Interaction", [
        "Car_Enter", "Car_Exit", "Car_Driver_Idle", "Car_Steer_Left",
        "Car_Steer_Right", "Car_Passenger_Idle", "Bike_Mount", "Bike_Dismount",
        "Bike_Ride", "Bike_Lean_Left", "Bike_Lean_Right", "Vehicle_Passenger_Aim"]),
    ("Parachute & Skydiving", [
        "Plane_Jump", "Skydive_Start", "Skydive_Idle", "Skydive_Forward",
        "Skydive_Left", "Skydive_Right", "Parachute_Open", "Parachute_Glide",
        "Parachute_Steer", "Parachute_Land"]),
    ("Lobby & Victory", [
        "Lobby_Enter", "Lobby_Idle", "Lobby_Weapon_Show", "Lobby_Character_Select",
        "Lobby_Ready", "Match_Introduction", "Victory_Pose", "Victory_Celebration",
        "MVP_Showcase", "Defeat_Reaction"]),
    ("Premium VFX Emotes", [
        "Emote_Flame_Dancer", "Emote_Frost_Snowfall", "Emote_Neon_Sweep",
        "Emote_Robo_Circuit", "Emote_Karate_Burst", "Emote_Zombie_Shuffle",
        "Emote_Golden_Rain", "Emote_DJ_Drop", "Emote_Star_Strut",
        "Emote_Space_Walk", "Emote_Thunder_Clasp", "Emote_Bubble_Pop",
        "Emote_Rose_Salute", "Emote_Dragon_Breath", "Emote_Orbit_Head",
        "Emote_Pixel_Dance", "Emote_Sakura_Drift", "Emote_Voltage_Groove",
        "Emote_Mystic_Chant", "Emote_Bull_Horn", "Emote_Firework_Burst",
        "Emote_Angel_Ascent", "Emote_Demon_Fall", "Emote_Kings_Crowning",
        "Emote_Holo_Salute", "Emote_Typhoon_Spin", "Emote_Lava_Step",
        "Emote_Aqua_Wave", "Emote_Solar_Flare", "Emote_Gravity_Flip",
        "Emote_Energy_Barrage", "Emote_Mecha_Stomp", "Emote_Celestial_Zen",
        "Emote_Champion_Rise", "Emote_Final_Clash"]),
]

# --- per-category defaults -------------------------------------------------
def defaults(cat):
    return {
        "Basic Idle & Movement":   dict(duration=2.0, loop=False, layer="fullbody", crossfade=0.16),
        "Running & Sprinting":     dict(duration=1.0, loop=True,  layer="fullbody", crossfade=0.20),
        "Jumping & Landing":       dict(duration=1.0, loop=False, layer="fullbody", crossfade=0.12),
        "Crouch Movement":         dict(duration=1.2, loop=True,  layer="lowerbody", crossfade=0.15),
        "Prone Movement":          dict(duration=1.5, loop=True,  layer="fullbody",  crossfade=0.18),
        "Weapon Handling":         dict(duration=1.2, loop=False, layer="upperbody", crossfade=0.22),
        "Shooting & Aiming":       dict(duration=0.6, loop=False, layer="upperbody", crossfade=0.10),
        "Reloading":               dict(duration=2.2, loop=False, layer="upperbody", crossfade=0.15),
        "Melee Combat":            dict(duration=0.9, loop=False, layer="fullbody",  crossfade=0.12),
        "Grenade & Gloo Wall":     dict(duration=1.6, loop=False, layer="upperbody", crossfade=0.15),
        "Medikit & Healing":       dict(duration=2.6, loop=False, layer="fullbody",  crossfade=0.20),
        "Damage & Death":          dict(duration=1.1, loop=False, layer="fullbody",  crossfade=0.08),
        "Knockdown & Revive":      dict(duration=2.0, loop=False, layer="fullbody",  crossfade=0.12),
        "Environmental Interaction": dict(duration=1.4, loop=False, layer="fullbody", crossfade=0.15),
        "Swimming":                dict(duration=1.6, loop=True,  layer="fullbody",  crossfade=0.25),
        "Vehicle Interaction":     dict(duration=1.5, loop=False, layer="fullbody",  crossfade=0.25),
        "Parachute & Skydiving":   dict(duration=2.0, loop=True,  layer="fullbody",  crossfade=0.30),
        "Lobby & Victory":         dict(duration=3.0, loop=False, layer="fullbody",  crossfade=0.25),
        "Premium VFX Emotes":      dict(duration=6.0, loop=False, layer="fullbody",  crossfade=0.25),
    }[cat]

LOCO = {"Walk": 1.4, "Run": 3.6, "Sprint": 6.2, "Crouch": 1.1, "Prone": 0.7,
        "Swim": 1.6, "Swim_Fast": 2.6, "Knockdown_Crawl": 0.6, "Skydive": 12.0,
        "Parachute": 6.0, "Bike": 8.0, "Ladder_Climb": 0.8}

WEAPONS = ["Rifle", "SMG", "Shotgun", "Sniper", "Pistol", "Dual_Pistol", "LMG", "Melee", "Unarmed"]

# locomotion direction encoded in name
# direction vectors in world XZ: character faces +Z, character LEFT = +X
DIRS = {"Forward": (0, 1), "Backward": (0, -1), "Left": (1, 0), "Right": (-1, 0),
        "Forward_Left": (0.7071, 0.7071), "Forward_Right": (-0.7071, 0.7071),
        "Backward_Left": (0.7071, -0.7071), "Backward_Right": (-0.7071, -0.7071)}


def classify(name, cat):
    """Return dict of gameplay metadata derived from name+category."""
    meta = {}
    # locomotion
    for key, speed in LOCO.items():
        if name.startswith(key + "_") or name == key:
            meta["locomotion"] = {"gait": key, "speed": speed}
            for d in sorted(DIRS, key=len, reverse=True):
                if name.endswith(d):
                    meta["locomotion"]["direction"] = list(DIRS[d])
                    meta["locomotion"]["direction_name"] = d
                    break
            break
    if "Turn_" in name:
        side = "left" if "Left" in name else "right"
        tokens = [t for t in name.split("_") if t.isdigit()]
        angle = int(tokens[0]) if tokens else 45
        meta["turn"] = {"side": side, "degrees": angle}
    # weapon
    for w in WEAPONS:
        if name.startswith(w + "_"):
            meta["weapon"] = w
            break
    if name.startswith(("Aim_", "Recoil_")):
        meta.setdefault("weapon", "Rifle")
        meta["aim"] = True
    if "Fire" in name or name.endswith("_Fire"):
        meta["fires"] = True
    if "Reload" in name or "Insert_Shell" in name:
        meta["reloads"] = True
    if name.startswith("Hit_"):
        dirn = name.split("_")[1].lower()
        meta["damage"] = {"direction": dirn, "part": "head" if dirn == "head" else
                          ("chest" if dirn == "chest" else None)}
    if name.startswith("Death_"):
        meta["damage"] = {"direction": name.split("_")[1].lower(), "lethal": True}
    if name.startswith("Emote_"):
        meta["emote"] = {"premium": True, "signature_vfx": True}
    if name in ("Lobby_Ready", "Match_Introduction", "Victory_Pose", "Victory_Celebration",
                "MVP_Showcase", "Defeat_Reaction"):
        meta["emote"] = {"premium": False}
    if "Throw" in name or "GlooWall" in name:
        meta["deployable"] = True
    if name.startswith("Medikit") or name in ("Bandage_Use", "Healing_Injection",
                                              "Energy_Drink", "Mushroom_Eat",
                                              "Armor_Repair", "Helmet_Repair",
                                              "Healing_Item_Store"):
        meta["healing"] = True
    if name.startswith("Grenade") or name == "Smoke_Throw":
        meta["throwable"] = True
    if "Vault" in name or "Ladder" in name or "Pickup" in name or "Loot" in name or "Door" in name:
        meta["interaction"] = True
    if "Revive" in name or "Knockdown" in name:
        meta["revive"] = True
    if name.startswith("Skydive") or name.startswith("Parachute") or name == "Plane_Jump":
        meta["air"] = True
    if name.startswith("Bike") or name.startswith("Car_") or name.startswith("Vehicle_"):
        meta["vehicle"] = True
    if "Jump" in name or "Fall_" in name or "Land_" in name:
        meta["air"] = True
    return meta


# durations override for specific clips
DURATION_OVERRIDE = {
    "Idle_Normal": 4.0, "Idle_Breathing": 4.0, "Idle_Relaxed": 4.0, "Idle_Alert": 3.0,
    "Idle_Combat": 3.0, "Idle_Look_Left": 2.4, "Idle_Look_Right": 2.4,
    "Idle_Look_Up": 2.4, "Idle_Look_Down": 2.4, "Idle_Check_Weapon": 3.0,
    "Walk_Stop": 0.9, "Sprint_Start": 0.8, "Sprint_Stop": 0.9,
    "Run_To_Sprint": 0.7, "Sprint_To_Run": 0.7,
    "Jump_Start": 0.5, "Jump_Up": 0.9, "Jump_Air": 1.2, "Jump_Forward": 1.1,
    "Jump_Backward": 1.1, "Jump_Left": 1.1, "Jump_Right": 1.1, "Jump_Run": 0.9,
    "Jump_Sprint": 0.9, "Fall_Short": 0.7, "Fall_Long": 1.4, "Fall_Free": 1.6,
    "Land_Soft": 0.7, "Land_Hard": 1.1, "Land_Roll": 1.4,
    "Stand_To_Crouch": 0.6, "Crouch_To_Stand": 0.6,
    "Crouch_Turn_Left": 1.0, "Crouch_Turn_Right": 1.0,
    "Stand_To_Prone": 1.1, "Prone_To_Stand": 1.3, "Crouch_To_Prone": 0.9,
    "Prone_To_Crouch": 0.9,
    "Aim_Start": 0.25, "Aim_End": 0.3, "Aim_Up": 0.5, "Aim_Down": 0.5,
    "Aim_Left": 0.5, "Aim_Right": 0.5, "Recoil_Recovery": 0.45,
    "Shotgun_Pump": 0.7, "Sniper_Bolt": 0.9,
    "Punch_Combo": 1.4, "Punch_Heavy": 1.0, "Kick_Front": 1.0,
    "Grenade_Throw": 1.2, "Grenade_Throw_Low": 1.1, "Smoke_Throw": 1.2,
    "GlooWall_Place": 1.1, "Medikit_Use_Loop": 3.0,
    "Death_Front": 1.4, "Death_Back": 1.4, "Death_Left": 1.4, "Death_Right": 1.4,
    "Knockdown_Start": 0.9, "Knockdown_Death": 1.6, "Revive_Start": 1.2,
    "Revive_Loop": 3.0, "Revive_Finish": 1.4, "Being_Revived": 3.0,
    "Self_Revive": 3.5,
    "Loot_Box_Open": 1.0, "Loot_Box_Search": 2.2, "Window_Vault": 1.3,
    "Wall_Vault": 1.2, "Fence_Vault": 1.2, "Ladder_Enter": 1.0, "Ladder_Exit": 1.0,
    "Water_Enter": 1.2, "Water_Exit": 1.2,
    "Car_Enter": 1.6, "Car_Exit": 1.6, "Bike_Mount": 1.4, "Bike_Dismount": 1.4,
    "Plane_Jump": 1.4, "Parachute_Open": 1.2, "Parachute_Land": 1.4,
    "Skydive_Start": 1.5,
    "Lobby_Enter": 2.5, "Lobby_Weapon_Show": 3.5, "Lobby_Character_Select": 3.0,
    "Lobby_Ready": 2.5, "Match_Introduction": 4.0, "Victory_Pose": 4.0,
    "Victory_Celebration": 5.0, "MVP_Showcase": 5.5, "Defeat_Reaction": 4.0,
}

LOOP_OVERRIDES_FALSE = [  # one-shot clips living in loop-happy categories
    "Swim_Dive", "Swim_Surface", "Water_Enter", "Water_Exit",
]

LOOP_OVERRIDES_TRUE = [  # clips that should loop
    "Idle_Normal", "Idle_Breathing", "Idle_Relaxed", "Idle_Alert", "Idle_Combat",
    "Crouch_Idle", "Prone_Idle", "Rifle_Idle", "SMG_Idle", "Shotgun_Idle",
    "Sniper_Idle", "Pistol_Idle", "Dual_Pistol_Idle", "LMG_Idle", "Fist_Idle",
    "Aim_Idle", "Grenade_Hold", "Medikit_Use_Loop", "Low_HP_Idle",
    "Knockdown_Idle", "Knockdown_Crawl_Forward", "Knockdown_Crawl_Backward",
    "Knockdown_Crawl_Left", "Knockdown_Crawl_Right", "Revive_Loop",
    "Being_Revived", "Swim_Idle", "Swim_Forward", "Swim_Backward", "Swim_Left",
    "Swim_Right", "Swim_Fast", "Car_Driver_Idle", "Car_Passenger_Idle",
    "Bike_Ride", "Parachute_Glide", "Skydive_Idle", "Skydive_Forward",
    "Skydive_Left", "Skydive_Right", "Lobby_Idle", "Prone_Aim", "Crouch_Aim",
] + [f"Walk_{d}" for d in DIRS] + [f"Run_{d}" for d in DIRS] + \
    [f"Crouch_{d}" for d in DIRS] + [f"Prone_{d}" for d in ("Forward", "Backward", "Left", "Right")] + \
    [f"Swim_{d}" for d in ("Left", "Right")] + ["Ladder_Climb_Up", "Ladder_Climb_Down"]

# emote duration targets: short 2-4, standard 4-7, premium 6-10, loops seamless
EMOTE_DURATIONS = {
    "Emote_Flame_Dancer": 8.0, "Emote_Frost_Snowfall": 7.0, "Emote_Neon_Sweep": 6.5,
    "Emote_Robo_Circuit": 7.5, "Emote_Karate_Burst": 5.0, "Emote_Zombie_Shuffle": 8.0,
    "Emote_Golden_Rain": 6.0, "Emote_DJ_Drop": 9.0, "Emote_Star_Strut": 7.0,
    "Emote_Space_Walk": 8.5, "Emote_Thunder_Clasp": 4.5, "Emote_Bubble_Pop": 4.0,
    "Emote_Rose_Salute": 5.5, "Emote_Dragon_Breath": 5.0, "Emote_Orbit_Head": 7.5,
    "Emote_Pixel_Dance": 8.0, "Emote_Sakura_Drift": 7.0, "Emote_Voltage_Groove": 8.5,
    "Emote_Mystic_Chant": 9.0, "Emote_Bull_Horn": 4.5, "Emote_Firework_Burst": 6.0,
    "Emote_Angel_Ascent": 8.0, "Emote_Demon_Fall": 7.5, "Emote_Kings_Crowning": 6.5,
    "Emote_Holo_Salute": 5.0, "Emote_Typhoon_Spin": 7.0, "Emote_Lava_Step": 8.0,
    "Emote_Aqua_Wave": 6.5, "Emote_Solar_Flare": 5.5, "Emote_Gravity_Flip": 6.0,
    "Emote_Energy_Barrage": 7.0, "Emote_Mecha_Stomp": 5.5, "Emote_Celestial_Zen": 9.5,
    "Emote_Champion_Rise": 8.5, "Emote_Final_Clash": 7.0,
}
# seamless-loop dance emotes (start pose == end pose)
EMOTE_LOOPS = ["Emote_Neon_Sweep", "Emote_Zombie_Shuffle", "Emote_DJ_Drop",
               "Emote_Pixel_Dance", "Emote_Voltage_Groove", "Emote_Typhoon_Spin",
               "Emote_Lava_Step"]

# animation event markers (gameplay sync points, seconds relative or normalized 0..1)
EVENT_TEMPLATES = {
    "equip": [{"t": 0.45, "name": "equip"}],
    "unequip": [{"t": 0.5, "name": "unequip"}],
    "fire": [{"t": 0.12, "name": "fire"}, {"t": 0.55, "name": "shell_eject"}],
    "reload": [{"t": 0.18, "name": "mag_out"}, {"t": 0.62, "name": "mag_in"},
               {"t": 0.85, "name": "reload_complete"}],
    "heal": [{"t": 0.2, "name": "item_out"}, {"t": 0.45, "name": "heal_start"},
             {"t": 0.8, "name": "heal_stop"}, {"t": 0.95, "name": "item_store"}],
    "throw": [{"t": 0.35, "name": "pin_pull"}, {"t": 0.6, "name": "throw_release"}],
    "hit": [{"t": 0.1, "name": "damage_react"}],
    "death": [{"t": 0.5, "name": "ragdoll_handoff"}],
    "emote": [{"t": 0.05, "name": "emote_start"}, {"t": 0.95, "name": "emote_end"}],
    "revive": [{"t": 0.3, "name": "revive_channel"}, {"t": 0.9, "name": "revive_complete"}],
}


def events_for(name, meta, duration):
    ev = []
    if meta.get("fires"):
        ev += EVENT_TEMPLATES["fire"]
    if meta.get("reloads"):
        ev += EVENT_TEMPLATES["reload"]
    if meta.get("healing"):
        ev += EVENT_TEMPLATES["heal"]
    if meta.get("throwable") or meta.get("deployable"):
        ev += EVENT_TEMPLATES["throw"]
    if meta.get("damage"):
        ev += EVENT_TEMPLATES["hit"]
    if name.startswith("Death"):
        ev = EVENT_TEMPLATES["death"]
    if name.startswith("Emote_"):
        ev = EVENT_TEMPLATES["emote"]
    if "Revive" in name or "Being_Revived" in name or "Self_Revive" in name:
        ev = EVENT_TEMPLATES["revive"]
    if "_Equip" in name or name in ("Weapon_Draw",):
        ev = EVENT_TEMPLATES["equip"]
    if "_Unequip" in name or name in ("Weapon_Holster",):
        ev = EVENT_TEMPLATES["unequip"]
    return [{"t": round(min(e["t"], 0.99) * duration, 3), "name": e["name"]} for e in ev]


def vfx_for(name, meta, cat):
    v = []
    if cat == "Premium VFX Emotes":
        kind = name.replace("Emote_", "").lower()
        v.append({"id": f"emote_{kind}", "t": 0.08, "duration": "full"})
        v.append({"id": "emote_ground_ring", "t": 0.05, "duration": "full"})
    if name in ("Emote_Flame_Dancer", "Emote_Dragon_Breath"):
        v.append({"id": "fire_burst", "t": 0.5, "duration": 1.2})
    if meta.get("fires"):
        v.append({"id": "muzzle_flash", "t": 0.1, "duration": 0.06})
        v.append({"id": "shell_eject", "t": 0.3, "duration": 0.4})
    if meta.get("healing"):
        v.append({"id": "heal_sparkle", "t": 0.45, "duration": 1.0})
    if name.startswith("Death") or name.startswith("Knockdown_Death"):
        v.append({"id": "elimination_puff", "t": 0.6, "duration": 0.8})
    if name in ("GlooWall_Place",):
        v.append({"id": "gloo_spawn", "t": 0.55, "duration": 0.6})
    if name in ("Grenade_Throw", "Grenade_Throw_Low", "Smoke_Throw"):
        v.append({"id": "throw_arc", "t": 0.6, "duration": 0.5})
    if name in ("Land_Hard", "Emote_Mecha_Stomp"):
        v.append({"id": "ground_shockwave", "t": 0.35, "duration": 0.7})
    if name in ("Victory_Celebration", "MVP_Showcase", "Match_Introduction"):
        v.append({"id": "confetti", "t": 0.3, "duration": 2.0})
    if name in ("Lobby_Ready",):
        v.append({"id": "ready_check", "t": 0.4, "duration": 0.8})
    return v


# per-clip layer overrides (which runtime layer drives this clip's tracks)
LAYER_OVERRIDE = {
    "Crouch_Aim": "upperbody", "Crouch_Fire": "upperbody",
    "Prone_Aim": "upperbody", "Prone_Fire": "upperbody",
    "Prone_Reload": "upperbody",
    "Aim_Start": "upperbody", "Aim_Idle": "upperbody", "Aim_End": "upperbody",
    "Aim_Up": "upperbody", "Aim_Down": "upperbody", "Aim_Left": "upperbody",
    "Aim_Right": "upperbody", "Recoil_Recovery": "upperbody",
    "Low_HP_Idle": "additive", "Idle_Breathing": "fullbody",
}


def build():
    entries = []
    idx = 0
    for cat, names in CATEGORIES:
        d = defaults(cat)
        for n in names:
            idx += 1
            dur = DURATION_OVERRIDE.get(n, d["duration"])
            if n in EMOTE_DURATIONS:
                dur = EMOTE_DURATIONS[n]
            if n in LOOP_OVERRIDES_FALSE:
                loop = False
            else:
                loop = n in LOOP_OVERRIDES_TRUE or (
                    d["loop"] and n not in DURATION_OVERRIDE)
            if n in EMOTE_LOOPS:
                loop = True
            meta = classify(n, cat)
            e = {
                "id": idx,
                "name": f"{idx:03d}_{n}",
                "animation": n,
                "category": cat,
                "duration": round(dur, 2),
                "loop": bool(loop),
                "layer": LAYER_OVERRIDE.get(n, d["layer"]),
                "crossfade": d["crossfade"],
                "priority": 0,
                "fps_baked": 30,
                "status": "Missing",
                "events": events_for(n, meta, dur),
                "vfx": vfx_for(n, meta, cat),
            }
            e.update(meta)
            # priority: interruptive states first
            if cat in ("Damage & Death",):
                e["priority"] = 90
            elif cat == "Knockdown & Revive":
                e["priority"] = 80
            elif cat == "Premium VFX Emotes" or cat == "Lobby & Victory":
                e["priority"] = 40
            elif cat in ("Medikit & Healing", "Grenade & Gloo Wall"):
                e["priority"] = 60
            elif cat in ("Reloading", "Shooting & Aiming"):
                e["priority"] = 70
            entries.append(e)
    assert len(entries) == 300, len(entries)
    ids = [e["name"] for e in entries]
    assert len(set(ids)) == 300, "duplicate names!"
    manifest = {
        "version": "1.0",
        "character": "mott_var01",
        "source": "army3.fbx",
        "fps": 30,
        "playback_fps": 60,
        "total": len(entries),
        "categories": [{"name": c, "count": len(n)} for c, n in CATEGORIES],
        "animations": entries,
    }
    os.makedirs("animation", exist_ok=True)
    with open("animation/animation_manifest.json", "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"wrote animation/animation_manifest.json with {len(entries)} entries")
    from collections import Counter
    print(Counter(e["category"] for e in entries))


if __name__ == "__main__":
    build()
