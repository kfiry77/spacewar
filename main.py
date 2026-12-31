import turtle
import random
import json
import hashlib
import hmac
import math
import os
import secrets
import shutil
import tempfile
import atexit
import sys
from PIL import Image
from tkinter import simpledialog

# =========================
# הגדרות המשחק
# =========================

screen = turtle.Screen()
screen.title("SPACE WAR! 🚀")
screen.bgcolor("black")
screen.setup(1000, 700)
screen.tracer(0)
screen.mode("world")

window = screen.getcanvas().winfo_toplevel()
window.resizable(True, True)
window.minsize(800, 560)
base_tk_scaling = float(window.tk.call("tk", "scaling"))

resize_job = None
view_bounds = None
view_scale = 1.0
active_background = None
background_variants = {}
sprite_image_paths = []
sprite_variants = {}
sprite_shape_origins = {}


def scaled_sprite_path(sprite_path, scale):
    with Image.open(sprite_path) as sprite:
        size = (
            max(1, round(sprite.width * scale)),
            max(1, round(sprite.height * scale))
        )
        if size == sprite.size:
            return sprite_path

        key = (sprite_path, size)
        if key not in sprite_variants:
            variant_path = os.path.join(
                tinted_background_dir,
                f"sprite_{os.path.basename(sprite_path)}_{size[0]}x{size[1]}.gif"
            )
            sprite.resize(size, Image.NEAREST).save(
                variant_path,
                transparency=sprite.info.get("transparency"),
                optimize=True
            )
            screen.register_shape(variant_path)
            sprite_variants[key] = variant_path
            sprite_shape_origins[variant_path] = sprite_path

    return sprite_variants[key]


def set_sprite(turtle_object, sprite_path):
    turtle_object.shape(scaled_sprite_path(sprite_path, view_scale))


def set_bullet_shape(bullet, shape):
    if shape == "circle":
        bullet.shape(shape)
    else:
        set_sprite(bullet, shape)


def resize_game_view(width, height):
    global view_bounds, view_scale

    scale = min(width / 1000, height / 700)
    if scale <= 0:
        return

    scale_changed = scale != view_scale
    view_scale = scale
    if scale_changed:
        window.tk.call("tk", "scaling", base_tk_scaling * scale)

    half_width = width / (2 * scale)
    half_height = height / (2 * scale)
    bounds = (-half_width, -half_height, half_width, half_height)
    if bounds != view_bounds or scale_changed:
        screen.setworldcoordinates(*bounds)
        view_bounds = bounds
        if scale_changed:
            for game_turtle in screen.turtles():
                sprite_path = sprite_shape_origins.get(
                    game_turtle.shape(),
                    game_turtle.shape()
                )
                if sprite_path in sprite_image_paths:
                    set_sprite(game_turtle, sprite_path)
            if active_background is not None:
                set_background(active_background)


def schedule_game_view_resize(event):
    global resize_job

    if resize_job is not None:
        window.after_cancel(resize_job)
    resize_job = window.after(
        50,
        apply_scheduled_game_view_resize,
        event.width,
        event.height
    )


def apply_scheduled_game_view_resize(width, height):
    global resize_job

    resize_job = None
    resize_game_view(width, height)
    if "draw_coin_badge" in globals():
        draw_coin_badge()
    if globals().get("lobby_shop_visible", False):
        draw_lobby_shop_back_button()
        draw_lobby_shop_carousel()


screen.getcanvas().bind("<Configure>", schedule_game_view_resize, add="+")

project_dir = os.path.dirname(os.path.abspath(__file__))
assets_dir = os.path.join(project_dir, "assets")
lobby_background = os.path.join(assets_dir, "lobby_background.gif")
game_background = os.path.join(assets_dir, "game_background.gif")
ship_sprite = os.path.join(assets_dir, "ship.gif")
player_laser_sprite = os.path.join(assets_dir, "laser-red.gif")
enemy_laser_sprite = os.path.join(assets_dir, "laser-yellow.gif")
tinted_background_dir = tempfile.mkdtemp(prefix="space_war_backgrounds_")
atexit.register(shutil.rmtree, tinted_background_dir)

with Image.open(game_background) as image:
    original_game_background = image.convert("RGB")


def set_background(image_path):
    global active_background

    active_background = image_path
    background_size = (
        max(1, round(600 * view_scale)),
        max(1, round(700 * view_scale))
    )
    if background_size == (600, 700):
        screen.bgpic(image_path)
        return

    key = (image_path, background_size)
    if key not in background_variants:
        variant_path = os.path.join(
            tinted_background_dir,
            f"background_{os.path.basename(image_path)}_"
            f"{background_size[0]}x{background_size[1]}.gif"
        )
        with Image.open(image_path) as image:
            image.resize(background_size, Image.LANCZOS).convert(
                "P",
                palette=Image.ADAPTIVE,
                colors=256
            ).save(variant_path, optimize=True)
        background_variants[key] = variant_path

    screen.bgpic(background_variants[key])


def set_game_background_for_level():
    red_steps = min(level // 9, 10)
    tint_strength = red_steps * 0.075
    tinted_background_path = os.path.join(
        tinted_background_dir,
        f"game_background_red_{red_steps}.gif"
    )

    if not os.path.exists(tinted_background_path):
        red_overlay = Image.new("RGB", original_game_background.size, (255, 0, 0))
        tinted_background = Image.blend(
            original_game_background,
            red_overlay,
            tint_strength
        )
        tinted_background.convert(
            "P",
            palette=Image.ADAPTIVE,
            colors=256
        ).save(tinted_background_path, optimize=True)

    set_background(tinted_background_path)


# נתוני השחקן
hp_meter_max = 3000
max_ammo = 1000
ammo_meter_max = 300
hp = 1000
ammo = 20
power_shots = 0
shield_charges = 0
triple_charges = 0
next_run_power_shots = 0
next_run_shield_charges = 0
next_run_triple_charges = 0
bonus_ammo_upgrade_level = 0
bonus_hp_upgrade_level = 0
bonus_score_upgrade_level = 0
power_shot_upgrade_level = 0
shield_upgrade_level = 0
triple_active = False
shield_active = False
score = 0
level = 1
enemy_kills = 0
total_kills = 0
game_over = False
game_started = False
game_paused = False
revive_offer_active = False
revive_offer_seconds = 0
revive_offer_error = ""
revive_immunity_active = False
revive_immunity_token = 0
resume_countdown_active = False
resume_countdown_seconds = 0
high_score = 0
coins = 0
coin_multiplier_active = False
coin_multiplier_token = 0
last_score = 0
current_player_name = None
player_profiles = {}
leaderboard_visible = False
lobby_shop_page = 0
lobby_shop_visible = False
LOBBY_SHOP_PAGES = (
    "Player Upgrade",
    "Bonus Spaceship Upgrades",
    "Upgrade Gadgets",
    "Buy Gadgets",
    "Buy Skins",
)
GAME_SHOP_ITEMS = (
    ("power_shot", "POWER SHOT", 2999, 100, 60),
    ("shield", "SHIELD", 999, 45, 5),
    ("triple", "TRIPLE SCORE", 999, -10, -50),
)
LOBBY_SHOP_PURCHASE_ITEMS = (
    ("power_shot", "POWER SHOT", 1999),
    ("shield", "SHIELD",499),
    ("triple", "TRIPLE SCORE", 499),
)
BONUS_UPGRADE_COSTS = (4999, 5999, 7999)
POWER_SHOT_UPGRADE_COSTS = (4999, 6499, 7999)
SHIELD_UPGRADE_COSTS = (4999, 6749, 7999)


def kills_required_for_level(level_number):
    return 10 + level_number - 1 + level_number // 10


def leaderboard_entries():
    entries = []
    for profile in player_profiles.values():
        if not isinstance(profile, dict):
            continue
        name = profile.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        try:
            points = max(0, int(profile.get("high_score", 0)))
        except (OverflowError, TypeError, ValueError):
            points = 0
        entries.append((points, name.strip()))

        entries.extend(web_leaderboard_entries)
    entries.sort(key=lambda entry: (-entry[0], entry[1].casefold()))
    return entries[:10]


web_leaderboard_entries = []


def set_web_leaderboard(entries_json):
        global web_leaderboard_entries

        try:
            entries = json.loads(entries_json)
        except (TypeError, ValueError):
            return
        if not isinstance(entries, list):
            return

        parsed_entries = []
        for entry in entries[:10]:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            try:
                points = max(0, int(entry.get("high_score", 0)))
            except (OverflowError, TypeError, ValueError):
                continue
            parsed_entries.append((points, name.strip()[:24]))
        web_leaderboard_entries = parsed_entries


if sys.platform == "emscripten":
        set_web_leaderboard(globals().get("web_leaderboard") or "[]")


password_hash_iterations = 310000


player_profiles_file = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "players.json"
)
last_player_file = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "last_player.txt"
)


if sys.platform == "emscripten":
    player_profiles = {}
else:
    try:
        with open(player_profiles_file, "r", encoding="utf-8") as file:
            player_profiles = json.load(file)
    except FileNotFoundError:
        player_profiles = {}
    except (OSError, ValueError) as error:
        print(f"Could not load player profiles: {error}")
        player_profiles = {}

if not isinstance(player_profiles, dict):
    player_profiles = {}


def save_last_player_name(name):
    if sys.platform == "emscripten":
        return

    try:
        with open(last_player_file, "w", encoding="utf-8") as file:
            file.write(name)
    except OSError as error:
        print(f"Could not save last player: {error}")


def load_last_player_name():
    if sys.platform == "emscripten":
        return None

    try:
        with open(last_player_file, "r", encoding="utf-8") as file:
            name = file.read().strip()
    except FileNotFoundError:
        return None
    except OSError as error:
        print(f"Could not load last player: {error}")
        return None

    if (
        not name or
        len(name) > 24 or
        name.casefold() not in player_profiles
    ):
        return None
    return name


def save_player_profile():
    if current_player_name is None:
        return

    profile_key = current_player_name.casefold()
    existing_profile = player_profiles.get(profile_key, {})
    credentials = {}
    if isinstance(existing_profile, dict):
        credentials = {
            key: existing_profile[key]
            for key in ("password_salt", "password_hash")
            if key in existing_profile
        }

    player_profiles[profile_key] = {
        "name": current_player_name,
        "high_score": high_score,
        "coins": coins,
        "last_score": last_score,
        "next_run_power_shots": next_run_power_shots,
        "next_run_shield_charges": next_run_shield_charges,
        "next_run_triple_charges": next_run_triple_charges,
        "bonus_ammo_upgrade_level": bonus_ammo_upgrade_level,
        "bonus_hp_upgrade_level": bonus_hp_upgrade_level,
        "bonus_score_upgrade_level": bonus_score_upgrade_level,
        "power_shot_upgrade_level": power_shot_upgrade_level,
        "shield_upgrade_level": shield_upgrade_level,
        **credentials,
    }
    if sys.platform == "emscripten":
        web_save_profile = globals().get("web_save_profile")
        if web_save_profile is not None:
            try:
                web_save_profile(json.dumps(player_profiles[profile_key]))
            except Exception as error:
                print(f"Could not save web profile: {error}")
        return

    profiles_json = json.dumps(player_profiles, ensure_ascii=False)
    try:
        with open(player_profiles_file, "w", encoding="utf-8") as file:
            file.write(profiles_json)
    except OSError as error:
        print(f"Could not save player profile: {error}")


def load_player_profile(name):
    global current_player_name, high_score, coins, last_score
    global next_run_power_shots, next_run_shield_charges, next_run_triple_charges
    global bonus_ammo_upgrade_level, bonus_hp_upgrade_level
    global bonus_score_upgrade_level, power_shot_upgrade_level
    global shield_upgrade_level

    current_player_name = name
    profile = player_profiles.get(name.casefold(), {})
    if not isinstance(profile, dict):
        profile = {}

    def stored_value(key):
        try:
            return max(0, int(profile.get(key, 0)))
        except (OverflowError, TypeError, ValueError):
            return 0

    high_score = stored_value("high_score")
    coins = stored_value("coins")
    last_score = stored_value("last_score")
    next_run_power_shots = stored_value("next_run_power_shots")
    next_run_shield_charges = stored_value("next_run_shield_charges")
    next_run_triple_charges = stored_value("next_run_triple_charges")
    bonus_ammo_upgrade_level = min(
        3,
        stored_value("bonus_ammo_upgrade_level")
    )
    bonus_hp_upgrade_level = min(
        3,
        stored_value("bonus_hp_upgrade_level")
    )
    bonus_score_upgrade_level = min(
        3,
        stored_value("bonus_score_upgrade_level")
    )
    power_shot_upgrade_level = min(
        3,
        stored_value("power_shot_upgrade_level")
    )
    shield_upgrade_level = min(
        3,
        stored_value("shield_upgrade_level")
    )
    save_player_profile()
    save_last_player_name(name)


def is_valid_password(password):
    return (
        isinstance(password, str) and
        1 <= len(password) <= 6 and
        all("0" <= digit <= "9" for digit in password)
    )


def hash_player_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        password_hash_iterations
    )


def password_matches(password, profile):
    try:
        salt = bytes.fromhex(profile["password_salt"])
        expected_hash = bytes.fromhex(profile["password_hash"])
    except (KeyError, TypeError, ValueError):
        return False

    if len(salt) != 16 or len(expected_hash) != 32:
        return False

    actual_hash = hash_player_password(password, salt)
    return hmac.compare_digest(actual_hash, expected_hash)


def ask_for_password(prompt):
    return simpledialog.askstring(
        "SPACE WAR",
        prompt,
        parent=screen.getcanvas(),
        show="*"
    )


def set_player_password(name, password):
    profile_key = name.casefold()
    profile = player_profiles.get(profile_key, {})
    if not isinstance(profile, dict):
        profile = {}

    salt = secrets.token_bytes(16)
    profile["name"] = name
    profile["password_salt"] = salt.hex()
    profile["password_hash"] = hash_player_password(password, salt).hex()
    player_profiles[profile_key] = profile


def create_player_password(name):
    while True:
        password = ask_for_password(
            "Create a password using 1 to 6 digits:"
        )
        if password is None:
            return False
        if not is_valid_password(password):
            show_notification("Password must contain 1 to 6 digits.", "orange")
            continue

        confirmation = ask_for_password("Enter the password again:")
        if confirmation is None:
            return False
        if confirmation != password:
            show_notification("Passwords do not match.", "orange")
            continue

        set_player_password(name, password)
        return True


