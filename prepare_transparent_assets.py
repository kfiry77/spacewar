from PIL import Image
from pathlib import Path

project_dir = Path(__file__).resolve().parent
base = project_dir / "assets"

def remove_white_background(image):
    image = image.convert("RGBA")
    pixels = image.load()
    tolerance = 18
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, _ = pixels[x, y]
            if r >= 255 - tolerance and g >= 255 - tolerance and b >= 255 - tolerance:
                pixels[x, y] = (255, 255, 255, 0)

    bbox = image.getbbox()
    if bbox:
        image = image.crop(bbox)
    return image


def fit_sprite(source, target_size):
    source.thumbnail(target_size, Image.LANCZOS)
    canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
    left = (target_size[0] - source.width) // 2
    top = (target_size[1] - source.height) // 2
    canvas.alpha_composite(source, (left, top))
    return canvas


def tint(image, target_rgb):
    tinted = image.copy()
    pixels = tinted.load()
    tr, tg, tb = target_rgb

    for y in range(tinted.height):
        for x in range(tinted.width):
            r, g, b, a = pixels[x, y]
            if a == 0:
                continue

            # Recolor only the original red ship body; keep blue cockpit pixels.
            if r > g * 1.4 and r > b * 1.4:
                brightness = max(r, g, b) / 255
                pixels[x, y] = (
                    min(255, int(tr * brightness)),
                    min(255, int(tg * brightness)),
                    min(255, int(tb * brightness)),
                    a,
                )

    return tinted


def recolor_all(image, target_rgb):
    recolored = image.copy()
    pixels = recolored.load()
    tr, tg, tb = target_rgb

    for y in range(recolored.height):
        for x in range(recolored.width):
            r, g, b, a = pixels[x, y]
            if a:
                brightness = max(r, g, b) / 255
                pixels[x, y] = (
                    min(255, int(tr * brightness)),
                    min(255, int(tg * brightness)),
                    min(255, int(tb * brightness)),
                    a,
                )

    return recolored


def save_transparent_gif(image, path):
    flattened = Image.new("RGB", image.size, "white")
    flattened.paste(image, mask=image.getchannel("A"))

    palette_image = flattened.convert("P", palette=Image.ADAPTIVE, colors=255)
    transparent_index = 255
    palette = palette_image.getpalette()
    palette[765:768] = [255, 255, 255]
    palette_image.putpalette(palette)

    alpha = image.getchannel("A")
    for y in range(image.height):
        for x in range(image.width):
            if alpha.getpixel((x, y)) == 0:
                palette_image.putpixel((x, y), transparent_index)

    palette_image.save(path, transparency=transparent_index, disposal=2)


ship = fit_sprite(remove_white_background(Image.open(base / "ship.jpg")), (30, 30))
save_transparent_gif(ship, base / "ship.gif")

enemy_source = remove_white_background(Image.open(base / "enemy-ship.jpg"))
enemy_source = fit_sprite(enemy_source, (20, 20))
enemy_source = enemy_source.transpose(Image.FLIP_TOP_BOTTOM)

enemy_colors = {
    "red": (255, 70, 70),
    "orange": (255, 165, 40),
    "magenta": (255, 80, 220),
    "cyan": (70, 220, 255),
    "lime": (120, 255, 80),
    "yellow": (255, 220, 40),
}

for color_name, rgb in enemy_colors.items():
    save_transparent_gif(tint(enemy_source, rgb), base / f"enemy-{color_name}.gif")

laser_source = remove_white_background(Image.open(base / "laser.jpg"))
player_laser = fit_sprite(laser_source, (12, 12))
player_laser = recolor_all(player_laser, (255, 40, 40))
save_transparent_gif(player_laser, base / "laser-red.gif")

enemy_laser = fit_sprite(laser_source, (14, 14))
enemy_laser = recolor_all(enemy_laser, (255, 220, 40))
save_transparent_gif(enemy_laser, base / "laser-yellow.gif")

solid_laser_red = recolor_all(laser_source, (255, 0, 0))
solid_laser_yellow = recolor_all(laser_source, (255, 255, 0))
save_transparent_gif(fit_sprite(solid_laser_red, (12, 12)), base / "laser-red-solid.gif")
save_transparent_gif(fit_sprite(solid_laser_yellow, (14, 14)), base / "laser-yellow-solid.gif")

print("Created transparent, colored, and flipped sprites")
