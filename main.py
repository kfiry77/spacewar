import turtle
import random
import math
import os
import shutil
import tempfile
import atexit
import sys
from PIL import Image

# =========================
# הגדרות המשחק
# =========================

screen = turtle.Screen()
screen.title("SPACE WAR! 🚀")
screen.bgcolor("black")
screen.setup(600, 700)
screen.tracer(0)
screen.mode("world")

window = screen.getcanvas().winfo_toplevel()
window.resizable(True, True)
window.minsize(480, 560)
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


def resize_game_view(width, height):
    global view_bounds, view_scale

    scale = min(width / 600, height / 700)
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
    red_steps = level // 10
    tint_strength = min(0.75, red_steps * 0.1)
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
hp = 1000
ammo = 30
power_shots = 0
shield_charges = 0
triple_charges = 0
triple_active = False
shield_active = False
score = 0
level = 1
game_over = False
game_started = False
game_paused = False
resume_countdown_active = False
resume_countdown_seconds = 0
high_score = 0
last_score = 0

high_score_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "high_score.txt")


if sys.platform == "emscripten":
    from js import localStorage

    stored_high_score = localStorage.getItem("spacewar.high-score")
    try:
        high_score = max(0, int(str(stored_high_score or "0")))
    except ValueError:
        high_score = 0
else:
    try:
        with open(high_score_file, "r", encoding="utf-8") as file:
            high_score = max(0, int(file.read().strip()))
    except (FileNotFoundError, ValueError):
        high_score = 0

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
boss_phase_three_minions = 20
bullets = []
enemy_bullets = []
boss_bullets = []
bullet_pool = []
bonus_ships = []
transient_text = []
visual_particles = []
visual_particle_pool = []
max_visual_particles = 80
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
info.goto(0, 280)

def update_info():
    info.clear()
    info.hideturtle()
    info.write(f"HP: {hp}   SCORE: {score}   LEVEL: {level}",
        align="center", font=("Times New Roman (Headings)", 18, "bold"))

update_info()
notification = turtle.Turtle()
notification.hideturtle()
notification.color("white")
notification.penup()
notification.goto(0, 200)
info.hideturtle()

boss_health_ui = turtle.Turtle()
boss_health_ui.hideturtle()
boss_health_ui.color("red")
boss_health_ui.penup()


def update_boss_health():
    boss_health_ui.clear()
    if boss is None:
        return

    boss_health_ui.goto(0, 235)
    boss_health_ui.write(
        f"BOSS PHASE {boss.phase}: {boss_hits_remaining}/{boss_hits_total}",
        align="center",
        font=("Arial", 16, "bold")
    )


def show_notification(message, color):
    notification.clear()
    notification.color(color)
    notification.hideturtle()
    notification.write(
        message,
        align="center",
        font=("Arial", 15, "bold")
    )
def check_level_up():
    global level, ammo
    global power_shots, shield_charges, triple_charges

    new_level = score // 1750 + 1

    if new_level <= level:
        return

    old_level = level
    level = new_level

    if old_level // 10 != new_level // 10:
        set_game_background_for_level()
        start_boss_fight()

    ammo += 20 * (new_level - old_level)

    messages = []

    # Power Shot בכל 3 רמות
    new_power = new_level // 6 - old_level // 6

    if new_power > 0:
        power_shots += new_power
        messages.append("POWER SHOT READY!")

    # מגן ופי 3 בכל 2 רמות
    new_gadgets = new_level // 4 - old_level // 4

    if new_gadgets > 0:
        shield_charges += new_gadgets
        triple_charges += new_gadgets
        messages.append("SHIELD + TRIPLE READY!")

    if messages:
        show_notification(" + ".join(messages), "blue")
    else:
        show_notification("LEVEL UP!", "white")

    update_info()
    update_ammo()

def show_points(x, y, message, color):
    text = turtle.Turtle()
    text.hideturtle()
    text.penup()
    text.color(color)
    text.goto(x, y)
    text.write(
        message,
        align="center",
        font=("Arial", 14, "bold")
    )
    transient_text.append(text)

    def clear_points_text():
        text.clear()
        text.hideturtle()
        if text in transient_text:
            transient_text.remove(text)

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
        set_sprite(bullet, shape)
        bullet.shapesize(1, 1)
        bullet.showturtle()
        return bullet

    bullet = turtle.Turtle()
    set_sprite(bullet, shape)
    bullet.penup()
    bullet.speed(0)
    return bullet