def authenticate_player(name, profile):
    for _ in range(5):
        password = ask_for_password("Enter your password:")
        if password is None:
            return False
        if not is_valid_password(password):
            show_notification("Password must contain 1 to 6 digits.", "orange")
            continue
        if password_matches(password, profile):
            return True
        show_notification("Incorrect password.", "orange")
    return False


def award_coins(amount):
    global coins

    if amount <= 0:
        return

    if coin_multiplier_active:
        amount *= 2

    coins += amount
    save_player_profile()


ship_speed = 8
moving_left = False
moving_right = False
moving_up = False
moving_down = False

# רשימות
enemies = []
enemy_pool = []
boss = None
boss_hits_remaining = 0
boss_hits_total = 20
boss_special_damage = 50
boss_movement_speed = 3.0
boss_phase_three_minions = 20
bullets = []
enemy_bullets = []
boss_bullets = []
bullet_pool = []
bonus_ships = []
bonus_pool = []
transient_text = []
transient_text_pool = []
visual_particles = []
visual_particle_pool = []
max_visual_particles = 48
game_frame_count = 0

# =========================
# החללית של השחקן
# =========================

screen.register_shape(ship_sprite)
screen.register_shape(player_laser_sprite)
screen.register_shape(enemy_laser_sprite)
sprite_image_paths.extend((ship_sprite, player_laser_sprite, enemy_laser_sprite))

boss_sprite_paths = {}
enemy_sprite_paths = {}
for enemy_color in ("red", "orange", "magenta", "cyan", "lime", "yellow"):
    enemy_sprite_path = os.path.join(assets_dir, f"enemy-{enemy_color}.gif")
    enemy_sprite_paths[enemy_color] = enemy_sprite_path
    screen.register_shape(enemy_sprite_path)
    sprite_image_paths.append(enemy_sprite_path)

    with Image.open(enemy_sprite_path) as sprite:
        scaled_sprite = sprite.resize(
            (sprite.width * 5, sprite.height * 5),
            Image.NEAREST
        )
        boss_sprite_path = os.path.join(
            tinted_background_dir,
            f"boss-{enemy_color}.gif"
        )
        scaled_sprite.save(
            boss_sprite_path,
            transparency=sprite.info.get("transparency"),
            optimize=True
        )

    screen.register_shape(boss_sprite_path)
    boss_sprite_paths[enemy_color] = boss_sprite_path
    sprite_image_paths.append(boss_sprite_path)

star_shape = (
    (0, 12),
    (3.5, 4),
    (11.5, 4),
    (5.5, -2),
    (7.5, -10),
    (0, -6),
    (-7.5, -10),
    (-5.5, -2),
    (-11.5, 4),
    (-3.5, 4),
)
screen.register_shape("bonus-star", star_shape)

ship = turtle.Turtle()
set_sprite(ship, ship_sprite)
ship.penup()
ship.setheading(90)
ship.goto(0, -290)
ship.hideturtle()

shield_effect = turtle.Turtle()
shield_effect.hideturtle()
shield_effect.shape("circle")
shield_effect.shapesize(2.4, 2.4)
shield_effect.color("cyan", "lightcyan")
shield_effect.penup()

# =========================
# תצוגת מידע
# =========================

info = turtle.Turtle()
info.hideturtle()
info.color("white")
info.penup()

controls_ui = turtle.Turtle()
controls_ui.hideturtle()
controls_ui.color("lightblue")
controls_ui.penup()


meters_ui = turtle.Turtle()
meters_ui.hideturtle()
meters_ui.speed(0)
meters_ui.penup()

coins_ui = turtle.Turtle()
coins_ui.hideturtle()
coins_ui.speed(0)
coins_ui.penup()

game_shop_ui = turtle.Turtle()
game_shop_ui.hideturtle()
game_shop_ui.speed(0)
game_shop_ui.penup()

lobby_shop_ui = turtle.Turtle()
lobby_shop_ui.hideturtle()
lobby_shop_ui.speed(0)
lobby_shop_ui.penup()


def coin_badge_bounds():
    right_edge = view_bounds[2] if view_bounds else 500
    top_edge = view_bounds[3] if view_bounds else 350
    text = f"COINS x2: {coins}" if coin_multiplier_active else f"COINS: {coins}"
    width = max(174, 106 + len(text) * 10)
    height = 42
    right = right_edge - 12
    if globals().get("lobby_shop_visible", False):
        right -= 140
    top = top_edge - 12
    left = right - width
    bottom = top - height
    return left, bottom, right, top


def draw_coin_badge():
    coins_ui.clear()
    left, bottom, right, top = coin_badge_bounds()
    width = right - left
    height = top - bottom
    text = f"COINS x2: {coins}" if coin_multiplier_active else f"COINS: {coins}"

    coins_ui.pensize(2)
    coins_ui.color("#914500", "#f28c28")
    coins_ui.goto(left, bottom)
    coins_ui.pendown()
    coins_ui.begin_fill()
    for _ in range(2):
        coins_ui.forward(width)
        coins_ui.left(90)
        coins_ui.forward(height)
        coins_ui.left(90)
    coins_ui.end_fill()
    coins_ui.penup()

    coins_ui.color("#FDFCFB")
    coins_ui.goto(left + width / 2, bottom + 12)
    coins_ui.write(text, align="center", font=("Arial", 14, "bold"))


def draw_horizontal_meter(label, value, maximum, fill_color, row_y, value_text=None):
    left = -498
    width = 188
    scale = width / 170
    bottom = row_y - 20 * scale
    height = 12 * scale
    border = 3 * scale
    ratio = max(0, min(1, value / maximum)) if maximum else 0

    meters_ui.color("white")
    meters_ui.goto(left + 5, row_y)
    meters_ui.write(label, align="left", font=("Arial", 10, "bold"))
    if value_text:
        meters_ui.goto(left + width, row_y)
        meters_ui.write(value_text, align="right", font=("Arial", 10, "bold"))

    meters_ui.color("#9ab8ed", "#101b2c")
    meters_ui.goto(left, bottom)
    meters_ui.pendown()
    meters_ui.begin_fill()
    for _ in range(2):
        meters_ui.forward(width)
        meters_ui.left(90)
        meters_ui.forward(height)
        meters_ui.left(90)
    meters_ui.end_fill()
    meters_ui.penup()

    fill_width = (width - border * 2) * ratio
    if fill_width:
        meters_ui.color(fill_color)
        meters_ui.goto(left + border, bottom + border)
        meters_ui.pendown()
        meters_ui.begin_fill()
        for _ in range(2):
            meters_ui.forward(fill_width)
            meters_ui.left(90)
            meters_ui.forward(height - border * 2)
            meters_ui.left(90)
        meters_ui.end_fill()
        meters_ui.penup()


def update_meters():
    meters_ui.clear()
    draw_horizontal_meter("AMMO", ammo, ammo_meter_max, "yellow", 230, str(ammo))
    health_color = "lime" if hp > hp_meter_max / 2 else "orange" if hp > hp_meter_max / 4 else "red"
    draw_horizontal_meter("HP", hp, hp_meter_max, health_color, 184, str(hp))
    if boss is None:
        draw_horizontal_meter(
            "KILLS",
            enemy_kills,
            kills_required_for_level(level),
            "cyan",
            138,
            f"{enemy_kills}/{kills_required_for_level(level)}",
        )
    else:
        draw_horizontal_meter(
            "BOSS",
            boss_hits_remaining,
            boss_hits_total,
            "orangered",
            138,
            f"{boss_hits_remaining}/{boss_hits_total}",
        )
    draw_horizontal_meter(
        "POWER (K)",
        int(power_shots > 0),
        1,
        "#258bff",
        92,
        str(power_shots) if power_shots > 0 else "",
    )
    draw_horizontal_meter(
        "SHIELD (J)",
        int(shield_charges > 0),
        1,
        "#258bff",
        46,
        str(shield_charges) if shield_charges > 0 else "",
    )
    draw_horizontal_meter(
        "TRIPLE (H)",
        int(triple_charges > 0),
        1,
        "#258bff",
        0,
        str(triple_charges) if triple_charges > 0 else "",
    )


def update_info():
    info.clear()
    info.hideturtle()
    info.color("white")
    info.goto(330, -300)
    info.write(
        f"PLAYER: {current_player_name or 'PLAYER'}",
        align="left",
        font=("Arial", 12, "bold"),
    )
    info.goto(330, 250)
    info.write("SHIP STATUS", align="left", font=("Arial", 14, "bold"))

    stats = (
        ("SCORE", score),
        ("LEVEL", level),
        ("TOTAL KILLS", total_kills),
    )
    for index, (label, value) in enumerate(stats):
        info.goto(330, 220 - index * 20)
        info.write(f"{label}: {value}", align="left", font=("Arial", 11, "bold"))
    draw_coin_badge()
    update_meters()
    draw_game_shop()


def draw_game_shop():
    game_shop_ui.clear()
    if not game_started:
        return

    left = 325
    right = 495
    game_shop_ui.color("#86c5ff", "#14253c")
    game_shop_ui.goto(left, 165)
    game_shop_ui.pendown()
    game_shop_ui.begin_fill()
    for _ in range(2):
        game_shop_ui.forward(right - left)
        game_shop_ui.right(90)
        game_shop_ui.forward(230)
        game_shop_ui.right(90)
    game_shop_ui.end_fill()
    game_shop_ui.penup()

    game_shop_ui.color("white")
    game_shop_ui.goto((left + right) / 2, 145)
    game_shop_ui.write(
        "IN-GAME SHOP",
        align="center",
        font=("Arial", 12, "bold")
    )

    if level < 5:
        game_shop_ui.goto((left + right) / 2, 130)
        game_shop_ui.write(
            f"UNLOCKS AT LEVEL 5",
            align="center",
            font=("Arial", 11, "bold")
        )
        return

    for _, label, cost, top, item_bottom in GAME_SHOP_ITEMS:
        game_shop_ui.color("#9ac8ff", "#203e60")
        game_shop_ui.goto(left + 8, top)
        game_shop_ui.pendown()
        game_shop_ui.begin_fill()
        game_shop_ui.goto(right - 8, top)
        game_shop_ui.goto(right - 8, item_bottom)
        game_shop_ui.goto(left + 8, item_bottom)
        game_shop_ui.goto(left + 8, top)
        game_shop_ui.end_fill()
        game_shop_ui.penup()
        game_shop_ui.color("white")
        game_shop_ui.goto((left + right) / 2, top - 15)
        game_shop_ui.write(
            label,
            align="center",
            font=("Arial", 14, "bold")
        )
        game_shop_ui.goto((left + right) / 2, item_bottom + 7)
        game_shop_ui.write(
            f"{cost} COINS",
            align="center",
            font=("Arial", 14, "normal")
        )


def purchase_game_shop_item(item):
    global coins, power_shots, shield_charges, triple_charges

    if not game_started or game_over or revive_offer_active:
        return
    if level < 20:
        show_notification("SHOP UNLOCKS AT LEVEL 20!", "orange")
        return

    selected_item = next(
        (shop_item for shop_item in GAME_SHOP_ITEMS if shop_item[0] == item),
        None
    )
    if selected_item is None:
        return

    _, label, cost, _, _ = selected_item
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    if item == "power_shot":
        power_shots += 1
    elif item == "shield":
        shield_charges += 1
    else:
        triple_charges += 1

    save_player_profile()
    update_info()
    show_notification(f"{label} PURCHASED!", "cyan")


def handle_game_shop_click(x, y):
    if not (325 <= x <= 495 and -65 <= y <= 165):
        return False

    if level >= 20:
        for item, _, _, top, bottom in GAME_SHOP_ITEMS:
            if bottom <= y <= top:
                purchase_game_shop_item(item)
                return True

    if level < 20:
        show_notification("SHOP UNLOCKS AT LEVEL 20!", "orange")
    return True


def lobby_shop_content_bounds():
    screen_left, screen_right, screen_bottom = lobby_shop_navigation_bounds()
    _, coin_bottom, _, _ = coin_badge_bounds()
    return (
        screen_left + 12,
        screen_right - 12,
        coin_bottom - 12,
        screen_bottom + 54
    )


def lobby_shop_purchase_regions(
    content_left, content_right, content_top, content_bottom
):
    row_margin = 24
    row_gap = 18
    row_count = len(LOBBY_SHOP_PURCHASE_ITEMS)
    rows_top = content_top - row_margin
    rows_bottom = content_bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * (row_count - 1)
    ) / row_count
    row_left = content_left + row_margin
    row_right = content_right - row_margin
    button_width = min(180, (row_right - row_left) * 0.36)
    button_height = min(52, row_height - 20)
    if row_height <= 0 or button_height <= 0:
        return ()

    button_right = row_right - 14
    button_left = button_right - button_width
    regions = []
    for row_index in range(row_count):
        row_top = rows_top - row_index * (row_height + row_gap)
        row_bottom = row_top - row_height
        row_center = (row_top + row_bottom) / 2
        regions.append((
            row_left,
            row_bottom,
            row_right,
            row_top,
            button_left,
            row_center - button_height / 2,
            button_right,
            row_center + button_height / 2
        ))
    return tuple(regions)


def draw_lobby_shop_purchase_items(
    content_left, content_right, content_top, content_bottom
):
    regions = lobby_shop_purchase_regions(
        content_left,
        content_right,
        content_top,
        content_bottom
    )
    for (item, label, cost), region in zip(LOBBY_SHOP_PURCHASE_ITEMS, regions):
        row_left, row_bottom, row_right, row_top = region[:4]
        button_left, button_bottom, button_right, button_top = region[4:]
        row_center = (row_top + row_bottom) / 2
        quantity = {
            "power_shot": next_run_power_shots,
            "shield": next_run_shield_charges,
            "triple": next_run_triple_charges
        }[item]

        lobby_shop_ui.pensize(2)
        lobby_shop_ui.color("#914500", "#f28c28")
        lobby_shop_ui.goto(row_left, row_bottom)
        lobby_shop_ui.pendown()
        lobby_shop_ui.begin_fill()
        lobby_shop_ui.goto(row_right, row_bottom)
        lobby_shop_ui.goto(row_right, row_top)
        lobby_shop_ui.goto(row_left, row_top)
        lobby_shop_ui.goto(row_left, row_bottom)
        lobby_shop_ui.end_fill()
        lobby_shop_ui.penup()

        lobby_shop_ui.color("white")
        lobby_shop_ui.goto(row_left + 18, row_center - 10)
        lobby_shop_ui.write(label, align="left", font=("Arial", 24, "bold"))

        lobby_shop_ui.goto(
            (row_left + button_left) / 2,
            row_center - 8
        )
        lobby_shop_ui.write(
            f"NEXT GAME: {quantity}",
            align="center",
            font=("Arial", 14, "bold")
        )

        lobby_shop_ui.color("#9b7700", "#ffdf3a")
        lobby_shop_ui.goto(button_left, button_bottom)
        lobby_shop_ui.pendown()
        lobby_shop_ui.begin_fill()
        lobby_shop_ui.goto(button_right, button_bottom)
        lobby_shop_ui.goto(button_right, button_top)
        lobby_shop_ui.goto(button_left, button_top)
        lobby_shop_ui.goto(button_left, button_bottom)
        lobby_shop_ui.end_fill()
        lobby_shop_ui.penup()

        lobby_shop_ui.color("#302600")
        lobby_shop_ui.goto(
            (button_left + button_right) / 2,
            row_center - 7
        )
        lobby_shop_ui.write(
            f"{cost:,} COINS",
            align="center",
            font=("Arial", 14, "bold")
        )


def purchase_lobby_shop_item(item):
    global coins, next_run_power_shots
    global next_run_shield_charges, next_run_triple_charges

    if current_player_name is None:
        show_notification("Choose a player before buying.", "orange")
        return

    selected_item = next(
        (
            shop_item for shop_item in LOBBY_SHOP_PURCHASE_ITEMS
            if shop_item[0] == item
        ),
        None
    )
    if selected_item is None:
        return

    _, label, cost = selected_item
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    if item == "power_shot":
        next_run_power_shots += 1
    elif item == "shield":
        next_run_shield_charges += 1
    else:
        next_run_triple_charges += 1

    save_player_profile()
    draw_coin_badge()
    draw_lobby_shop_carousel()
    show_notification(f"{label} PURCHASED FOR NEXT GAME!", "cyan")


def activate_next_run_shop_items():
    global power_shots, shield_charges, triple_charges
    global next_run_power_shots, next_run_shield_charges, next_run_triple_charges

    power_shots = next_run_power_shots
    shield_charges = next_run_shield_charges
    triple_charges = next_run_triple_charges
    has_next_run_items = any((
        next_run_power_shots,
        next_run_shield_charges,
        next_run_triple_charges
    ))
    next_run_power_shots = 0
    next_run_shield_charges = 0
    next_run_triple_charges = 0
    if has_next_run_items:
        save_player_profile()


def draw_lobby_shop_placeholders(
    left_edge, right_edge, top, bottom, parts_per_row, rows=3, column_gap=0,
    row_labels=None, cell_labels=None
):
    if rows <= 0 or parts_per_row <= 0 or column_gap < 0:
        return

    row_gap = 18
    header_height = 22 if row_labels else 0
    row_margin = 24
    rows_top = top - row_margin
    rows_bottom = bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * (rows - 1) - header_height * rows
    ) / rows
    cells_left = left_edge + row_margin
    cells_right = right_edge - row_margin
    cell_width = (
        cells_right - cells_left - column_gap * (parts_per_row - 1)
    ) / parts_per_row

    if row_height <= 0 or cell_width <= 0:
        return

    lobby_shop_ui.pensize(2)
    for row_index in range(rows):
        group_top = rows_top - row_index * (
            row_height + row_gap + header_height
        )
        row_top = group_top - header_height
        row_bottom = row_top - row_height
        if column_gap:
            cell_edges = [
                (
                    cells_left + segment * (cell_width + column_gap),
                    cells_left + segment * (cell_width + column_gap) + cell_width
                )
                for segment in range(parts_per_row)
            ]
        else:
            cell_edges = [(cells_left, cells_right)]

        for cell_left, cell_right in cell_edges:
            lobby_shop_ui.color("#7E3D00", "#f28c28")
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.pendown()
            lobby_shop_ui.begin_fill()
            lobby_shop_ui.goto(cell_right, row_bottom)
            lobby_shop_ui.goto(cell_right, row_top)
            lobby_shop_ui.goto(cell_left, row_top)
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.end_fill()
            lobby_shop_ui.penup()

        if cell_labels:
            lobby_shop_ui.color("white")
            for segment, (cell_left, cell_right) in enumerate(cell_edges):
                label_index = row_index * parts_per_row + segment
                lobby_shop_ui.goto(
                    (cell_left + cell_right) / 2,
                    row_top - 18
                )
                lobby_shop_ui.write(
                    cell_labels[label_index],
                    align="center",
                    font=("Arial", 12, "bold")
                )

        if not column_gap:
            lobby_shop_ui.color("#914500")
            for segment in range(1, parts_per_row):
                divider_x = cells_left + cell_width * segment
                lobby_shop_ui.goto(divider_x, row_bottom)
                lobby_shop_ui.pendown()
                lobby_shop_ui.goto(divider_x, row_top)
                lobby_shop_ui.penup()

            if parts_per_row > 1:
                lobby_shop_ui.color("white")
                for segment in range(parts_per_row):
                    upgrade_number = segment + 1
                    label_x = cells_left + cell_width * (segment + 0.5)
                    lobby_shop_ui.goto(label_x, row_top - 18)
                    lobby_shop_ui.write(
                        f"Upgrade {upgrade_number}",
                        align="right",
                        font=("Arial", 12, "bold")
                    )

        if row_labels:
            lobby_shop_ui.color("white")
            lobby_shop_ui.goto(
                (cells_left + cells_right) / 2,
                group_top - header_height / 2
            )
            lobby_shop_ui.write(
                row_labels[row_index],
                align="center",
                font=("Arial", 12, "bold")
            )


def bonus_ammo_upgrade_regions(
    content_left, content_right, content_top, content_bottom
):
    row_gap = 18
    header_height = 22
    row_margin = 24
    rows_top = content_top - row_margin
    rows_bottom = content_bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * 2 - header_height * 3
    ) / 3
    if row_height <= 0:
        return ()

    cells_left = content_left + row_margin
    cells_right = content_right - row_margin
    cell_width = (cells_right - cells_left) / 3
    regions = []
    for row_index in range(3):
        group_top = rows_top - row_index * (row_height + row_gap + header_height)
        row_top = group_top - header_height
        row_bottom = row_top - row_height
        for tier in range(3):
            cell_left = cells_left + tier * cell_width
            cell_right = cell_left + cell_width
            button_width = min(150, (cell_right - cell_left) - 28)
            button_height = min(44, (row_top - row_bottom) * 0.28)
            button_left = (cell_left + cell_right - button_width) / 2
            button_right = button_left + button_width
            button_bottom = row_bottom + 16
            button_top = button_bottom + button_height
            regions.append((
                row_index,
                tier,
                cell_left,
                row_bottom,
                cell_right,
                row_top,
                button_left,
                button_bottom,
                button_right,
                button_top
            ))
    return tuple(regions)


def draw_bonus_ammo_upgrades(
    content_left, content_right, content_top, content_bottom
):
    row_gap = 18
    header_height = 22
    row_margin = 24
    rows_top = content_top - row_margin
    rows_bottom = content_bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * 2 - header_height * 3
    ) / 3
    if row_height <= 0:
        return

    cells_left = content_left + row_margin
    cells_right = content_right - row_margin
    cell_width = (cells_right - cells_left) / 3
    row_labels = (
        "Ammo Spaceship Upgrade",
        "HP Spaceship Upgrade",
        "Score Spaceship Upgrade"
    )
    tier_labels = (
        (
            "+40 AMMO",
            "+50 AMMO",
            "+60 AMMO  +100 HP"
        ),
        (
            "+230 HP",
            "+260 HP",
            "+280 HP  +200 SCORE"
        ),
        (
            "+400 SCORE",
            "+525 SCORE",
            "+650 SCORE  +40 AMMO"
        )
    )

    for row_index, row_label in enumerate(row_labels):
        group_top = rows_top - row_index * (row_height + row_gap + header_height)
        row_top = group_top - header_height
        row_bottom = row_top - row_height

        lobby_shop_ui.color("white")
        lobby_shop_ui.goto((cells_left + cells_right) / 2, group_top - 9)
        lobby_shop_ui.write(row_label, align="center", font=("Arial", 12, "bold"))

        for tier in range(3):
            cell_left = cells_left + tier * cell_width
            cell_right = cell_left + cell_width
            upgrade_levels = (
                bonus_ammo_upgrade_level,
                bonus_hp_upgrade_level,
                bonus_score_upgrade_level
            )
            upgrade_level = upgrade_levels[row_index]
            if tier < upgrade_level:
                fill_color = "#128a3a"
                state_text = "OWNED"
            elif tier == upgrade_level:
                fill_color = "orange"
                state_text = "AVAILABLE"
            else:
                fill_color = "#777773"
                state_text = "LOCKED"

            lobby_shop_ui.pensize(2)
            lobby_shop_ui.color("#914500", fill_color)
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.pendown()
            lobby_shop_ui.begin_fill()
            lobby_shop_ui.goto(cell_right, row_bottom)
            lobby_shop_ui.goto(cell_right, row_top)
            lobby_shop_ui.goto(cell_left, row_top)
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.end_fill()
            lobby_shop_ui.penup()

            lobby_shop_ui.color("white")
            lobby_shop_ui.goto((cell_left + cell_right) / 2, row_top - 18)
            lobby_shop_ui.write(
                f"Upgrade {tier + 1}",
                align="center",
                font=("Arial", 11, "bold")
            )

            lobby_shop_ui.color("white")
            lobby_shop_ui.goto(
                (cell_left + cell_right) / 2,
                (row_top + row_bottom) / 2 + 14
            )
            lobby_shop_ui.write(
                tier_labels[row_index][tier],
                align="center",
                font=("Arial", 11, "bold")
            )

            button_width = min(150, (cell_right - cell_left) - 28)
            button_height = min(44, (row_top - row_bottom) * 0.28)
            button_left = (cell_left + cell_right - button_width) / 2
            button_right = button_left + button_width
            button_bottom = row_bottom + 16
            button_top = button_bottom + button_height

            lobby_shop_ui.pensize(1)
            if tier == upgrade_level:
                lobby_shop_ui.color("#9b7700", "#ffdf3a")
            elif tier < upgrade_level:
                lobby_shop_ui.color("#128a3a", "#128a3a")
            else:
                lobby_shop_ui.color("#777773", "#777773")
            lobby_shop_ui.goto(button_left, button_bottom)
            lobby_shop_ui.pendown()
            lobby_shop_ui.begin_fill()
            lobby_shop_ui.goto(button_right, button_bottom)
            lobby_shop_ui.goto(button_right, button_top)
            lobby_shop_ui.goto(button_left, button_top)
            lobby_shop_ui.goto(button_left, button_bottom)
            lobby_shop_ui.end_fill()
            lobby_shop_ui.penup()

            lobby_shop_ui.color("white" if tier == upgrade_level else ("white"))
            lobby_shop_ui.goto(
                (button_left + button_right) / 2,
                (button_bottom + button_top) / 2 - 7
            )
            button_text = (
                f"{BONUS_UPGRADE_COSTS[tier]:,} COINS"
                if tier == upgrade_level
                else "OWNED" if tier < upgrade_level
                else "LOCKED"
            )
            lobby_shop_ui.write(
                button_text,
                align="center",
                font=("Arial", 10, "bold")
            )


def purchase_bonus_ammo_upgrade(tier):
    global coins, bonus_ammo_upgrade_level

    if current_player_name is None:
        show_notification("Choose a player before buying.", "orange")
        return
    if bonus_ammo_upgrade_level >= 3:
        show_notification("UPGRADE ALREADY OWNED!", "cyan")
        return
    if tier != bonus_ammo_upgrade_level:
        if tier < bonus_ammo_upgrade_level:
            show_notification("UPGRADE ALREADY OWNED!", "cyan")
        else:
            show_notification("BUY PREVIOUS UPGRADES FIRST!", "orange")
        return

    cost = BONUS_UPGRADE_COSTS[tier]
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    bonus_ammo_upgrade_level += 1
    save_player_profile()
    draw_coin_badge()
    draw_lobby_shop_carousel()
    show_notification("AMMO SPACESHIP UPGRADE PURCHASED!", "cyan")


def purchase_bonus_upgrade(row_index, tier):
    global coins, bonus_ammo_upgrade_level
    global bonus_hp_upgrade_level, bonus_score_upgrade_level

    if current_player_name is None:
        show_notification("Choose a player before buying.", "orange")
        return

    upgrade_levels = (
        bonus_ammo_upgrade_level,
        bonus_hp_upgrade_level,
        bonus_score_upgrade_level
    )
    upgrade_level = upgrade_levels[row_index]
    if upgrade_level >= 3:
        show_notification("UPGRADE ALREADY OWNED!", "cyan")
        return
    if tier != upgrade_level:
        if tier < upgrade_level:
            show_notification("UPGRADE ALREADY OWNED!", "cyan")
        else:
            show_notification("BUY PREVIOUS UPGRADES FIRST!", "orange")
        return

    cost = BONUS_UPGRADE_COSTS[tier]
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    if row_index == 0:
        bonus_ammo_upgrade_level += 1
        name = "AMMO"
    elif row_index == 1:
        bonus_hp_upgrade_level += 1
        name = "HP"
    else:
        bonus_score_upgrade_level += 1
        name = "SCORE"

    save_player_profile()
    draw_coin_badge()
    draw_lobby_shop_carousel()
    show_notification(f"{name} SPACESHIP UPGRADE PURCHASED!", "cyan")


def power_shot_upgrade_regions(
    content_left, content_right, content_top, content_bottom
):
    row_gap = 18
    header_height = 22
    row_margin = 24
    rows_top = content_top - row_margin
    rows_bottom = content_bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * 2 - header_height * 3
    ) / 3
    if row_height <= 0:
        return ()

    cells_left = content_left + row_margin
    cells_right = content_right - row_margin
    cell_width = (cells_right - cells_left) / 3
    regions = []
    for row_index in (0, 1):
        group_top = rows_top - row_index * (row_height + row_gap + header_height)
        row_top = group_top - header_height
        row_bottom = row_top - row_height
        for tier in range(3):
            cell_left = cells_left + tier * cell_width
            cell_right = cell_left + cell_width
            button_width = min(150, cell_width - 28)
            button_height = min(44, row_height * 0.28)
            button_left = (cell_left + cell_right - button_width) / 2
            button_right = button_left + button_width
            button_bottom = row_bottom + 16
            button_top = button_bottom + button_height
            regions.append((
                row_index,
                tier,
                button_left,
                button_bottom,
                button_right,
                button_top
            ))
    return tuple(regions)