def recycle_bullet(bullet, source_list):
    bullet.hideturtle()
    source_list.remove(bullet)
    bullet_pool.append(bullet)


def spawn_visual_effect(x, y, effect_type):
    particle_count = 1 if effect_type == "smoke" else 6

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
    for particle in visual_particles[:]:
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
            visual_particles.remove(particle)
            visual_particle_pool.append(particle)
    
ammo_ui = turtle.Turtle()
ammo_ui.hideturtle()
ammo_ui.speed(0)
ammo_ui.penup()

def update_ammo():
    ammo_ui.clear()
    ammo_ui.goto(-280, 180)
    ammo_ui.hideturtle()
    ammo_ui.color("yellow")

    ammo_ui.write(
        f"AMMO (SPACE): {ammo}\n"
        f"POWER (K): {power_shots}\n"
        f"SHIELD (J): {shield_charges}\n"
        f"TRIPLE (H): {triple_charges}",
        align="left",
        font=("Arial", 15, "bold")
    )

update_ammo()
ammo_ui.hideturtle()
def ammo_regeneration():
    global ammo

    if game_over:
        return

    if game_paused:
        screen.ontimer(ammo_regeneration, 1000)
        return

    ammo = min(1000, ammo + 2)
    update_ammo()

    screen.ontimer(ammo_regeneration, 3000)
    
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
    if game_over or (not from_boss and (boss is not None or level % 10 == 0)):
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
    global boss, boss_hits_remaining, boss_hits_total, boss_special_damage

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
    boss.special_damage = boss_special_damage
    boss_hits_total = (boss_hits_total * 3 + 1) // 2
    boss_hits_remaining = boss_hits_total
    boss_special_damage = (boss_special_damage * 3 + 1) // 2

    update_boss_health()
    show_notification("BOSS FIGHT!", "orangered")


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
    global boss, boss_hits_remaining, score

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
    boss_health_ui.clear()
    score += 3000
    show_notification("BOSS DEFEATED! +3000", "yellow")
    check_level_up()
    update_info()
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
    border.hideturtle()

    for i in range(1, 11):
        angle = math.radians(i * 36)
        radius = outer_radius if i % 2 == 0 else inner_radius
        border.goto(
            cx + radius * math.sin(angle),
            cy + radius * math.cos(angle)
        )

    border.penup()


def create_bonus_ship():
    if game_over:
        return

    if game_paused:
        screen.ontimer(create_bonus_ship, 1000)
        return

    x = random.randint(-250, 250)
    y = 340
    engine_flame = create_engine_flame(x, y)

    bonus = turtle.Turtle()
    bonus.shapesize(0.75, 0.75)
    bonus.penup()
    bonus.goto(x, y)
    bonus.engine_flame = engine_flame

    bonus.bonus_type = random.choice(["hp", "ammo", "score"])

    if bonus.bonus_type == "hp":
        set_sprite(bonus, enemy_sprite_paths["cyan"])
    elif bonus.bonus_type == "ammo":
        set_sprite(bonus, enemy_sprite_paths["yellow"])
    else:
        set_sprite(bonus, enemy_sprite_paths["magenta"])

    bonus.star_border = turtle.Turtle()
    bonus.star_border.hideturtle()
    bonus.star_border.penup()
    bonus.star_border.speed(0)
    bonus.star_border.color("yellow")
    bonus.star_border.pensize(2)

    bonus.star_border.goto(bonus.xcor(), bonus.ycor())
    draw_bonus_star_border(bonus)

    bonus_ships.append(bonus)

    # הופעה נוספת בעוד 8-15 שניות
    screen.ontimer(create_bonus_ship, random.randint(8000, 15000))