def draw_power_shot_upgrades(
    content_left, content_right, content_top, content_bottom
):
    row_gap = 18
    header_height = 22
    row_margin = 24
    rows_top = content_top - row_margin
    rows_bottom = content_bottom + row_margin
    row_height = (
        rows_top - rows_bottom - row_gap * 2 - header_height * 3
    ) / 3
    if row_height <= 0:
        return

    cells_left = content_left + row_margin
    cells_right = content_right - row_margin
    cell_width = (cells_right - cells_left) / 3
    row_labels = (
        "Power Shot Upgrade",
        "Shield Upgrade",
        "Triangle Score Upgrade"
    )
    power_labels = (
        "EXTRA SHOT AFTER 2 SEC",
        "EXTRA SHOT AFTER 3 SEC",
        "SHIELD +5 SEC AFTER SHOTS"
    )
    shield_labels = (
        "+5 SEC SHIELD",
        "ENEMIES CROSSING = NO DAMAGE",
        "+7 SEC SHIELD  +300 SCORE"
    )

    for row_index, row_label in enumerate(row_labels):
        group_top = rows_top - row_index * (row_height + row_gap + header_height)
        row_top = group_top - header_height
        row_bottom = row_top - row_height

        lobby_shop_ui.color("white")
        lobby_shop_ui.goto((cells_left + cells_right) / 2, group_top - 9)
        lobby_shop_ui.write(row_label, align="center", font=("Arial", 12, "bold"))

        for tier in range(3):
            cell_left = cells_left + tier * cell_width
            cell_right = cell_left + cell_width

            if row_index == 0:
                if tier < power_shot_upgrade_level:
                    fill_color = "#128a3a"
                    button_text = "OWNED"
                elif tier == power_shot_upgrade_level:
                    fill_color = "orange"
                    button_text = f"{POWER_SHOT_UPGRADE_COSTS[tier]:,} COINS"
                else:
                    fill_color = "#777773"
                    button_text = "LOCKED"
            elif row_index == 1:
                if tier < shield_upgrade_level:
                    fill_color = "#128a3a"
                    button_text = "OWNED"
                elif tier == shield_upgrade_level:
                    fill_color = "orange"
                    button_text = f"{SHIELD_UPGRADE_COSTS[tier]:,} COINS"
                else:
                    fill_color = "#777773"
                    button_text = "LOCKED"
            else:
                fill_color = "#7E3D00"
                button_text = ""

            lobby_shop_ui.pensize(2)
            lobby_shop_ui.color("#914500", fill_color)
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.pendown()
            lobby_shop_ui.begin_fill()
            lobby_shop_ui.goto(cell_right, row_bottom)
            lobby_shop_ui.goto(cell_right, row_top)
            lobby_shop_ui.goto(cell_left, row_top)
            lobby_shop_ui.goto(cell_left, row_bottom)
            lobby_shop_ui.end_fill()
            lobby_shop_ui.penup()

            lobby_shop_ui.color("white")
            lobby_shop_ui.goto((cell_left + cell_right) / 2, row_top - 18)
            lobby_shop_ui.write(
                f"Upgrade {tier + 1}",
                align="center",
                font=("Arial", 11, "bold")
            )

            if row_index == 0:
                lobby_shop_ui.goto(
                    (cell_left + cell_right) / 2,
                    (row_top + row_bottom) / 2 + 14
                )
                lobby_shop_ui.write(
                    power_labels[tier],
                    align="center",
                    font=("Arial", 10, "bold")
                )
            elif row_index == 1:
                lobby_shop_ui.goto(
                    (cell_left + cell_right) / 2,
                    (row_top + row_bottom) / 2 + 14
                )
                lobby_shop_ui.write(
                    shield_labels[tier],
                    align="center",
                    font=("Arial", 9, "bold")
                )

            if row_index in (0, 1):
                button_width = min(150, cell_width - 28)
                button_height = min(44, row_height * 0.28)
                button_left = (cell_left + cell_right - button_width) / 2
                button_right = button_left + button_width
                button_bottom = row_bottom + 16
                button_top = button_bottom + button_height

                upgrade_level = (
                    power_shot_upgrade_level
                    if row_index == 0 else shield_upgrade_level
                )
                if tier == upgrade_level:
                    lobby_shop_ui.color("#9b7700", "#ffdf3a")
                elif tier < upgrade_level:
                    lobby_shop_ui.color("#128a3a", "#128a3a")
                else:
                    lobby_shop_ui.color("#777773", "#777773")
                lobby_shop_ui.goto(button_left, button_bottom)
                lobby_shop_ui.pendown()
                lobby_shop_ui.begin_fill()
                lobby_shop_ui.goto(button_right, button_bottom)
                lobby_shop_ui.goto(button_right, button_top)
                lobby_shop_ui.goto(button_left, button_top)
                lobby_shop_ui.goto(button_left, button_bottom)
                lobby_shop_ui.end_fill()
                lobby_shop_ui.penup()

                lobby_shop_ui.color("white")
                lobby_shop_ui.goto(
                    (button_left + button_right) / 2,
                    (button_bottom + button_top) / 2 - 7
                )
                lobby_shop_ui.write(
                    button_text,
                    align="center",
                    font=("Arial", 10, "bold")
                )


def purchase_power_shot_upgrade(tier):
    global coins, power_shot_upgrade_level

    if current_player_name is None:
        show_notification("Choose a player before buying.", "orange")
        return
    if power_shot_upgrade_level >= 3:
        show_notification("UPGRADE ALREADY OWNED!", "cyan")
        return
    if tier != power_shot_upgrade_level:
        if tier < power_shot_upgrade_level:
            show_notification("UPGRADE ALREADY OWNED!", "cyan")
        else:
            show_notification("BUY PREVIOUS UPGRADES FIRST!", "orange")
        return
    cost = POWER_SHOT_UPGRADE_COSTS[tier]
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    power_shot_upgrade_level += 1
    save_player_profile()
    draw_coin_badge()
    draw_lobby_shop_carousel()
    show_notification("POWER SHOT UPGRADE PURCHASED!", "cyan")


def purchase_shield_upgrade(tier):
    global coins, shield_upgrade_level

    if current_player_name is None:
        show_notification("Choose a player before buying.", "orange")
        return
    if shield_upgrade_level >= 3:
        show_notification("UPGRADE ALREADY OWNED!", "cyan")
        return
    if tier != shield_upgrade_level:
        if tier < shield_upgrade_level:
            show_notification("UPGRADE ALREADY OWNED!", "cyan")
        else:
            show_notification("BUY PREVIOUS UPGRADES FIRST!", "orange")
        return

    cost = SHIELD_UPGRADE_COSTS[tier]
    if coins < cost:
        show_notification("NOT ENOUGH COINS!", "red")
        return

    coins -= cost
    shield_upgrade_level += 1
    save_player_profile()
    draw_coin_badge()
    draw_lobby_shop_carousel()
    show_notification("SHIELD UPGRADE PURCHASED!", "cyan")


def draw_lobby_shop_carousel():
    lobby_shop_ui.clear()
    screen_left, screen_right, screen_bottom = lobby_shop_navigation_bounds()
    coin_left, coin_bottom, _, coin_top = coin_badge_bounds()

    content_left, content_right, content_top, content_bottom = (
        lobby_shop_content_bounds()
    )
    lobby_shop_ui.color("#86c5ff", "#14253c")
    if content_top > content_bottom:
        lobby_shop_ui.goto(content_left, content_top)
        lobby_shop_ui.pendown()
        lobby_shop_ui.begin_fill()
        for _ in range(2):
            lobby_shop_ui.forward(content_right - content_left)
            lobby_shop_ui.right(90)
            lobby_shop_ui.forward(content_top - content_bottom)
            lobby_shop_ui.right(90)
        lobby_shop_ui.end_fill()
        lobby_shop_ui.penup()

    header_left = screen_left + 12
    header_right = coin_left - 8
    lobby_shop_ui.color("#86c5ff", "#14253c")
    lobby_shop_ui.goto(header_left, coin_top)
    lobby_shop_ui.pendown()
    lobby_shop_ui.begin_fill()
    lobby_shop_ui.goto(header_right, coin_top)
    lobby_shop_ui.goto(header_right, coin_bottom)
    lobby_shop_ui.goto(header_left, coin_bottom)
    lobby_shop_ui.goto(header_left, coin_top)
    lobby_shop_ui.end_fill()
    lobby_shop_ui.penup()

    lobby_shop_ui.color("white")
    title_left = screen_left + 20
    title_right = coin_left - 16
    lobby_shop_ui.goto((title_left + title_right) / 2, coin_bottom + 12)
    lobby_shop_ui.write(
        LOBBY_SHOP_PAGES[lobby_shop_page].replace("\n", " "),
        align="center",
        font=("Arial", 16, "bold")
    )

    lobby_shop_ui.goto(0, 115)
    lobby_shop_ui.write("", align="center", font=("Arial", 42, "bold"))
    if lobby_shop_page == 0:
        draw_lobby_shop_placeholders(
            content_left,
            content_right,
            content_top,
            content_bottom,
            5,
            row_labels=(
                "Weapon Upgrade",
                "Damage Upgrade",
                "Speed and Size Upgrade"
            )
        )
    elif lobby_shop_page == 1:
        draw_bonus_ammo_upgrades(
            content_left,
            content_right,
            content_top,
            content_bottom
        )
    elif lobby_shop_page == 2:
        draw_power_shot_upgrades(
            content_left,
            content_right,
            content_top,
            content_bottom
        )
    elif lobby_shop_page == 3:
        draw_lobby_shop_purchase_items(
            content_left,
            content_right,
            content_top,
            content_bottom
        )
    elif lobby_shop_page == 4:
        draw_lobby_shop_placeholders(
            content_left,
            content_right,
            content_top,
            content_bottom,
            3,
            rows=2,
            column_gap=18,
            cell_labels=(
                "First Skin",
                "Second Skin",
                "Third Skin",
                "Fourth Skin",
                "Fifth Skin",
                "Sixth Skin"
            )
        )

    left_edge = screen_left
    right_edge = screen_right
    bottom_edge = screen_bottom
    nav_top = bottom_edge + 42
    nav_bottom = bottom_edge + 4
    nav_y = (nav_top + nav_bottom) / 2
    lobby_shop_ui.color("#45617d", "#0b1422")
    lobby_shop_ui.goto(left_edge, nav_top)
    lobby_shop_ui.pendown()
    lobby_shop_ui.begin_fill()
    for _ in range(2):
        lobby_shop_ui.forward(right_edge - left_edge)
        lobby_shop_ui.right(90)
        lobby_shop_ui.forward(nav_top - nav_bottom)
        lobby_shop_ui.right(90)
    lobby_shop_ui.end_fill()
    lobby_shop_ui.penup()

    lobby_shop_ui.color("white")
    lobby_shop_ui.goto(left_edge + 28, nav_y - 6)
    lobby_shop_ui.write("◀", align="center", font=("Arial", 12, "bold"))
    lobby_shop_ui.goto(right_edge - 28, nav_y - 6)
    lobby_shop_ui.write("▶", align="center", font=("Arial", 12, "bold"))

    first_dot = left_edge + 100
    last_dot = right_edge - 100
    dot_spacing = (last_dot - first_dot) / 4
    dot_positions = tuple(first_dot + index * dot_spacing for index in range(5))
    active_dot = 4 - lobby_shop_page
    for index, dot_x in enumerate(dot_positions):
        lobby_shop_ui.goto(dot_x, nav_y)
        lobby_shop_ui.dot(10, "yellow" if index == active_dot else "white")
    screen.update()


def lobby_shop_navigation_bounds():
    if view_bounds is None:
        return -500, 500, -350
    return view_bounds[0], view_bounds[2], view_bounds[1]


def handle_lobby_shop_click(x, y):
    global lobby_shop_page

    if lobby_shop_page == 2:
        content_bounds = lobby_shop_content_bounds()
        for region in power_shot_upgrade_regions(*content_bounds):
            row_index, tier, button_left, button_bottom, button_right, button_top = region
            if (
                button_left <= x <= button_right and
                button_bottom <= y <= button_top
            ):
                if row_index == 0:
                    purchase_power_shot_upgrade(tier)
                else:
                    purchase_shield_upgrade(tier)
                return True

    if lobby_shop_page == 1:
        content_bounds = lobby_shop_content_bounds()
        for region in bonus_ammo_upgrade_regions(*content_bounds):
            row_index, tier, _, _, _, _, button_left, button_bottom, button_right, button_top = region
            if (
                button_left <= x <= button_right and
                button_bottom <= y <= button_top
            ):
                purchase_bonus_upgrade(row_index, tier)
                return True

    if lobby_shop_page == 3:
        content_bounds = lobby_shop_content_bounds()
        for item, region in zip(
            LOBBY_SHOP_PURCHASE_ITEMS,
            lobby_shop_purchase_regions(*content_bounds)
        ):
            _, _, _, _, button_left, button_bottom, button_right, button_top = (
                region
            )
            if (
                button_left <= x <= button_right and
                button_bottom <= y <= button_top
            ):
                purchase_lobby_shop_item(item[0])
                return True

    left_edge, right_edge, bottom_edge = lobby_shop_navigation_bounds()
    if not (bottom_edge + 2 <= y <= bottom_edge + 44):
        return False

    if left_edge <= x <= left_edge + 56:
        lobby_shop_page = (lobby_shop_page + 1) % len(LOBBY_SHOP_PAGES)
        draw_lobby_shop_carousel()
        return True

    if right_edge - 56 <= x <= right_edge:
        lobby_shop_page = (lobby_shop_page - 1) % len(LOBBY_SHOP_PAGES)
        draw_lobby_shop_carousel()
        return True

    return bottom_edge + 2 <= y <= bottom_edge + 44


def draw_controls():
    controls_ui.clear()
    controls_ui.pensize(2)
    controls_ui.color("#45617d")
    for divider_x in (-310, 310):
        controls_ui.penup()
        controls_ui.goto(divider_x, -330)
        controls_ui.pendown()
        controls_ui.goto(divider_x, 330)
    controls_ui.penup()
    controls_ui.color("lightblue")

    controls = (
    )
    for text, y, size, weight in controls:
        controls_ui.goto(-480, y)
        controls_ui.write(text, align="left", font=("Arial", size, weight))


update_info()
notification = turtle.Turtle()
notification.hideturtle()
notification.color("white")
notification.penup()
notification.goto(0, 200)
info.hideturtle()

def update_boss_health():
    update_meters()


def show_notification(message, color):
    notification.clear()
    notification.color(color)
    notification.hideturtle()
    notification.write(
        message,
        align="center",
        font=("Arial", 15, "bold")
    )


def activate_coin_multiplier():
    global coin_multiplier_active, coin_multiplier_token

    coin_multiplier_active = True
    coin_multiplier_token += 1
    activation_token = coin_multiplier_token
    draw_coin_badge()
    screen.ontimer(
        lambda: deactivate_coin_multiplier(activation_token),
        15000
    )


def deactivate_coin_multiplier(activation_token):
    global coin_multiplier_active

    if activation_token != coin_multiplier_token:
        return

    coin_multiplier_active = False
    draw_coin_badge()


def apply_level_rewards(old_level, new_level):
    global level, ammo, power_shots, shield_charges, triple_charges

    level = new_level
    level_count = new_level - old_level
    milestone_count = new_level // 10 - old_level // 10
    award_coins(level_count + milestone_count * 4)
    for reached_level in range(old_level + 1, new_level + 1):
        if reached_level % 7 == 0:
            create_bonus_ship("coin_multiplier")
    if old_level // 9 != new_level // 9:
        set_game_background_for_level()

    ammo = min(max_ammo, ammo + 20 * level_count)
    new_power = new_level // 5 - old_level // 5
    power_shots += new_power
    new_gadgets = new_level // 4 - old_level // 4
    shield_charges += new_gadgets
    triple_charges += new_gadgets
    return new_power, new_gadgets


def check_level_up():
    global level, enemy_kills

    old_level = level
    messages = []
    boss_level_reached = False

    while boss is None and enemy_kills >= kills_required_for_level(level):
        enemy_kills -= kills_required_for_level(level)
        new_power, new_gadgets = apply_level_rewards(level, level + 1)

        if new_power > 0:
            messages.append("POWER SHOT READY!")
        if new_gadgets > 0:
            messages.append("SHIELD + TRIPLE READY!")
        if level % 9 == 0:
            boss_level_reached = True
            break

    if level > old_level:
        show_notification(" + ".join(messages) or "LEVEL UP!", "blue" if messages else "white")
        update_ammo()
        if boss_level_reached:
            screen.ontimer(start_boss_fight, 0)

    update_info()


def award_enemy_kills(count):
    global enemy_kills
    enemy_kills += count
    check_level_up()


def show_points(x, y, message, color):
    if transient_text_pool:
        text = transient_text_pool.pop()
    else:
        text = turtle.Turtle()
        text.hideturtle()
        text.penup()

    text.generation = getattr(text, "generation", 0) + 1
    generation = text.generation
    text.clear()
    text.hideturtle()
    text.color(color)
    text.goto(x, y)
    text.write(
        message,
        align="center",
        font=("Arial", 14, "bold")
    )
    transient_text.append(text)

    def clear_points_text():
        if text.generation != generation or text not in transient_text:
            return

        text.clear()
        text.hideturtle()
        transient_text.remove(text)
        transient_text_pool.append(text)

    screen.ontimer(clear_points_text, 800)


def create_engine_flame(x, y):
    flame = turtle.Turtle()
    flame.shape("triangle")
    flame.penup()
    flame.speed(0)
    flame.setheading(90)
    flame.color("orangered")
    flame.shapesize(stretch_wid=0.35, stretch_len=0.8)
    flame.goto(x, y + 18)
    flame.flame_phase = random.randrange(4)
    flame.animation_frame = -1
    return flame


def update_engine_flame(entity):
    flame = entity.engine_flame
    flame.goto(entity.xcor(), entity.ycor() + getattr(entity, "flame_offset", 18))

    animation_frame = (game_frame_count + flame.flame_phase) // 4
    if animation_frame == flame.animation_frame:
        return

    colors = ("orangered", "orange", "gold")
    sizes = ((0.35, 0.8), (0.3, 0.65), (0.4, 0.95))
    frame = animation_frame % len(colors)
    flame.color(colors[frame])
    flame.shapesize(stretch_wid=sizes[frame][0], stretch_len=sizes[frame][1])
    flame.animation_frame = animation_frame


def acquire_bullet(shape):
    if bullet_pool:
        bullet = bullet_pool.pop()
        set_bullet_shape(bullet, shape)
        bullet.shapesize(1, 1)
        bullet.showturtle()
        return bullet

    bullet = turtle.Turtle()
    set_bullet_shape(bullet, shape)
    bullet.penup()
    bullet.speed(0)
    return bullet


def recycle_bullet(bullet, source_list):
    bullet.hideturtle()
    source_list.remove(bullet)
    bullet_pool.append(bullet)


def spawn_visual_effect(x, y, effect_type):
    particle_count = 1 if effect_type == "smoke" else 4

    for _ in range(particle_count):
        if len(visual_particles) >= max_visual_particles:
            break

        if visual_particle_pool:
            particle = visual_particle_pool.pop()
            particle.showturtle()
        else:
            particle = turtle.Turtle()
            particle.shape("circle")
            particle.penup()
            particle.speed(0)

        particle.goto(x, y)
        particle.effect_type = effect_type

        if effect_type == "smoke":
            particle.color(random.choice(("#687987", "#83919b", "#a9b5bf")))
            particle.dx = random.uniform(-0.45, 0.45)
            particle.dy = random.uniform(0.35, 1.0)
            particle.life = random.randint(8, 12)
            particle.shapesize(stretch_wid=0.12, stretch_len=0.12)
        else:
            particle.color(random.choice(("white", "yellow", "orange", "orangered")))
            angle = random.uniform(0, math.tau)
            speed = random.uniform(1.0, 3.5)
            particle.dx = math.cos(angle) * speed
            particle.dy = math.sin(angle) * speed
            particle.life = random.randint(12, 18)
            particle.shapesize(stretch_wid=0.25, stretch_len=0.25)

        particle.max_life = particle.life
        visual_particles.append(particle)


def update_visual_effects():
    index = 0
    while index < len(visual_particles):
        particle = visual_particles[index]
        particle.setx(particle.xcor() + particle.dx)
        particle.sety(particle.ycor() + particle.dy)
        particle.life -= 1

        if particle.effect_type == "smoke":
            progress = 1 - particle.life / particle.max_life
            size = 0.12 + progress * 0.18
            particle.shapesize(stretch_wid=size, stretch_len=size)
        else:
            size = 0.25 + (1 - particle.life / particle.max_life) * 0.2
            particle.shapesize(stretch_wid=size, stretch_len=size)

        if particle.life <= 0:
            particle.hideturtle()
            visual_particles.pop(index)
            visual_particle_pool.append(particle)
        else:
            index += 1
    
def update_ammo():
    update_meters()


def ammo_regeneration():
    global ammo

    if game_over:
        return

    if game_paused:
        screen.ontimer(ammo_regeneration, 1000)
        return

    ammo = min(max_ammo, ammo + 1)
    update_ammo()

    screen.ontimer(ammo_regeneration, 3500)
    
# =========================
# תנועת השחקן
# =========================

def left_on():
    global moving_left
    moving_left = game_started and not game_over and not game_paused

def left_off():
    global moving_left
    moving_left = False

def right_on():
    global moving_right
    moving_right = game_started and not game_over and not game_paused

def right_off():
    global moving_right
    moving_right = False
    
def up_on():
    global moving_up
    moving_up = game_started and not game_over and not game_paused

def up_off():
    global moving_up
    moving_up = False

def down_on():
    global moving_down
    moving_down = game_started and not game_over and not game_paused

def down_off():
    global moving_down
    moving_down = False
def setup_game_controls():
    screen.listen()

    screen.onkeypress(left_on, "a")
    screen.onkeyrelease(left_off, "a")
    screen.onkeypress(left_on, "A")
    screen.onkeyrelease(left_off, "A")

    screen.onkeypress(right_on, "d")
    screen.onkeyrelease(right_off, "d")
    screen.onkeypress(right_on, "D")
    screen.onkeyrelease(right_off, "D")

    screen.onkeypress(up_on, "w")
    screen.onkeyrelease(up_off, "w")
    screen.onkeypress(up_on, "W")
    screen.onkeyrelease(up_off, "W")

    screen.onkeypress(down_on, "s")
    screen.onkeyrelease(down_off, "s")
    screen.onkeypress(down_on, "S")
    screen.onkeyrelease(down_off, "S")

    screen.onkeypress(shoot, " ")

    screen.onkeypress(power_shot, "k")
    screen.onkeypress(power_shot, "K")
    screen.onkeypress(activate_shield, "j")
    screen.onkeypress(activate_shield, "J")
    screen.onkeypress(activate_triple, "h")
    screen.onkeypress(activate_triple, "H")

    screen.getcanvas().focus_force()


# =========================
# ירי של השחקן בעכבר
# =========================

def shoot(x=0, y=0):
    global ammo

    if not game_started or game_over or game_paused or ammo <= 0:
        return

    ammo -= 1
    update_ammo()

    bullet = acquire_bullet(player_laser_sprite)
    bullet.goto(ship.xcor(), ship.ycor() + 20)
    bullet.dx = 0
    bullet.dy = 12

    bullets.append(bullet)
    spawn_visual_effect(ship.xcor(), ship.ycor() + 18, "smoke")
    
screen.onclick(shoot)
screen.onkeypress(shoot, ' ')

# =========================
# יצירת חלליות אויב
# =========================

def create_enemy(x=None, y=340, from_boss=False):
    if game_over or (not from_boss and (boss is not None or level % 9 == 0)):
        return

    if x is None:
        x = random.randint(-270, 270)

    enemy_color = random.choice(["red", "orange", "magenta", "cyan", "lime", "yellow"])

    if enemy_pool:
        enemy = enemy_pool.pop()
        engine_flame = enemy.engine_flame
        enemy.showturtle()
        engine_flame.showturtle()
        engine_flame.animation_frame = -1
    else:
        engine_flame = create_engine_flame(x, y)
        enemy = turtle.Turtle()
        enemy.penup()

    set_sprite(enemy, enemy_sprite_paths[enemy_color])
    enemy.goto(x, y)
    enemy.engine_flame = engine_flame

    enemies.append(enemy)


def recycle_enemy(enemy):
    enemy.engine_flame.hideturtle()
    enemy.hideturtle()
    if enemy in enemies:
        enemies.remove(enemy)
    enemy_pool.append(enemy)


def start_boss_fight():
    global boss, boss_hits_remaining, boss_hits_total
    global boss_special_damage, boss_movement_speed

    if boss is not None or game_over:
        return

    for enemy in enemies[:]:
        recycle_enemy(enemy)

    x = 0
    y = 0
    boss = turtle.Turtle()
    boss_color = random.choice(("red", "orange", "magenta", "cyan", "lime", "yellow"))
    set_sprite(boss, boss_sprite_paths[boss_color])
    boss.shapesize(5, 5)
    boss.penup()
    boss.goto(x, y)
    boss.engine_flame = create_engine_flame(x, y)
    boss.engine_flame.shapesize(stretch_wid=1.2, stretch_len=2.4)
    boss.flame_offset = 50
    boss.next_contact_frame = 0
    boss.phase = 1
    boss.phase_started_frame = game_frame_count
    boss.next_phase_attack_frame = game_frame_count + 1
    boss.phase_waves_fired = 0
    boss.phase_one_shots_fired = 0
    boss.move_target_x = x
    boss.move_target_y = y
    boss.last_horizontal_direction = None
    boss.last_vertical_direction = None
    boss.movement_speed = boss_movement_speed / 2
    boss_movement_speed = min(8.0, boss_movement_speed + 0.5)
    boss.next_move_frame = game_frame_count + 1
    boss.special_damage = boss_special_damage
    boss_hits_total = (boss_hits_total * 3 + 1) // 2
    boss_hits_remaining = boss_hits_total
    boss_special_damage = (boss_special_damage * 3 + 1) // 2

    update_boss_health()
    show_notification("BOSS FIGHT!", "orangered")


def choose_boss_step(position, previous_direction, minimum, maximum, min_step, max_step):
    direction = random.choice((-1, 1)) if previous_direction is None else -previous_direction
    distance = random.randint(min_step, max_step)
    target = max(minimum, min(maximum, position + direction * distance))
    return target, direction


def update_boss_movement():
    if boss is None:
        return

    delta_x = boss.move_target_x - boss.xcor()
    if delta_x:
        boss.setx(
            boss.move_target_x
            if abs(delta_x) <= boss.movement_speed
            else boss.xcor() + math.copysign(boss.movement_speed, delta_x)
        )

    delta_y = boss.move_target_y - boss.ycor()
    if delta_y:
        boss.sety(
            boss.move_target_y
            if abs(delta_y) <= boss.movement_speed
            else boss.ycor() + math.copysign(boss.movement_speed, delta_y)
        )

    if (
        boss.xcor() != boss.move_target_x
        or boss.ycor() != boss.move_target_y
        or game_frame_count < boss.next_move_frame
    ):
        return

    if random.choice(("horizontal", "vertical")) == "horizontal":
        boss.move_target_x, boss.last_horizontal_direction = choose_boss_step(
            boss.xcor(),
            boss.last_horizontal_direction,
            -210,
            210,
            55,
            115,
        )
    else:
        boss.move_target_y, boss.last_vertical_direction = choose_boss_step(
            boss.ycor(),
            boss.last_vertical_direction,
            -25,
            170,
            45,
            95,
        )

    boss.next_move_frame = game_frame_count + random.randint(20, 40)


def create_boss_bullet(x, y, dx, dy, ignores_shield=False):
    bullet = acquire_bullet("circle")
    bullet.color("red" if ignores_shield else "orange")
    bullet.shapesize(0.7, 0.7)
    bullet.penup()
    bullet.goto(x, y)
    bullet.dx = dx
    bullet.dy = dy
    bullet.damage = boss.special_damage
    bullet.ignores_shield = ignores_shield
    boss_bullets.append(bullet)