def collect_bonus(bonus):
    global hp, ammo, score, level
    global power_shots, shield_charges, triple_charges

    if bonus.bonus_type == "hp":
        hp += 210
        message = "+210 HP"
        color = "lightblue"

    elif bonus.bonus_type == "ammo":
        ammo += 25
        message = "+25 AMMO"
        color = "yellow"

    else:
        points = 250

        if triple_active:
            points *= 3

        score += points
        message = f"+{points} SCORE"
        color = "pink"
        check_level_up()
        update_info()

    show_points(
        bonus.xcor(),
        bonus.ycor(),
        message,
        color
    )

    spawn_visual_effect(bonus.xcor(), bonus.ycor(), "explosion")
    bonus.engine_flame.hideturtle()
    bonus.hideturtle()
    bonus.star_border.clear()
    bonus.star_border.hideturtle()
    bonus_ships.remove(bonus)

    # בדיקת עליית רמה
def check_level_up2():
    global level, ammo
    global power_shots, shield_charges, triple_charges

    new_level = score // 1750 + 1

    if new_level <= level:
        return

    old_level = level
    level = new_level

    ammo += 20 * (new_level - old_level)

    messages = []

    new_power = new_level // 6 - old_level // 6
    if new_power > 0:
        power_shots += new_power
        messages.append("POWER SHOT READY!")

    new_gadgets = new_level // 4 - old_level // 4
    if new_gadgets > 0:
        shield_charges += new_gadgets
        triple_charges += new_gadgets
        messages.append("SHIELD + TRIPLE READY!")

    if messages:
        show_notification(" + ".join(messages), "blue")
    else:
        show_notification("LEVEL UP!", "white")

    update_info()
    update_ammo()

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
    
def power_shot():
    global power_shots

    if not game_started or game_over or game_paused:
        return

    if power_shots <= 0:
        show_notification("NO POWER SHOTS!", "red")
        return

    power_shots -= 1

    screen_width = 600

    for i in range(50):
        bullet = acquire_bullet(player_laser_sprite)

        offset = -screen_width / 2 + 10 + i * ((screen_width - 20) / 49)

        bullet.goto(offset, ship.ycor() + 20)
        bullet.dx = 0
        bullet.dy = 12
        bullets.append(bullet)

    spawn_visual_effect(ship.xcor(), ship.ycor() + 18, "smoke")
    show_notification("POWER SHOT!", "yellow")
    update_info()


def activate_shield():
    global shield_active, shield_charges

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

    screen.ontimer(deactivate_shield, 15000)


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

    if game_over:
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
    global game_over, game_started, game_paused, resume_countdown_active
    global last_score, high_score

    if game_over:
        return

    game_over = True
    game_started = False
    game_paused = False
    resume_countdown_active = False
    last_score = score

    if last_score > high_score:
        high_score = last_score
        if sys.platform == "emscripten":
            from js import localStorage

            localStorage.setItem("spacewar.high-score", str(high_score))
        else:
            try:
                with open(high_score_file, "w", encoding="utf-8") as file:
                    file.write(str(high_score))
            except OSError:
                pass

    ship.hideturtle()
    clear_game_objects()
    info.hideturtle()
    ammo_ui.hideturtle()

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

    if level % 10 == 0 and boss is None:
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
    global score, level, ammo, power_shots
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
            show_points(enemy.xcor(), enemy.ycor(), "-30 HP", "red")
            recycle_enemy(enemy)
            damage(30)

            if game_over:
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

            if game_over:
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
                show_points(
                    enemy.xcor(),
                    enemy.ycor(),
                    f"+{points}",
                    "pink" if triple_active else "lime"
                )

                check_level_up()
                update_info()

                break

    if boss is not None:
        update_engine_flame(boss)
        update_boss_attack()

        if boss.distance(ship) < 55 and game_frame_count >= boss.next_contact_frame:
            spawn_visual_effect(ship.xcor(), ship.ycor(), "explosion")
            show_points(ship.xcor(), ship.ycor(), "-30 HP", "red")
            damage(30)
            boss.next_contact_frame = game_frame_count + 50

            if game_over:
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

            if game_over:
                return

    # תנועת חלליות הבונוס
    for bonus in bonus_ships[:]:

        bonus.sety(bonus.ycor() - 3)
        update_engine_flame(bonus)
        draw_bonus_star_border(bonus)

        # חללית הבונוס יצאה מהמסך
        if bonus.ycor() < -340:
            bonus.engine_flame.hideturtle()
            bonus.hideturtle()
            bonus.star_border.clear()
            bonus.star_border.hideturtle()
            bonus_ships.remove(bonus)
            continue

        # בדיקת פגיעה באמצעות כדור
        for bullet in bullets[:]:

            if bonus.distance(bullet) < 25:

                recycle_bullet(bullet, bullets)

                collect_bonus(bonus)
                break


                # חישוב רמה
                new_level = score // 1750 + 1

                if new_level > level:
                    old_level = level
                    level = new_level

                    ammo += 20 * (new_level - old_level)

                    # Power Shot בכל 3 רמות
                    if new_level // 6 > old_level // 6:
                        power_shots += 1

                    # מגן ופי 3 בכל 2 רמות
                    if new_level // 5 > old_level // 5:
                        shield_charges += 1
                        triple_charges += 1
                        show_notification(
                            "NEW SHIELD + TRIPLE SCORE!",
                            "blue"
                        )

                    update_info()
                    update_ammo()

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

            if game_over:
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

    for bonus in bonus_ships:
        bonus.engine_flame.hideturtle()
        bonus.hideturtle()
        bonus.star_border.clear()
        bonus.star_border.hideturtle()
    bonus_ships.clear()

    if boss is not None:
        boss.engine_flame.hideturtle()
        boss.hideturtle()
        boss = None
    boss_hits_remaining = 0
    boss_health_ui.clear()

    for particle in visual_particles[:]:
        particle.hideturtle()
        visual_particles.remove(particle)
        visual_particle_pool.append(particle)

    for text in transient_text[:]:
        text.clear()
        text.hideturtle()
        transient_text.remove(text)

    notification.clear()
    notification.hideturtle()
    info.clear()
    info.hideturtle()
    ammo_ui.clear()
    ammo_ui.hideturtle()
    game_over_message.clear()
    game_over_message.hideturtle()
    exit_button.clear()
    exit_button.hideturtle()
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

    if not game_started:
        show_lobby()
        return

    game_started = False
    game_over = True
    game_paused = False
    resume_countdown_active = False

    clear_game_objects()
    show_lobby()