def fire_boss_phase_one():
    shot_index = boss.phase_one_shots_fired
    if shot_index < 25:
        angle_progress = shot_index / 24.0
        angle_degrees = 20 + 50 * angle_progress
        horizontal_direction = -1
    else:
        angle_progress = (shot_index - 25) / 24.0
        angle_degrees = 70 - 50 * angle_progress
        horizontal_direction = 1

    angle = math.radians(angle_degrees)
    speed = 10
    dx = horizontal_direction * speed * math.cos(angle)
    dy = -speed * math.sin(angle)
    create_boss_bullet(boss.xcor(), boss.ycor(), dx, dy)
    boss.phase_one_shots_fired += 1


def fire_boss_phase_two():
    safe_lanes = {2, 8, 14}
    for lane in range(18):
        if lane not in safe_lanes:
            x = -280 + lane * (560 / 17)
            create_boss_bullet(x, boss.ycor(), 0, -7)


def fire_boss_phase_three():
    vertical_distance = max(1, abs(boss.ycor() - ship.ycor()))
    target_dx = (ship.xcor() - boss.xcor()) * 8 / vertical_distance
    for spread in (-2, 0, 2):
        create_boss_bullet(
            boss.xcor(),
            boss.ycor(),
            max(-5, min(5, target_dx + spread)),
            -8,
            ignores_shield=True
        )


def update_boss_attack():
    global boss_phase_three_minions

    if boss is None:
        return

    if game_frame_count - boss.phase_started_frame >= 150:
        boss.phase = boss.phase % 3 + 1
        boss.phase_started_frame = game_frame_count
        boss.next_phase_attack_frame = game_frame_count + 1
        boss.phase_waves_fired = 0
        boss.phase_one_shots_fired = 0
        update_boss_health()
        show_notification(f"BOSS PHASE {boss.phase}!", "orangered")

        if boss.phase == 3:
            for _ in range(boss_phase_three_minions):
                create_enemy(
                    random.randint(-270, 270),
                    boss.ycor(),
                    from_boss=True
                )
            boss_phase_three_minions = (boss_phase_three_minions * 6 + 4) // 5

    if game_frame_count < boss.next_phase_attack_frame:
        return

    if boss.phase == 1:
        if boss.phase_one_shots_fired < 50:
            fire_boss_phase_one()
            boss.next_phase_attack_frame = game_frame_count + 4
    elif boss.phase == 2 and boss.phase_waves_fired < 5:
        fire_boss_phase_two()
        boss.phase_waves_fired += 1
        boss.next_phase_attack_frame = game_frame_count + 35
    elif boss.phase == 3:
        fire_boss_phase_three()
        boss.next_phase_attack_frame = game_frame_count + 50


def hit_boss():
    global boss, boss_hits_remaining, score, total_kills

    if boss is None:
        return

    boss_hits_remaining -= 1
    spawn_visual_effect(boss.xcor(), boss.ycor(), "explosion")

    if boss_hits_remaining > 0:
        update_boss_health()
        return

    boss.engine_flame.hideturtle()
    boss.hideturtle()
    boss = None
    boss_hits_remaining = 0
    score += 3000
    total_kills += 1
    award_coins(5)
    apply_level_rewards(level, level + 2)
    check_level_up()
    update_ammo()
    show_notification(f"BOSS DEFEATED! +3000 | LEVEL {level}", "yellow")
    screen.ontimer(enemy_spawner, 1000)


# =========================
# חלליות בונוס
# =========================

def draw_bonus_star_border(bonus):
    border = bonus.star_border
    cx = bonus.xcor()
    cy = bonus.ycor()
    outer_radius = 38
    inner_radius = 17

    border.clear()
    border.penup()
    border.hideturtle()
    border.goto(
        cx + outer_radius * math.sin(0),
        cy + outer_radius * math.cos(0)
    )
    border.pendown()

    for i in range(1, 11):
        angle = math.radians(i * 36)
        radius = outer_radius if i % 2 == 0 else inner_radius
        border.goto(
            cx + radius * math.sin(angle),
            cy + radius * math.cos(angle)
        )

    border.penup()


def create_bonus_ship(bonus_type=None):
    if game_over:
        return

    if game_paused:
        screen.ontimer(lambda: create_bonus_ship(bonus_type), 1000)
        return

    x = random.randint(-250, 250)
    y = 340
    if bonus_pool:
        bonus = bonus_pool.pop()
        bonus.showturtle()
        engine_flame = bonus.engine_flame
        engine_flame.showturtle()
        engine_flame.animation_frame = -1
        engine_flame.flame_phase = random.randrange(4)
    else:
        engine_flame = create_engine_flame(x, y)
        bonus = turtle.Turtle()
        bonus.penup()
        bonus.engine_flame = engine_flame
        bonus.star_border = turtle.Turtle()
        bonus.star_border.hideturtle()
        bonus.star_border.penup()
        bonus.star_border.speed(0)
        bonus.star_border.color("yellow")
        bonus.star_border.pensize(2)

    bonus.shapesize(0.75, 0.75)
    bonus.goto(x, y)
    bonus.engine_flame = engine_flame
    engine_flame.goto(x, y + 18)

    bonus.bonus_type = (
        random.choice(["hp", "ammo", "score"])
        if bonus_type is None else bonus_type
    )
    bonus.star_border.color(
        "#ffb000" if bonus.bonus_type == "coin_multiplier" else "yellow"
    )

    if bonus.bonus_type == "hp":
        set_sprite(bonus, enemy_sprite_paths["cyan"])
    elif bonus.bonus_type == "ammo":
        set_sprite(bonus, enemy_sprite_paths["yellow"])
    elif bonus.bonus_type == "coin_multiplier":
        set_sprite(bonus, enemy_sprite_paths["orange"])
    else:
        set_sprite(bonus, enemy_sprite_paths["magenta"])

    draw_bonus_star_border(bonus)

    bonus_ships.append(bonus)

    if bonus_type is None:
        screen.ontimer(create_bonus_ship, random.randint(8000, 15000))


def recycle_bonus(bonus):
    bonus.engine_flame.hideturtle()
    bonus.hideturtle()
    bonus.star_border.clear()
    bonus.star_border.hideturtle()
    if bonus in bonus_ships:
        bonus_ships.remove(bonus)
    bonus_pool.append(bonus)


def collect_bonus(bonus):
    global hp, ammo, score, total_kills

    if bonus.bonus_type == "hp":
        if bonus_hp_upgrade_level == 0:
            hp_amount = 200
        elif bonus_hp_upgrade_level == 1:
            hp_amount = 230
        elif bonus_hp_upgrade_level == 2:
            hp_amount = 260
        else:
            hp_amount = 280
        hp = min(hp_meter_max, hp + hp_amount)
        if bonus_hp_upgrade_level >= 3:
            score += 200
            message = f"+{hp_amount} HP +200 SCORE"
        else:
            message = f"+{hp_amount} HP"
        color = "lightblue"

    elif bonus.bonus_type == "ammo":
        if bonus_ammo_upgrade_level == 0:
            ammo_amount = 30
        elif bonus_ammo_upgrade_level == 1:
            ammo_amount = 40
        elif bonus_ammo_upgrade_level == 2:
            ammo_amount = 50
        else:
            ammo_amount = 60
        ammo = min(max_ammo, ammo + ammo_amount)
        if bonus_ammo_upgrade_level >= 3:
            hp = min(hp_meter_max, hp + 100)
            message = f"+{ammo_amount} AMMO +100 HP"
        else:
            message = f"+{ammo_amount} AMMO"
        color = "yellow"

    elif bonus.bonus_type == "coin_multiplier":
        activate_coin_multiplier()
        message = "2X COINS FOR 15 SECONDS!"
        color = "orange"

    elif bonus.bonus_type == "score":
        if bonus_score_upgrade_level == 0:
            points = 300
        elif bonus_score_upgrade_level == 1:
            points = 400
        elif bonus_score_upgrade_level == 2:
            points = 525
        else:
            points = 650

        if triple_active:
            points *= 3

        score += points
        if bonus_score_upgrade_level >= 3:
            ammo = min(max_ammo, ammo + 40)
            message = f"+{points} SCORE +40 AMMO"
        else:
            message = f"+{points} SCORE"
        color = "pink"

    show_points(
        bonus.xcor(),
        bonus.ycor(),
        message,
        color
    )

    spawn_visual_effect(bonus.xcor(), bonus.ycor(), "explosion")
    recycle_bonus(bonus)
    total_kills += 1
    award_coins(3)
    award_enemy_kills(2)

    update_info()
    update_ammo()


# =========================
# ירי של האויבים
# =========================

def enemy_shoot():
    if game_over:
        return

    if game_paused:
        screen.ontimer(enemy_shoot, 1000)
        return

    shooters = enemies[:]
    if boss is not None:
        shooters.append(boss)

    if shooters:
        enemy = random.choice(shooters)

        bullet = acquire_bullet(enemy_laser_sprite)
        bullet.goto(enemy.xcor(), enemy.ycor())
        spawn_visual_effect(enemy.xcor(), enemy.ycor() - 12, "smoke")

        # הכדור מכוון לכיוון השחקן
        dx = ship.xcor() - enemy.xcor()
        dy = ship.ycor() - enemy.ycor()
        
        dx += random.randint(-180, 180)
        dy += random.randint(-80, 80)

        distance = math.sqrt(dx**2 + dy**2)

        if enemy is boss:
            vertical_distance = max(1, abs(ship.ycor() - enemy.ycor()))
            bullet.dx = max(-3, min(3, (ship.xcor() - enemy.xcor()) * 5 / vertical_distance))
            bullet.dy = -5
        elif distance != 0:
            bullet.dx = dx / distance * 5
            bullet.dy = dy / distance * 5
        else:
            bullet.dx = 0
            bullet.dy = -5

        bullet.boss_shot = enemy is boss
        enemy_bullets.append(bullet)

    delay = 3 * max(300, 1100 - level * 100)
    screen.ontimer(enemy_shoot, delay)
    
def fire_power_shot_barrage():
    if not game_started or game_over:
        return
    if game_paused:
        screen.ontimer(fire_power_shot_barrage, 1000)
        return
    screen_width = 600
    for i in range(50):
        bullet = acquire_bullet(player_laser_sprite)
        offset = -screen_width / 2 + 10 + i * ((screen_width - 20) / 49)
        bullet.goto(offset, ship.ycor() + 20)
        bullet.dx = 0
        bullet.dy = 12
        bullets.append(bullet)

    spawn_visual_effect(ship.xcor(), ship.ycor() + 18, "smoke")


def activate_power_shot_upgrade_shield():
    global shield_active
    if not game_started or game_over:
        return
    if game_paused:
        screen.ontimer(activate_power_shot_upgrade_shield, 1000)
        return
    if shield_active:
        return
    shield_active = True
    shield_effect.goto(ship.xcor(), ship.ycor())
    shield_effect.showturtle()
    show_notification("UPGRADE SHIELD ACTIVE!", "cyan")
    screen.ontimer(deactivate_shield, 5000)


def power_shot():
    global power_shots

    if not game_started or game_over or game_paused:
        return

    if power_shots <= 0:
        show_notification("NO POWER SHOTS!", "red")
        return

    power_shots -= 1
    fire_power_shot_barrage()

    extra_shot_delays = (
        (),
        (2000,),
        (2000, 3000),
        (2000, 3000, 4000),
    )[power_shot_upgrade_level]
    for delay in extra_shot_delays:
        screen.ontimer(fire_power_shot_barrage, delay)

    if power_shot_upgrade_level >= 3:
        screen.ontimer(activate_power_shot_upgrade_shield, 4000)

    show_notification("POWER SHOT!", "yellow")
    update_info()
    update_ammo()


def activate_shield():
    global shield_active, shield_charges, score

    if not game_started or game_over or game_paused or shield_active:
        return

    if shield_charges <= 0:
        show_notification("NO SHIELD!", "red")
        return

    shield_charges -= 1
    shield_active = True
    shield_effect.goto(ship.xcor(), ship.ycor())
    shield_effect.showturtle()

    show_notification("SHIELD ACTIVE!", "cyan")
    update_info()
    update_ammo()

    duration = 15000
    if shield_upgrade_level >= 1:
        duration = 20000
    if shield_upgrade_level >= 3:
        duration = 22000
        score += 300
        show_notification("SHIELD ACTIVE! +300 SCORE", "cyan")
    screen.ontimer(deactivate_shield, duration)


def deactivate_shield():
    global shield_active

    if game_paused:
        screen.ontimer(deactivate_shield, 1000)
        return

    shield_active = False
    shield_effect.hideturtle()

    show_notification("SHIELD OVER!", "white")


def activate_triple():
    global triple_active, triple_charges

    if not game_started or game_over or game_paused or triple_active:
        return

    if triple_charges <= 0:
        show_notification("NO TRIPLE SCORE!", "red")
        return

    triple_charges -= 1
    triple_active = True

    show_notification("TRIPLE SCORE ACTIVE!", "pink")
    update_info()
    update_ammo()

    screen.ontimer(deactivate_triple, 15000)


def deactivate_triple():
    global triple_active

    if game_paused:
        screen.ontimer(deactivate_triple, 1000)
        return

    triple_active = False
    show_notification("TRIPLE SCORE OVER!", "white")
# =========================
# הורדת חיים
# =========================

def damage(amount):
    global hp

    if game_over or revive_offer_active or revive_immunity_active:
        return

    hp -= amount

    update_info()

    if hp < 1:
        end_game()
        
screen.listen()

screen.onkeypress(power_shot, "k")
screen.onkeypress(power_shot, "K")

screen.onkeypress(activate_shield, "j")
screen.onkeypress(activate_shield, "J")

screen.onkeypress(activate_triple, "h")
screen.onkeypress(activate_triple, "H")


def end_game():
    global game_paused, revive_offer_active, revive_offer_seconds
    global revive_offer_error

    if game_over or revive_offer_active:
        return

    revive_offer_active = True
    revive_offer_seconds = 5
    revive_offer_error = ""
    game_paused = True
    screen.onclick(revive_offer_click)
    draw_revive_offer()
    screen.ontimer(revive_offer_tick, 1000)