def show_lobby():
    global game_started, game_over

    game_started = False
    game_over = True
    set_background(lobby_background)

    clear_game_objects()
    ship.hideturtle()
    ship.goto(0, -290)

    lobby_title.clear()
    lobby_stats.clear()
    lobby_title.goto(0, 155)
    lobby_title.write(
        "SPACE WAR",
        align="center",
        font=("Arial", 42, "bold")
    )
    lobby_title.hideturtle()

    lobby_stats.goto(0, 75)
    lobby_stats.write(
        f"Last Score: {last_score}\nHigh Score: {high_score}",
        align="center",
        font=("Arial", 18, "bold")
    )
    lobby_stats.hideturtle()

    draw_lobby_button()
    screen.onclick(lobby_click)
    screen.listen()
    screen.getcanvas().focus_force()
    screen.update()


def start_game():
    global game_started, game_over, hp, ammo, power_shots
    global shield_charges, triple_charges, triple_active, shield_active
    global score, level, moving_left, moving_right, moving_up, moving_down
    global game_paused, resume_countdown_active
    global boss_hits_total
    global boss_special_damage
    global boss_phase_three_minions
    if game_started:
        return
    game_started = True
    game_over = False
    game_paused = False
    resume_countdown_active = False
    set_background(game_background)
    hp = 1000
    ammo = 30
    power_shots = 0
    shield_charges = 0
    triple_charges = 0
    triple_active = False
    shield_active = False
    score = 0
    level = 1
    boss_hits_total = 20
    boss_special_damage = 50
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
    ship.showturtle()
    update_info()
    update_ammo()
    draw_exit_button()
    draw_pause_button()
    setup_game_controls()
    screen.onclick(game_click)
    enemy_spawner()
    enemy_shoot()
    ammo_regeneration()
    create_bonus_ship()
    game_loop()
def lobby_click(x, y):
    if -130 <= x <= 130 and -35 <= y <= 25:
        start_game()
def game_click(x, y):
    if 135 <= x <= 215 and 322 <= y <= 346:
        toggle_pause()
        return
    if 220 <= x <= 290 and 322 <= y <= 346:
        return_to_lobby()
        return
    shoot(x, y)
show_lobby()
screen.mainloop()