def draw_revive_offer():
    game_over_message.clear()
    game_over_message.color("white")
    game_over_message.goto(0, 100)
    game_over_message.write(
        "REVIVE?",
        align="center",
        font=("Arial", 36, "bold")
    )
    game_over_message.goto(0, 55)
    game_over_message.write(
        f"Cost: 4999 coins | Time left: {revive_offer_seconds}s",
        align="center",
        font=("Arial", 16, "bold")
    )

    for left, right, label in ((-150, -10, "YES"), (10, 150, "NO")):
        game_over_message.penup()
        game_over_message.goto(left, -5)
        game_over_message.pendown()
        for _ in range(2):
            game_over_message.forward(right - left)
            game_over_message.right(90)
            game_over_message.forward(55)
            game_over_message.right(90)
        game_over_message.penup()
        game_over_message.goto((left + right) / 2, -48)
        game_over_message.write(
            label,
            align="center",
            font=("Arial", 16, "bold")
        )

    if revive_offer_error:
        game_over_message.goto(0, -100)
        game_over_message.color("orange")
        game_over_message.write(
            revive_offer_error,
            align="center",
            font=("Arial", 14, "bold")
        )
    screen.update()


def revive_offer_tick():
    global revive_offer_seconds

    if not revive_offer_active:
        return

    if revive_offer_seconds <= 1:
        finish_game_over()
        return

    revive_offer_seconds -= 1
    draw_revive_offer()
    screen.ontimer(revive_offer_tick, 1000)


def revive_offer_click(x, y):
    global coins, hp, power_shots, game_over, game_paused
    global revive_offer_active, revive_offer_error
    global revive_immunity_active, revive_immunity_token
    global moving_left, moving_right, moving_up, moving_down
    global shield_active

    if not revive_offer_active or not (-60 <= y <= -5):
        return

    if -150 <= x <= -10:
        if coins < 4999:
            revive_offer_error = "NOT ENOUGH COINS"
            draw_revive_offer()
            return

        coins -= 4999
        save_player_profile()
        draw_coin_badge()
        revive_offer_active = False
        game_over = False
        game_paused = False
        hp = 1000
        power_shots = 1
        moving_left = False
        moving_right = False
        moving_up = False
        moving_down = False
        shield_active = False
        shield_effect.hideturtle()
        revive_immunity_active = True
        revive_immunity_token += 1
        immunity_token = revive_immunity_token
        screen.ontimer(
            lambda: end_revive_immunity(immunity_token),
            5000
        )
        game_over_message.clear()
        draw_pause_button()
        update_info()
        update_ammo()
        screen.onclick(game_click)
        screen.listen()
        screen.getcanvas().focus_force()
        show_notification("REVIVED! 5 SECONDS OF INVULNERABILITY", "cyan")
        game_loop()
        return

    if 10 <= x <= 150:
        finish_game_over()


def end_revive_immunity(immunity_token):
    global revive_immunity_active

    if immunity_token == revive_immunity_token:
        revive_immunity_active = False


def finish_game_over():
    global game_over, game_started, game_paused, resume_countdown_active
    global revive_offer_active
    global last_score, high_score

    if game_over and not revive_offer_active:
        return

    revive_offer_active = False
    game_over = True
    game_started = False
    game_paused = False
    resume_countdown_active = False
    last_score = score

    if last_score > high_score:
        high_score = last_score
    save_player_profile()

    ship.hideturtle()
    clear_game_objects()
    info.hideturtle()

    game_over_message.clear()
    game_over_message.goto(0, 20)
    game_over_message.color("red")
    game_over_message.hideturtle()
    game_over_message.write(
        "GAME OVER",
        align="center",
        font=("Arial", 40, "bold")
    )
    screen.update()
    screen.ontimer(show_lobby, 2000)

# =========================
# יצירת אויבים בהדרגה
# =========================

def enemy_spawner():
    if game_over:
        return

    if game_paused:
        screen.ontimer(enemy_spawner, 1000)
        return

    if level % 9 == 0 and boss is None:
        start_boss_fight()

    if boss is None:
        max_active_enemies = 2 * (3 + (level - 1) // 2)

        if len(enemies) < max_active_enemies:
            create_enemy()

        level_steps = (level - 1) // 3
        delay = max(1800, 3500 - level_steps * 300)
    else:
        delay = 1000

    screen.ontimer(enemy_spawner, delay)

# =========================
# לולאת המשחק
# =========================

def game_loop():
    global game_frame_count
    global boss
    global score, level, ammo, power_shots, total_kills
    global shield_charges, triple_charges
    if not game_started or game_over:
        return

    if game_paused:
        screen.ontimer(game_loop, 20)
        return

    game_frame_count += 1

    # תנועת השחקן
    if moving_left and ship.xcor() > -270:
       ship.setx(ship.xcor() - ship_speed)

    if moving_right and ship.xcor() < 270:
       ship.setx(ship.xcor() + ship_speed)
        
    if moving_up and ship.ycor() < 290:
       ship.sety(ship.ycor() + ship_speed)

    if moving_down and ship.ycor() > -320:
       ship.sety(ship.ycor() - ship_speed)

    if shield_active:
        shield_effect.goto(ship.xcor(), ship.ycor())

    # תנועת הכדורים של השחקן
    for bullet in bullets[:]:
        bullet.setx(bullet.xcor() + bullet.dx)
        bullet.sety(bullet.ycor() + bullet.dy)

        if abs(bullet.xcor()) > 320 or abs(bullet.ycor()) > 370:
            recycle_bullet(bullet, bullets)

    # תנועת האויבים
    for enemy in enemies[:]:

        enemy_speed = 2.4 + (level // 5) * 0.4
        enemy.sety(enemy.ycor() - enemy_speed)
        update_engine_flame(enemy)

        # אויב עבר את הגבול
        if enemy.ycor() < -340:
            if shield_active and shield_upgrade_level >= 2:
                recycle_enemy(enemy)
                continue
            show_points(enemy.xcor(), enemy.ycor(), "-30 HP", "red")
            recycle_enemy(enemy)
            damage(30)

            if game_over or revive_offer_active:
                return

            continue

        # התנגשות ישירה עם השחקן
        if enemy.distance(ship) < 30:

            spawn_visual_effect(enemy.xcor(), enemy.ycor(), "explosion")
            recycle_enemy(enemy)

            if shield_active:
                continue

            show_points(enemy.xcor(), enemy.ycor(), "-30 HP", "red")
            damage(30)

            if game_over or revive_offer_active:
                return

            continue
        # בדיקת פגיעה באויב
                # בדיקת פגיעה באויב
        for bullet in bullets[:]:

            if enemy.distance(bullet) < 25:

                spawn_visual_effect(enemy.xcor(), enemy.ycor(), "explosion")

                recycle_enemy(enemy)
                recycle_bullet(bullet, bullets)

                points = 100 * (3 if triple_active else 1)
                score += points
                total_kills += 1
                award_coins(2)
                award_enemy_kills(1)
                show_points(
                    enemy.xcor(),
                    enemy.ycor(),
                    f"+{points}",
                    "pink" if triple_active else "lime"
                )

                update_info()

                break

    if boss is not None:
        update_boss_movement()
        update_engine_flame(boss)
        update_boss_attack()

        if boss.distance(ship) < 55 and game_frame_count >= boss.next_contact_frame:
            spawn_visual_effect(ship.xcor(), ship.ycor(), "explosion")
            show_points(ship.xcor(), ship.ycor(), "-30 HP", "red")
            damage(30)
            boss.next_contact_frame = game_frame_count + 50

            if game_over or revive_offer_active:
                return

        for bullet in bullets[:]:
            if boss is None:
                break

            if boss.distance(bullet) < 45:
                recycle_bullet(bullet, bullets)
                hit_boss()

    for bullet in boss_bullets[:]:
        bullet.setx(bullet.xcor() + bullet.dx)
        bullet.sety(bullet.ycor() + bullet.dy)

        if bullet.xcor() > 290:
            bullet.setx(290)
            bullet.dx = -abs(bullet.dx)
        elif bullet.xcor() < -290:
            bullet.setx(-290)
            bullet.dx = abs(bullet.dx)

        if bullet.ycor() < -370:
            recycle_bullet(bullet, boss_bullets)
            continue

        if bullet.distance(ship) < 22:
            recycle_bullet(bullet, boss_bullets)

            if shield_active and not bullet.ignores_shield:
                continue

            show_points(
                ship.xcor(),
                ship.ycor(),
                f"-{bullet.damage} HP",
                "red"
            )
            damage(bullet.damage)

            if game_over or revive_offer_active:
                return

    # תנועת חלליות הבונוס
    for bonus in bonus_ships[:]:

        bonus.sety(bonus.ycor() - 3)
        update_engine_flame(bonus)
        if game_frame_count % 3 == 0:
            draw_bonus_star_border(bonus)

        # חללית הבונוס יצאה מהמסך
        if bonus.ycor() < -340:
            recycle_bonus(bonus)
            continue

        # בדיקת פגיעה באמצעות כדור
        for bullet in bullets[:]:

            if bonus.distance(bullet) < 25:

                recycle_bullet(bullet, bullets)

                collect_bonus(bonus)
                break

    # תנועת כדורי האויבים
    for bullet in enemy_bullets[:]:

        bullet.setx(bullet.xcor() + bullet.dx)
        bullet.sety(bullet.ycor() + bullet.dy)

        if bullet.boss_shot:
            if bullet.xcor() > 290:
                bullet.setx(290)
                bullet.dx = -abs(bullet.dx)
            elif bullet.xcor() < -290:
                bullet.setx(-290)
                bullet.dx = abs(bullet.dx)
            bullet_left_screen = bullet.ycor() < -370
        else:
            bullet_left_screen = (
                abs(bullet.xcor()) > 320 or
                abs(bullet.ycor()) > 370
            )

        if bullet_left_screen:
            recycle_bullet(bullet, enemy_bullets)
            continue

        # כדור פגע בשחקן
        if bullet.distance(ship) < 25:

            spawn_visual_effect(ship.xcor(), ship.ycor(), "explosion")
            recycle_bullet(bullet, enemy_bullets)

            if shield_active:
                continue

            show_points(
                ship.xcor(),
                ship.ycor(),
                "-30 HP",
                "red"
            )

            damage(30)

            if game_over or revive_offer_active:
                return

    update_visual_effects()
    screen.update()
    screen.ontimer(game_loop, 20)

# =========================
# התחלת המשחק
# =========================

lobby_title = turtle.Turtle()
lobby_title.hideturtle()
lobby_title.penup()
lobby_title.color("white")

lobby_button = turtle.Turtle()
lobby_button.hideturtle()
lobby_button.penup()
lobby_button.speed(0)

shop_button = turtle.Turtle()
shop_button.hideturtle()
shop_button.penup()
shop_button.speed(0)

switch_player_button = turtle.Turtle()
switch_player_button.hideturtle()
switch_player_button.penup()
switch_player_button.speed(0)

leaderboard_button = turtle.Turtle()
leaderboard_button.hideturtle()
leaderboard_button.penup()
leaderboard_button.speed(0)

leaderboard_ui = turtle.Turtle()
leaderboard_ui.hideturtle()
leaderboard_ui.penup()
leaderboard_ui.speed(0)

lobby_stats = turtle.Turtle()
lobby_stats.hideturtle()
lobby_stats.penup()
lobby_stats.color("white")

game_over_message = turtle.Turtle()
game_over_message.hideturtle()
game_over_message.penup()

exit_button = turtle.Turtle()
exit_button.hideturtle()
exit_button.penup()
exit_button.speed(0)

pause_button = turtle.Turtle()
pause_button.hideturtle()
pause_button.penup()
pause_button.speed(0)

pause_message = turtle.Turtle()
pause_message.hideturtle()
pause_message.penup()
pause_message.color("white")


def clear_game_objects():
    global boss, boss_hits_remaining

    for enemy in enemies[:]:
        recycle_enemy(enemy)

    for bullet_list in (bullets, enemy_bullets, boss_bullets):
        for bullet in bullet_list[:]:
            recycle_bullet(bullet, bullet_list)

    for bonus in bonus_ships[:]:
        recycle_bonus(bonus)

    if boss is not None:
        boss.engine_flame.hideturtle()
        boss.hideturtle()
        boss = None
    boss_hits_remaining = 0
    for particle in visual_particles[:]:
        particle.hideturtle()
        visual_particles.remove(particle)
        visual_particle_pool.append(particle)

    for text in transient_text[:]:
        text.generation += 1
        text.clear()
        text.hideturtle()
        transient_text.remove(text)
        transient_text_pool.append(text)

    notification.clear()
    notification.hideturtle()
    info.clear()
    info.hideturtle()
    meters_ui.clear()
    controls_ui.clear()
    controls_ui.hideturtle()
    game_shop_ui.clear()
    game_shop_ui.hideturtle()
    lobby_shop_ui.clear()
    lobby_shop_ui.hideturtle()
    game_over_message.clear()
    game_over_message.hideturtle()
    exit_button.clear()
    exit_button.hideturtle()
    switch_player_button.clear()
    switch_player_button.hideturtle()
    leaderboard_ui.clear()
    leaderboard_ui.hideturtle()
    leaderboard_button.clear()
    leaderboard_button.hideturtle()
    pause_button.clear()
    pause_button.hideturtle()
    pause_message.clear()
    pause_message.hideturtle()
    shield_effect.hideturtle()


def draw_lobby_button():
    lobby_button.clear()
    lobby_button.goto(0, -35)
    lobby_button.pencolor("white")
    lobby_button.fillcolor("green")
    lobby_button.begin_fill()
    lobby_button.goto(-130, -35)
    lobby_button.goto(-130, 25)
    lobby_button.goto(130, 25)
    lobby_button.goto(130, -35)
    lobby_button.goto(0, -35)
    lobby_button.end_fill()
    lobby_button.goto(0, -17)
    lobby_button.color("black")
    lobby_button.write(
        "START GAME",
        align="center",
        font=("Arial", 24, "bold")
    )
    lobby_button.hideturtle()


def draw_shop_button(label="SHOP"):
    shop_button.clear()
    shop_button.goto(0, -115)
    shop_button.pencolor("white")
    shop_button.fillcolor("orange")
    shop_button.begin_fill()
    shop_button.goto(-130, -115)
    shop_button.goto(-130, -55)
    shop_button.goto(130, -55)
    shop_button.goto(130, -115)
    shop_button.goto(0, -115)
    shop_button.end_fill()
    shop_button.goto(0, -97)
    shop_button.color("black")
    shop_button.write(
        label,
        align="center",
        font=("Arial", 20, "bold")
    )
    shop_button.hideturtle()


def lobby_shop_back_button_bounds():
    right_edge = view_bounds[2] if view_bounds else 500
    top_edge = view_bounds[3] if view_bounds else 350
    right = right_edge - 12
    top = top_edge - 12
    width = 132
    height = 42
    return right - width, top - height, right, top


def draw_lobby_shop_back_button():
    left, bottom, right, top = lobby_shop_back_button_bounds()
    shop_button.clear()
    shop_button.color("white", "#3070a5")
    shop_button.goto(left, bottom)
    shop_button.pendown()
    shop_button.begin_fill()
    shop_button.goto(right, bottom)
    shop_button.goto(right, top)
    shop_button.goto(left, top)
    shop_button.goto(left, bottom)
    shop_button.end_fill()
    shop_button.penup()
    shop_button.goto((left + right) / 2, bottom + 12)
    shop_button.color("white")
    shop_button.write(
        "BACK TO LOBBY",
        align="center",
        font=("Arial", 10, "bold")
    )
    shop_button.hideturtle()


def draw_switch_player_button():
    switch_player_button.clear()
    switch_player_button.goto(0, -195)
    switch_player_button.pencolor("white")
    switch_player_button.fillcolor("darkslateblue")
    switch_player_button.begin_fill()
    switch_player_button.goto(-130, -195)
    switch_player_button.goto(-130, -135)
    switch_player_button.goto(130, -135)
    switch_player_button.goto(130, -195)
    switch_player_button.goto(0, -195)
    switch_player_button.end_fill()
    switch_player_button.goto(0, -177)
    switch_player_button.color("white")
    switch_player_button.write(
        "SWITCH PLAYER",
        align="center",
        font=("Arial", 16, "bold")
    )
    switch_player_button.hideturtle()


def draw_leaderboard_button():
    leaderboard_button.clear()
    leaderboard_button.goto(0, 325)
    leaderboard_button.pencolor("white")
    leaderboard_button.fillcolor("#174a73")
    leaderboard_button.begin_fill()
    leaderboard_button.goto(-145, 325)
    leaderboard_button.goto(-145, 280)
    leaderboard_button.goto(145, 280)
    leaderboard_button.goto(145, 325)
    leaderboard_button.goto(0, 325)
    leaderboard_button.end_fill()
    leaderboard_button.goto(0, 293)
    leaderboard_button.color("white")
    leaderboard_button.write(
        "LEADERBOARD",
        align="center",
        font=("Arial", 16, "bold")
    )
    leaderboard_button.hideturtle()


def draw_leaderboard():
    leaderboard_ui.clear()
    leaderboard_ui.color("#a9c8e8", "#101b2c")
    leaderboard_ui.goto(155, -125)
    leaderboard_ui.pendown()
    leaderboard_ui.begin_fill()
    for _ in range(2):
        leaderboard_ui.forward(335)
        leaderboard_ui.left(90)
        leaderboard_ui.forward(385)
        leaderboard_ui.left(90)
    leaderboard_ui.end_fill()
    leaderboard_ui.penup()

    leaderboard_ui.color("white")
    leaderboard_ui.goto(322, 230)
    leaderboard_ui.write(
        "TOP 10 PLAYERS",
        align="center",
        font=("Arial", 19, "bold")
    )
    leaderboard_ui.goto(175, 198)
    leaderboard_ui.write("RANK", align="left", font=("Arial", 11, "bold"))
    leaderboard_ui.goto(250, 198)
    leaderboard_ui.write("POINTS", align="left", font=("Arial", 11, "bold"))
    leaderboard_ui.goto(470, 198)
    leaderboard_ui.write("PLAYER", align="right", font=("Arial", 11, "bold"))

    entries = leaderboard_entries()
    if not entries:
        leaderboard_ui.goto(322, 160)
        leaderboard_ui.write(
            "No scores yet",
            align="center",
            font=("Arial", 13, "normal")
        )
        return

    for rank, (points, name) in enumerate(entries, start=1):
        row_y = 170 - (rank - 1) * 28
        leaderboard_ui.goto(180, row_y)
        leaderboard_ui.write(
            f"{rank}.",
            align="left",
            font=("Arial", 12, "bold")
        )
        leaderboard_ui.goto(250, row_y)
        leaderboard_ui.write(
            f"{points:,}",
            align="left",
            font=("Arial", 12, "normal")
        )
        leaderboard_ui.goto(470, row_y)
        leaderboard_ui.write(
            name[:24],
            align="right",
            font=("Arial", 12, "normal")
        )
    leaderboard_ui.hideturtle()


def toggle_leaderboard():
    global leaderboard_visible

    leaderboard_visible = not leaderboard_visible
    if leaderboard_visible:
        draw_leaderboard()
    else:
        leaderboard_ui.clear()


def draw_exit_button():
    exit_button.clear()
    exit_button.goto(290, 322)
    exit_button.pencolor("white")
    exit_button.fillcolor("darkred")
    exit_button.begin_fill()
    exit_button.goto(220, 322)
    exit_button.goto(220, 346)
    exit_button.goto(290, 346)
    exit_button.goto(290, 322)
    exit_button.end_fill()
    exit_button.goto(255, 328)
    exit_button.color("white")
    exit_button.write(
        "LOBBY",
        align="center",
        font=("Arial", 12, "bold")
    )
    exit_button.hideturtle()

def draw_pause_button(label="PAUSE"):
    pause_button.clear()
    pause_button.goto(175, 322)
    pause_button.pencolor("white")
    pause_button.fillcolor("darkblue")
    pause_button.begin_fill()
    pause_button.goto(135, 322)
    pause_button.goto(135, 346)
    pause_button.goto(215, 346)
    pause_button.goto(215, 322)
    pause_button.goto(175, 322)
    pause_button.end_fill()
    pause_button.goto(175, 328)
    pause_button.color("white")
    pause_button.write(
        label,
        align="center",
        font=("Arial", 10, "bold")
    )
    pause_button.hideturtle()


def show_pause_message(message):
    pause_message.clear()
    pause_message.goto(0, 20)
    pause_message.write(
        message,
        align="center",
        font=("Arial", 28, "bold")
    )
    pause_message.hideturtle()


def toggle_pause():
    global game_paused, resume_countdown_active, resume_countdown_seconds
    global moving_left, moving_right, moving_up, moving_down

    if not game_started or game_over:
        return

    if game_paused:
        if resume_countdown_active:
            return

        resume_countdown_active = True
        resume_countdown_seconds = 3
        show_pause_message("GET READY: 3")
        screen.ontimer(resume_countdown_tick, 1000)
        return

    game_paused = True
    moving_left = False
    moving_right = False
    moving_up = False
    moving_down = False
    show_pause_message("PAUSED")
    draw_pause_button("RESUME")


def resume_countdown_tick():
    global game_paused, resume_countdown_active, resume_countdown_seconds

    if not resume_countdown_active or not game_started or game_over:
        return

    if resume_countdown_seconds > 1:
        resume_countdown_seconds -= 1
        show_pause_message(f"GET READY: {resume_countdown_seconds}")
        screen.ontimer(resume_countdown_tick, 1000)
        return

    resume_countdown_active = False
    game_paused = False
    pause_message.clear()
    draw_pause_button()


def return_to_lobby():
    global game_started, game_over, game_paused, resume_countdown_active
    global revive_offer_active

    if not game_started:
        show_lobby()
        return

    game_started = False
    game_over = True
    game_paused = False
    revive_offer_active = False
    resume_countdown_active = False

    clear_game_objects()
    show_lobby()


def prompt_for_player():
    while True:
        entered_name = screen.textinput(
            "SPACE WAR",
            "What is your name? (up to 24 characters)"
        )
        if entered_name is None:
            return False

        entered_name = entered_name.strip()
        if not entered_name:
            show_notification("A name is required to continue.", "orange")
            continue
        if len(entered_name) > 24:
            show_notification("Name must be 24 characters or fewer.", "orange")
            continue

        profile = player_profiles.get(entered_name.casefold(), {})
        if not isinstance(profile, dict):
            profile = {}
        has_password = (
            "password_salt" in profile or
            "password_hash" in profile
        )
        if has_password:
            if not authenticate_player(entered_name, profile):
                return False
        elif not create_player_password(entered_name):
            return False

        load_player_profile(entered_name)
        notification.clear()
        return True


def switch_player():
    if sys.platform == "emscripten":
        return
    prompt_for_player()
    show_lobby()


def show_lobby():
    global game_started, game_over, leaderboard_visible, revive_offer_active
    global lobby_shop_visible

    game_started = False
    game_over = True
    revive_offer_active = False
    lobby_shop_visible = False
    leaderboard_visible = False
    set_background(lobby_background)

    clear_game_objects()
    ship.hideturtle()
    ship.goto(0, -290)

    lobby_title.clear()
    lobby_stats.clear()
    shop_button.clear()
    lobby_title.goto(0, 155)
    lobby_title.write(
        "SPACE WAR",
        align="center",
        font=("Arial", 42, "bold")
    )
    lobby_title.hideturtle()

    lobby_stats.goto(0, 50)
    lobby_stats.write(
        f"Player: {current_player_name or 'No player selected'}"
        f"\nLast Score: {last_score}\nHigh Score: {high_score}",
        align="center",
        font=("Arial", 18, "bold")
    )
    lobby_stats.hideturtle()

    draw_coin_badge()
    draw_lobby_button()
    draw_shop_button()
    if sys.platform != "emscripten":
        draw_switch_player_button()
    draw_leaderboard_button()
    screen.onclick(lobby_click)
    screen.listen()
    screen.getcanvas().focus_force()
    screen.update()


def start_game():
    global game_started, game_over, hp, ammo, power_shots
    global shield_charges, triple_charges, triple_active, shield_active
    global coin_multiplier_active, coin_multiplier_token
    global score, level, enemy_kills, total_kills
    global moving_left, moving_right, moving_up, moving_down
    global game_paused, resume_countdown_active
    global revive_offer_active, revive_immunity_active, revive_immunity_token
    global lobby_shop_visible
    global boss_hits_total
    global boss_special_damage
    global boss_movement_speed
    global boss_phase_three_minions
    if game_started:
        return
    if current_player_name is None:
        show_notification("Choose a player before starting.", "orange")
        return

    notification.clear()
    game_started = True
    game_over = False
    game_paused = False
    revive_offer_active = False
    revive_immunity_active = False
    revive_immunity_token += 1
    lobby_shop_visible = False
    resume_countdown_active = False
    set_background(game_background)
    hp = 1000
    ammo = 20
    activate_next_run_shop_items()
    triple_active = False
    shield_active = False
    coin_multiplier_active = False
    coin_multiplier_token += 1
    score = 0
    level = 1
    enemy_kills = 0
    total_kills = 0
    boss_hits_total = 20
    boss_special_damage = 50
    boss_movement_speed = 3.0
    boss_phase_three_minions = 20
    moving_left = False
    moving_right = False
    moving_up = False
    moving_down = False
    lobby_title.clear()
    lobby_title.hideturtle()
    lobby_stats.clear()
    lobby_stats.hideturtle()
    lobby_button.clear()
    lobby_button.hideturtle()
    shop_button.clear()
    shop_button.hideturtle()
    switch_player_button.clear()
    switch_player_button.hideturtle()
    leaderboard_button.clear()
    leaderboard_button.hideturtle()
    leaderboard_ui.clear()
    leaderboard_ui.hideturtle()
    ship.showturtle()
    draw_controls()
    update_info()
    update_ammo()
    draw_exit_button()
    draw_pause_button()
    setup_game_controls()
    screen.onclick(game_click)
    enemy_spawner()
    enemy_shoot()
    screen.ontimer(ammo_regeneration, 3500)
    create_bonus_ship()
    game_loop()


def show_shop():
    global lobby_shop_page, lobby_shop_visible

    lobby_title.clear()
    lobby_stats.clear()
    lobby_button.clear()
    switch_player_button.clear()
    leaderboard_button.clear()
    leaderboard_ui.clear()
    lobby_button.hideturtle()
    lobby_title.hideturtle()
    lobby_shop_page = 0
    lobby_shop_visible = True
    draw_lobby_shop_carousel()
    draw_coin_badge()
    draw_lobby_shop_back_button()
    screen.onclick(shop_click)
    screen.update()


def lobby_click(x, y):
    if -145 <= x <= 145 and 280 <= y <= 325:
        toggle_leaderboard()
    elif -130 <= x <= 130 and -35 <= y <= 25:
        start_game()
    elif -130 <= x <= 130 and -115 <= y <= -55:
        show_shop()
    elif (
        sys.platform != "emscripten" and
        -130 <= x <= 130 and
        -195 <= y <= -135
    ):
        switch_player()


def shop_click(x, y):
    if handle_lobby_shop_click(x, y):
        return
    left, bottom, right, top = lobby_shop_back_button_bounds()
    if left <= x <= right and bottom <= y <= top:
        show_lobby()


def game_click(x, y):
    if 135 <= x <= 215 and 322 <= y <= 346:
        toggle_pause()
        return
    if 220 <= x <= 290 and 322 <= y <= 346:
        return_to_lobby()
        return
    if handle_game_shop_click(x, y):
        return
    shoot(x, y)


def restore_or_select_player():
    if sys.platform == "emscripten":
        web_name = globals().get("web_player_name")
        if not isinstance(web_name, str) or not web_name.strip():
            web_name = "Web Player"
        web_name = web_name.strip()[:24]
        try:
            saved_profile = json.loads(globals().get("web_player_profile") or "{}")
        except (TypeError, ValueError):
            saved_profile = {}
        if isinstance(saved_profile, dict):
            player_profiles[web_name.casefold()] = {**saved_profile, "name": web_name}
        load_player_profile(web_name)
        return

    saved_name = load_last_player_name()
    if saved_name is None and len(player_profiles) == 1:
        profile = next(iter(player_profiles.values()))
        if isinstance(profile, dict):
            saved_name = profile.get("name")
            if not isinstance(saved_name, str) or len(saved_name) > 24:
                saved_name = None

    if saved_name is not None:
        load_player_profile(saved_name)
    else:
        prompt_for_player()


restore_or_select_player()
show_lobby()
screen.mainloop()