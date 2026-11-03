import math
import os
import textwrap
from typing import List, Optional, Tuple, Union
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1280
HEIGHT = 720

# Color Palettes
SAVANNA_SUNSET = ["#2C1338", "#632759", "#A63D40", "#DE6B48", "#F4A261", "#E9C46A"]
EARTH_GREEN = "#2D6A4F"
AFRICA_GOLD = "#F39C12"
TERRACOTTA = "#D35400"
DEEP_SKY = "#3A86FF"
NIGHT_NAVY = "#0B132B"


def load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    """
    Loads system font on Windows or Linux, with robust fallback to default.
    """
    candidates = []
    if bold:
        candidates.extend([
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ])
    candidates.extend([
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ])

    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue

    return ImageFont.load_default()


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font: ImageFont.ImageFont,
    fill: str,
    width: int = WIDTH,
):
    """
    Draws text horizontally centered at y.
    """
    try:
        box = draw.textbbox((0, 0), text, font=font)
        text_width = box[2] - box[0]
        x = (width - text_width) // 2
    except Exception:
        x = max(20, (width - len(text) * 12) // 2)
    draw.text((x, y), text, font=font, fill=fill)


def draw_cloud(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0):
    """
    Draws a fluffy cartoon cloud with subtle ambient underside shading.
    """
    cloud_shade = "#E2E8F0"
    cloud_white = "#FFFFFF"
    r = int(28 * scale)
    w = int(120 * scale)
    h = int(60 * scale)
    # Underside shadow puff
    draw.ellipse((x, y + r // 2 + 4, x + w, y + h + 4), fill=cloud_shade)
    # Main white cloud puffs
    draw.ellipse((x, y + r // 2, x + w, y + h), fill=cloud_white)
    draw.ellipse((x + int(20 * scale), y, x + int(70 * scale), y + int(50 * scale)), fill=cloud_white)
    draw.ellipse((x + int(55 * scale), y - int(10 * scale), x + int(105 * scale), y + int(50 * scale)), fill=cloud_white)


def draw_animated_bird(draw: ImageDraw.ImageDraw, x: int, y: int, t: float = 0.0, size: int = 15):
    """
    Draws a silhouetted flying bird with an animated flapping wing cycle.
    """
    wing_flap = math.sin(t * 12 + x * 0.1) * 7
    draw.line((x - size, y - int(wing_flap), x, y), fill="#1E293B", width=3)
    draw.line((x, y, x + size, y - int(wing_flap)), fill="#1E293B", width=3)


def draw_bird_silhouette(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 15):
    """
    Draws a silhouetted bird flying in the distance.
    """
    draw_animated_bird(draw, x, y, t=0.0, size=size)


def draw_sun_with_rays(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 48, t: float = 0.0, radius: int = None):
    """
    Draws a vibrant, sunny cartoon sun with rotating and pulsing golden rays.
    """
    if radius is not None:
        r = radius
    # Outer corona glow
    draw.ellipse((cx - r - 16, cy - r - 16, cx + r + 16, cy + r + 16), fill="#FEF08A")

    # Rotating cartoon sun rays (8 rays)
    num_rays = 8
    rot_angle = t * 0.6
    for i in range(num_rays):
        angle = rot_angle + i * (2 * math.pi / num_rays)
        pulse = 10 + 6 * math.sin(t * 5 + i)
        ray_x1 = cx + int((r + 2) * math.cos(angle - 0.16))
        ray_y1 = cy + int((r + 2) * math.sin(angle - 0.16))
        ray_x2 = cx + int((r + 2) * math.cos(angle + 0.16))
        ray_y2 = cy + int((r + 2) * math.sin(angle + 0.16))
        tip_x = cx + int((r + pulse + 18) * math.cos(angle))
        tip_y = cy + int((r + pulse + 18) * math.sin(angle))
        draw.polygon([(ray_x1, ray_y1), (tip_x, tip_y), (ray_x2, ray_y2)], fill="#F59E0B")

    # Main sun body with bold cartoon outline
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#FBBF24", outline="#D97706", width=4)
    draw.ellipse((cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8), fill="#FEF08A")


def draw_cartoon_shadow(draw: ImageDraw.ImageDraw, x: int, ground_y: int, w: int = 120, h: int = 22, squash: float = 1.0, width: int = None, height: int = None, squash_factor: float = None):
    """
    Renders a soft cartoon contact shadow directly underneath the character on the ground.
    Squashes and expands on ground contact, shrinks when jumping.
    """
    if width is not None:
        w = width
    if height is not None:
        h = height
    if squash_factor is not None:
        squash = squash_factor
    sw = max(40, int(w * squash))
    sh = max(8, int(h / max(0.6, squash)))
    draw.ellipse((x - sw // 2, ground_y - sh // 2, x + sw // 2, ground_y + sh // 2), fill="#1E293B")
    draw.ellipse((x - sw // 2 + 8, ground_y - sh // 2 + 2, x + sw // 2 - 8, ground_y + sh // 2 - 2), fill="#0F172A")


def draw_cartoon_eyes(
    draw: ImageDraw.ImageDraw,
    x_left: int,
    x_right: int = None,
    y: int = None,
    y_left: int = None,
    y_right: int = None,
    w: int = 18,
    h: int = 24,
    is_blinking: bool = None,
    action: str = "talk",
    t: float = 0.0,
    is_female: bool = False,
    eye_scale: float = 1.0,
    iris_color: str = "#4E342E",
):
    """
    Renders high-polish Disney/anime-grade cartoon eyes with double sparkle catchlights,
    rich colored irises, fluttery lashes, and expressive animated eyebrows.
    """
    if y is not None:
        y_left = y
        y_right = y
    elif y_left is None:
        y_left = y_right = 0
    if x_right is None:
        x_right = x_left

    w = int(w * eye_scale)
    h = int(h * eye_scale)

    if is_blinking is None:
        is_blinking = (t % 3.5) < 0.16

    # 1. Animated Cartoon Eyebrows
    brow_lift = int(4 * math.sin(t * 6)) if action == "talk" else 0
    if action in ["wave", "dance"]:
        brow_lift = 6
    elif action == "think":
        brow_l_y = y_left - h // 2 - 12 - 5
        brow_r_y = y_right - h // 2 - 12 + 3
        draw.arc((x_left - w // 2 - 2, brow_l_y, x_left + w // 2 + 2, brow_l_y + 12), start=180, end=360, fill="#1E1510", width=4)
        draw.line((x_right - w // 2, brow_r_y + 4, x_right + w // 2, brow_r_y - 2), fill="#1E1510", width=4)
    else:
        for ex, ey in [(x_left, y_left), (x_right, y_right)]:
            by = ey - h // 2 - 10 - brow_lift
            draw.arc((ex - w // 2 - 2, by, ex + w // 2 + 2, by + 12), start=180, end=360, fill="#1E1510", width=4)

    # 2. Left and Right Eye
    for ex, ey in [(x_left, y_left), (x_right, y_right)]:
        if is_blinking:
            draw.arc((ex - w // 2 - 2, ey - 3, ex + w // 2 + 2, ey + 9), start=0, end=180, fill="#1E1510", width=4)
            if is_female:
                draw.line((ex + w // 2 - 1, ey + 3, ex + w // 2 + 6, ey - 4), fill="#1E1510", width=3)
                draw.line((ex + w // 2 + 1, ey + 4, ex + w // 2 + 7, ey + 1), fill="#1E1510", width=3)
        else:
            # White sclera with dark cel inking
            draw.ellipse((ex - w // 2, ey - h // 2, ex + w // 2, ey + h // 2), fill="#FFFFFF", outline="#1E1510", width=3)
            if is_female:
                draw.line((ex + w // 2 - 2, ey - h // 2 + 2, ex + w // 2 + 7, ey - h // 2 - 5), fill="#1E1510", width=3)
                draw.line((ex + w // 2 + 1, ey - h // 2 + 6, ex + w // 2 + 8, ey - h // 2 + 2), fill="#1E1510", width=3)
            # Rich Iris
            iris_r = int(min(w, h) * 0.44)
            draw.ellipse((ex - iris_r, ey - iris_r, ex + iris_r, ey + iris_r), fill=iris_color)
            # Deep pupil
            pupil_r = int(iris_r * 0.65)
            draw.ellipse((ex - pupil_r, ey - pupil_r, ex + pupil_r, ey + pupil_r), fill="#0F0A08")
            # DOUBLE SPECULAR CARTOON CATCHLIGHTS
            c1 = max(2, int(iris_r * 0.45))
            draw.ellipse((ex - iris_r + 2, ey - iris_r + 2, ex - iris_r + 2 + c1, ey - iris_r + 2 + c1), fill="#FFFFFF")
            c2 = max(1, int(c1 * 0.5))
            draw.ellipse((ex + 2, ey + 2, ex + 2 + c2, ey + 2 + c2), fill="#FFFFFF")


def draw_cartoon_mouth(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int = 30,
    h: int = 15,
    action: str = "talk",
    t: float = 0.0,
    mouth_scale: float = 1.0,
):
    """
    Renders an animated cartoon mouth with teeth, tongue, and smiling cheek dimples.
    """
    w = int(w * mouth_scale)
    h = int(h * mouth_scale)
    if action == "talk":
        mouth_cycle = abs(math.sin(t * 12))
        open_h = int(10 + mouth_cycle * 18 * mouth_scale)
        draw.ellipse((x - w // 2, y, x + w // 2, y + open_h), fill="#4A0E17", outline="#1E1510", width=3)
        teeth_h = min(6, open_h // 3)
        draw.chord((x - w // 2 + 4, y + 2, x + w // 2 - 4, y + 2 + teeth_h * 2), start=0, end=180, fill="#FFFFFF")
        tongue_h = min(8, open_h // 2)
        draw.ellipse((x - w // 4, y + open_h - tongue_h, x + w // 4, y + open_h + 2), fill="#FF8A80")
    else:
        draw.arc((x - w // 2, y - 4, x + w // 2, y + h), start=0, end=180, fill="#1E1510", width=4)
        draw.arc((x - w // 2 - 4, y + 1, x - w // 2 + 2, y + 7), start=90, end=270, fill="#1E1510", width=3)
        draw.arc((x + w // 2 - 2, y + 1, x + w // 2 + 4, y + 7), start=270, end=90, fill="#1E1510", width=3)


def draw_cartoon_cheeks(
    draw: ImageDraw.ImageDraw,
    x_left: int,
    x_right: int,
    y: int = None,
    y_left: int = None,
    y_right: int = None,
    r: int = 8,
    radius: int = None,
):
    """
    Draws soft peachy-coral blush circles on cheeks for warmth and cute cartoon charm.
    """
    if radius is not None:
        r = radius
    if y is not None:
        y_left = y
        y_right = y
    elif y_left is None:
        y_left = y_right = 0
    for cx, cy in [(x_left, y_left), (x_right, y_right)]:
        draw.ellipse((cx - r, cy - r // 2, cx + r, cy + r // 2), fill="#F87171")


def draw_cartoon_fx(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders dynamic cartoon visual effects (music notes, dust puffs, lightbulb, gleams).
    """
    if action == "dance":
        note_colors = ["#F59E0B", "#EC4899", "#10B981", "#3B82F6"]
        for i, col in enumerate(note_colors):
            phase = (t * 2.5 + i * 1.1) % 3.0
            ny = int(y + 20 - phase * 65)
            nx = int(x + ((-1) ** i) * (50 + i * 18) + math.sin(t * 6 + i) * 12)
            font_note = load_font(26, bold=True)
            note_sym = "♪" if i % 2 == 0 else "♫"
            draw.text((nx, ny), note_sym, font=font_note, fill=col)

    elif action == "think":
        bubble_y1 = y - 60
        draw.ellipse((x + 55, bubble_y1, x + 72, bubble_y1 + 16), fill="#FFFFFF", outline="#1E1510", width=2)
        bubble_y2 = y - 85
        draw.ellipse((x + 78, bubble_y2, x + 102, bubble_y2 + 22), fill="#FFFFFF", outline="#1E1510", width=2)
        # Golden glowing idea lightbulb
        lx = x + 125
        ly = y - 110
        draw.ellipse((lx - 18, ly - 18, lx + 18, ly + 18), fill="#FACC15", outline="#B45309", width=3)
        draw.rectangle((lx - 8, ly + 14, lx + 8, ly + 24), fill="#94A3B8", outline="#334155", width=2)
        for angle_deg in [0, 45, 90, 135, 180, 225, 270, 315]:
            ang = math.radians(angle_deg)
            x1 = lx + int(24 * math.cos(ang))
            y1 = ly + int(24 * math.sin(ang))
            x2 = lx + int(32 * math.cos(ang))
            y2 = ly + int(32 * math.sin(ang))
            draw.line((x1, y1, x2, y2), fill="#F59E0B", width=3)

    elif action == "walk":
        dust_phase = (t * 6) % 1.0
        dx = x - 45 - int(dust_phase * 25)
        dy = y + 165 - int(dust_phase * 12)
        dr = int(10 + dust_phase * 14)
        draw.ellipse((dx - dr, dy - dr // 2, dx + dr, dy + dr // 2), fill="#E2E8F0", outline="#94A3B8", width=2)

    elif action == "wave":
        wx = x + 85 + int(math.sin(t * 8) * 15)
        wy = y - 10
        spark_size = int(6 + 4 * math.sin(t * 10))
        draw.polygon([
            (wx, wy - spark_size), (wx + 2, wy), (wx + spark_size, wy),
            (wx + 2, wy + 2), (wx, wy + spark_size), (wx - 2, wy + 2),
            (wx - spark_size, wy), (wx - 2, wy)
        ], fill="#FBBF24")



def draw_acacia_tree(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0, is_silhouette: bool = False):
    """
    Draws an African Acacia flat-topped umbrella tree.
    """
    trunk_color = "#3E2723" if not is_silhouette else "#1F1610"
    foliage_color = "#2E7D32" if not is_silhouette else "#1A1410"

    # Main trunk
    base_w = int(22 * scale)
    top_w = int(12 * scale)
    h = int(180 * scale)

    draw.polygon([
        (x - base_w, y),
        (x + base_w, y),
        (x + top_w, y - h),
        (x - top_w, y - h),
    ], fill=trunk_color)

    # Branches splitting outwards
    branch_y = y - h
    draw.line((x, branch_y, x - int(90 * scale), branch_y - int(45 * scale)), fill=trunk_color, width=int(10 * scale))
    draw.line((x, branch_y, x + int(90 * scale), branch_y - int(45 * scale)), fill=trunk_color, width=int(10 * scale))
    draw.line((x, branch_y, x - int(30 * scale), branch_y - int(55 * scale)), fill=trunk_color, width=int(8 * scale))
    draw.line((x, branch_y, x + int(30 * scale), branch_y - int(55 * scale)), fill=trunk_color, width=int(8 * scale))

    # Flat canopy canopy ellipses
    canopies = [
        (x - int(140 * scale), branch_y - int(80 * scale), x - int(30 * scale), branch_y - int(40 * scale)),
        (x - int(70 * scale), branch_y - int(95 * scale), x + int(70 * scale), branch_y - int(55 * scale)),
        (x + int(30 * scale), branch_y - int(80 * scale), x + int(140 * scale), branch_y - int(40 * scale)),
        (x - int(100 * scale), branch_y - int(70 * scale), x + int(100 * scale), branch_y - int(35 * scale)),
    ]
    for c in canopies:
        draw.ellipse(c, fill=foliage_color)


def draw_thatched_hut(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0):
    """
    Draws a traditional African round thatched hut.
    """
    w = int(180 * scale)
    h_wall = int(120 * scale)
    wall_color = "#C89666"
    roof_color = "#8D6E63"
    door_color = "#4E342E"

    # Clay/mud wall
    draw.rounded_rectangle(
        (x - w // 2, y - h_wall, x + w // 2, y),
        radius=int(12 * scale),
        fill=wall_color,
    )

    # Thatched conical straw roof
    overhang = int(30 * scale)
    roof_h = int(100 * scale)
    draw.polygon([
        (x - w // 2 - overhang, y - h_wall + int(8 * scale)),
        (x, y - h_wall - roof_h),
        (x + w // 2 + overhang, y - h_wall + int(8 * scale)),
    ], fill=roof_color)

    # Roof texture lines
    for i in range(-3, 4):
        offset = i * int(18 * scale)
        draw.line(
            (
                x + offset // 4, y - h_wall - roof_h + int(15 * scale),
                x + offset * 3, y - h_wall + int(5 * scale)
            ),
            fill="#6D4C41",
            width=2,
        )

    # Arched doorway
    door_w = int(45 * scale)
    door_h = int(75 * scale)
    draw.rounded_rectangle(
        (x - door_w // 2, y - door_h, x + door_w // 2, y),
        radius=int(18 * scale),
        fill=door_color,
    )


# ==============================================================================
# BACKGROUND RENDERERS
# ==============================================================================

def draw_village(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # Vibrant African Village: sky, hills, acacia tree, thatched hut, dirt path
    draw.rectangle((0, 0, WIDTH, 480), fill="#70B5E8")
    draw.rectangle((0, 480, WIDTH, HEIGHT), fill="#5EA34B")

    # Gentle drifting clouds
    c1_x = int((120 + t * 12) % (WIDTH + 200)) - 100
    c2_x = int((650 + t * 9) % (WIDTH + 200)) - 100
    draw_cloud(draw, c1_x, 80, scale=1.1)
    draw_cloud(draw, c2_x, 140, scale=0.85)

    # Warm cartoon sun with rotating rays
    draw_sun_with_rays(draw, 1100, 110, radius=50, t=t)

    # Distant lush hills
    draw.ellipse((-150, 360, 550, 680), fill="#4A8C41")
    draw.ellipse((450, 370, 1400, 700), fill="#3D7D35")

    # Dirt savanna pathway
    draw.polygon([
        (WIDTH // 2 - 40, 480),
        (WIDTH // 2 + 70, 480),
        (WIDTH // 2 + 250, HEIGHT),
        (WIDTH // 2 - 200, HEIGHT),
    ], fill="#CFA16B")

    # Village Acacia Tree on left
    draw_acacia_tree(draw, 180, 530, scale=1.15)

    # Traditional Thatched Hut on right
    draw_thatched_hut(draw, 980, 510, scale=1.1)

    # Animated flapping birds in sky
    draw_animated_bird(draw, 420, 150, t=t, size=15)
    draw_animated_bird(draw, 470, 130, t=t + 0.3, size=12)
    draw_animated_bird(draw, 520, 155, t=t + 0.6, size=13)


def draw_savanna(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # Majestic Sunset Savanna with Kilimanjaro silhouette
    # Sky vertical gradient
    for y in range(500):
        factor = y / 500.0
        r = int(50 * (1 - factor) + 245 * factor)
        g = int(20 * (1 - factor) + 140 * factor)
        b = int(70 * (1 - factor) + 60 * factor)
        draw.line((0, y, WIDTH, y), fill=(min(255, r), min(255, g), min(255, b)))

    # Ground
    draw.rectangle((0, 500, WIDTH, HEIGHT), fill="#3E200C")

    # Giant setting sun
    draw.ellipse((540, 270, 740, 470), fill="#FFE366")
    draw.ellipse((560, 290, 720, 450), fill="#FFF3A8")

    # Distant Mount Kilimanjaro silhouette with snowy peak
    draw.polygon([
        (680, 500), (920, 300), (1050, 300), (1280, 500)
    ], fill="#4A2511")
    # Snow cap
    draw.polygon([
        (890, 330), (920, 300), (1050, 300), (1080, 330), (985, 345)
    ], fill="#F3E5AB")

    # Savanna grasslands and acacia
    draw_acacia_tree(draw, 220, 510, scale=1.3, is_silhouette=True)
    draw_acacia_tree(draw, 1100, 530, scale=0.9, is_silhouette=True)

    # Animated flapping birds in sunset
    draw_animated_bird(draw, 400, 220, t=t, size=16)
    draw_animated_bird(draw, 450, 200, t=t + 0.4, size=13)


def draw_market(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # African Open Market with colorful fabric canopies and fruit baskets
    draw.rectangle((0, 0, WIDTH, 420), fill="#64B5F6")
    draw.rectangle((0, 420, WIDTH, HEIGHT), fill="#D7CCC8")

    # Warm cartoon sun
    draw_sun_with_rays(draw, 140, 95, radius=42, t=t)

    # Market stalls in background
    canopy_colors = [("#E53935", "#FFFFFF"), ("#FB8C00", "#FFF3E0"), ("#43A047", "#E8F5E9")]
    for i, (c1, c2) in enumerate(canopy_colors):
        sx = 100 + i * 380
        # Wooden poles
        draw.line((sx, 220, sx, 430), fill="#5D4037", width=10)
        draw.line((sx + 320, 220, sx + 320, 430), fill="#5D4037", width=10)
        # Striped awning
        draw.polygon([(sx - 20, 240), (sx + 160, 160), (sx + 340, 240)], fill=c1)
        for st in range(0, 340, 55):
            col = c2 if (st // 55) % 2 == 1 else c1
            draw.polygon([(sx + st, 240), (sx + st + 30, 240), (sx + 160, 160)], fill=col)

        # Market table
        draw.rounded_rectangle((sx + 10, 380, sx + 310, 430), radius=6, fill="#8D6E63")

    # Fruit baskets on display
    fruits = [
        (220, 375, "#FBC02D", "bananas"),
        (480, 375, "#FF5722", "mangoes"),
        (850, 375, "#4CAF50", "melons"),
        (1050, 375, "#AB47BC", "plums"),
    ]
    for fx, fy, fcol, _ in fruits:
        draw.ellipse((fx - 30, fy - 15, fx + 30, fy + 15), fill="#6D4C41")
        draw.ellipse((fx - 22, fy - 35, fx + 22, fy + 5), fill=fcol)


def draw_classroom(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # African Classroom: wall, large blackboard, books, teacher's desk
    draw.rectangle((0, 0, WIDTH, 520), fill="#FFF8E1")  # Warm classroom wall
    draw.rectangle((0, 520, WIDTH, HEIGHT), fill="#BCAAA4")  # Wooden floor

    # Large Green Blackboard
    bx1, by1, bx2, by2 = 280, 70, 1000, 420
    draw.rounded_rectangle((bx1 - 15, by1 - 15, bx2 + 15, by2 + 15), radius=12, fill="#5D4037")  # Frame
    draw.rounded_rectangle((bx1, by1, bx2, by2), radius=8, fill="#1B4D3E")  # Blackboard

    # Chalk text on board
    font_board = load_font(36, bold=True)
    font_board_sub = load_font(26)
    draw.text((bx1 + 140, by1 + 60), "★ AFRIKLINGO AI ★", font=font_board, fill="#FFFFFF")
    draw.text((bx1 + 180, by1 + 130), "Jifunze & Furahi!", font=font_board, fill="#FFE082")
    draw.text((bx1 + 110, by1 + 210), "Karibu Darasani! (Welcome!)", font=font_board_sub, fill="#E0F2F1")

    # Chalk ledge & eraser
    draw.rectangle((bx1, by2 - 12, bx2, by2 + 8), fill="#8D6E63")
    draw.rounded_rectangle((bx1 + 80, by2 - 20, bx1 + 150, by2), radius=4, fill="#D7CCC8")

    # Window on left looking outside
    wx1, wy1, wx2, wy2 = 40, 90, 220, 380
    draw.rounded_rectangle((wx1 - 8, wy1 - 8, wx2 + 8, wy2 + 8), radius=8, fill="#5D4037")
    draw.rectangle((wx1, wy1, wx2, wy2), fill="#64B5F6")
    draw.ellipse((wx1 + 20, wy1 + 180, wx2 + 60, wy2 + 80), fill="#43A047")  # Tree outside
    draw.line(((wx1 + wx2) // 2, wy1, (wx1 + wx2) // 2, wy2), fill="#5D4037", width=6)
    draw.line((wx1, (wy1 + wy2) // 2, wx2, (wy1 + wy2) // 2), fill="#5D4037", width=6)

    # Books stack on desk on right
    draw.rounded_rectangle((1040, 390, 1220, 530), radius=8, fill="#795548")
    book_colors = ["#E53935", "#1E88E5", "#FDD835", "#43A047"]
    for i, bcol in enumerate(book_colors):
        by = 380 - i * 16
        draw.rounded_rectangle((1070, by - 12, 1190, by), radius=4, fill=bcol)


def draw_forest(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # Lush African Rainforest / Jungle
    draw.rectangle((0, 0, WIDTH, HEIGHT), fill="#1B4332")

    # Sunbeams
    for beam_x in [300, 650, 950]:
        draw.polygon([
            (beam_x - 30, 0), (beam_x + 30, 0),
            (beam_x + 180, HEIGHT), (beam_x + 60, HEIGHT)
        ], fill="#2D6A4F")

    # Tree trunks
    draw.polygon([(80, 0), (180, 0), (220, HEIGHT), (60, HEIGHT)], fill="#3E2723")
    draw.polygon([(1080, 0), (1200, 0), (1240, HEIGHT), (1040, HEIGHT)], fill="#4E342E")

    # Hanging tropical vines
    for vx in [140, 360, 880, 1120]:
        draw.line((vx, 0, vx + int(20 * math.sin(t * 2 + vx)), 360), fill="#2D6A4F", width=6)

    # Large monstera and jungle leaves
    leaf_clusters = [
        (0, 500, "#52B788"), (150, 530, "#40916C"),
        (WIDTH - 250, 520, "#52B788"), (WIDTH - 100, 490, "#74C69D")
    ]
    for lx, ly, lcol in leaf_clusters:
        draw.ellipse((lx, ly, lx + 200, ly + 150), fill=lcol)


def draw_night(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # African Campfire Night under starry sky
    draw.rectangle((0, 0, WIDTH, 500), fill="#0B132B")
    draw.rectangle((0, 500, WIDTH, HEIGHT), fill="#1C2541")

    # Twinkling Stars
    star_positions = [
        (100, 60), (240, 110), (380, 70), (520, 140), (660, 60),
        (800, 90), (940, 130), (1100, 70), (1200, 150), (180, 220),
        (320, 180), (740, 210), (880, 190), (1040, 240)
    ]
    for i, (sx, sy) in enumerate(star_positions):
        alpha = int(abs(math.sin(t * 3 + i)) * 3) + 2
        draw.ellipse((sx - alpha, sy - alpha, sx + alpha, sy + alpha), fill="#FFFFFF")

    # Glowing Crescent Moon
    mx, my = 1050, 100
    draw.ellipse((mx - 40, my - 40, mx + 40, my + 40), fill="#FFF8E7")
    draw.ellipse((mx - 20, my - 45, mx + 50, my + 35), fill="#0B132B")

    # Distant silhouetted hills
    draw.ellipse((-100, 400, 600, 700), fill="#0E1726")
    draw.ellipse((500, 420, 1380, 720), fill="#090E17")

    # Cozy campfire on the side
    fx, fy = 1000, 580
    # Stone ring
    for i in range(8):
        ang = i * (2 * math.pi / 8)
        st_x = fx + int(60 * math.cos(ang))
        st_y = fy + int(25 * math.sin(ang))
        draw.ellipse((st_x - 14, st_y - 10, st_x + 14, st_y + 10), fill="#546E7A")

    # Firewood logs
    draw.line((fx - 40, fy + 8, fx + 40, fy - 8), fill="#4E342E", width=12)
    draw.line((fx - 35, fy - 8, fx + 35, fy + 8), fill="#3E2723", width=12)

    # Animated dancing fire flames
    flicker = int(8 * math.sin(t * 14))
    draw.polygon([(fx - 35, fy + 5), (fx, fy - 65 + flicker), (fx + 35, fy + 5)], fill="#D84315")
    draw.polygon([(fx - 24, fy + 5), (fx, fy - 52 + flicker), (fx + 24, fy + 5)], fill="#FF8F00")
    draw.polygon([(fx - 12, fy + 5), (fx, fy - 35 + flicker), (fx + 12, fy + 5)], fill="#FFEB3B")


def draw_river(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # Sparkling African River with green banks
    draw.rectangle((0, 0, WIDTH, 380), fill="#81D4FA")
    draw.rectangle((0, 380, WIDTH, HEIGHT), fill="#4CAF50")

    # Distant hills
    draw.ellipse((-100, 260, 600, 520), fill="#388E3C")
    draw.ellipse((550, 250, 1350, 500), fill="#2E7D32")

    # Warm cartoon sun with rotating rays
    draw_sun_with_rays(draw, 1135, 105, radius=48, t=t)

    # Animated flapping birds
    draw_animated_bird(draw, 360, 115, t=t, size=14)
    draw_animated_bird(draw, 410, 100, t=t + 0.4, size=11)

    # Winding blue river
    draw.polygon([
        (WIDTH // 2 - 80, 380),
        (WIDTH // 2 + 100, 380),
        (WIDTH + 150, HEIGHT),
        (100, HEIGHT),
    ], fill="#29B6F6")

    # Animated river ripple lines
    for i in range(5):
        rip_y = 420 + i * 55
        rip_x = int(WIDTH // 2 + 50 * math.sin(t * 3 + i))
        draw.line((rip_x - 120, rip_y, rip_x + 120, rip_y), fill="#E1F5FE", width=3)


BACKGROUND_RENDERERS = {
    "village": draw_village,
    "savanna": draw_savanna,
    "market": draw_market,
    "classroom": draw_classroom,
    "forest": draw_forest,
    "night": draw_night,
    "river": draw_river,
}


# ==============================================================================
# CHARACTER RENDERERS
# ==============================================================================

def draw_juma_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Juma - lovable young African boy hero with cel-shaded styling,
    dashiki tunic with authentic chevron embroidery, dynamic sneakers,
    expressive cartoon eyes with catchlights, and responsive mouth visemes.
    """
    skin_tone = "#7A4B2E"
    skin_outline = "#26140A"
    hair_color = "#1B120C"
    shirt_color = "#F59E0B"
    shirt_pattern = "#D97706"
    trim_gold = "#FDE047"
    shorts_color = "#1E293B"

    # Physics: Squash and stretch body bounce
    bob = int(6 * math.sin(t * 7)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2.5))
    if action == "jump":
        jump_h = int(abs(math.sin(t * 4)) * 55)
        y -= jump_h
    else:
        y += bob

    leg_offset = int(20 * math.sin(t * 7)) if action == "walk" else 0

    # 1. Legs with cel-outline
    draw.line((x - 22, y + 120, x - 28 + leg_offset, y + 175), fill=skin_outline, width=22)
    draw.line((x - 22, y + 120, x - 28 + leg_offset, y + 175), fill=skin_tone, width=16)
    draw.line((x + 22, y + 120, x + 28 - leg_offset, y + 175), fill=skin_outline, width=22)
    draw.line((x + 22, y + 120, x + 28 - leg_offset, y + 175), fill=skin_tone, width=16)

    # 2. Cartoon Sneakers (Red canvas, white toe cap, white rubber sole, laces)
    for foot_x, offset, is_left in [(x - 48, leg_offset, True), (x + 18, -leg_offset, False)]:
        fx = foot_x + offset
        fy = y + 168
        draw.rounded_rectangle((fx, fy, fx + 38, fy + 20), radius=6, fill="#DC2626", outline=skin_outline, width=2)
        draw.rounded_rectangle((fx - 2, fy + 14, fx + 40, fy + 22), radius=3, fill="#FFFFFF", outline=skin_outline, width=2)
        toe_x1 = fx if is_left else fx + 26
        toe_x2 = fx + 12 if is_left else fx + 38
        draw.ellipse((toe_x1, fy + 4, toe_x2, fy + 18), fill="#FFFFFF", outline=skin_outline, width=1)
        draw.line((fx + 14, fy + 5, fx + 24, fy + 5), fill="#FFFFFF", width=2)
        draw.line((fx + 16, fy + 9, fx + 22, fy + 9), fill="#FFFFFF", width=2)

    # 3. Denim / Navy Shorts
    draw.rounded_rectangle((x - 44, y + 92, x + 44, y + 132), radius=8, fill=shorts_color, outline=skin_outline, width=3)
    draw.line((x, y + 112, x, y + 132), fill=skin_outline, width=2)

    # 4. Patterned Dashiki Shirt
    draw.rounded_rectangle((x - 48, y + 32, x + 48, y + 104), radius=16, fill=shirt_color, outline=skin_outline, width=3)
    draw.polygon([(x - 22, y + 32), (x, y + 74), (x + 22, y + 32)], fill=shirt_pattern, outline=skin_outline, width=2)
    draw.polygon([(x - 14, y + 32), (x, y + 60), (x + 14, y + 32)], fill=trim_gold)
    draw.line((x, y + 74, x, y + 104), fill=trim_gold, width=4)
    draw.line((x - 44, y + 98, x + 44, y + 98), fill=shirt_pattern, width=3)

    # 5. Cartoon Arms & Gestures
    draw.rounded_rectangle((x - 56, y + 34, x - 38, y + 68), radius=6, fill=shirt_color, outline=skin_outline, width=2)
    draw.rounded_rectangle((x + 38, y + 34, x + 56, y + 68), radius=6, fill=shirt_color, outline=skin_outline, width=2)

    if action == "wave":
        wave_angle = math.sin(t * 8) * 22
        draw.line((x + 44, y + 50, x + 75 + int(wave_angle), y + 8), fill=skin_outline, width=18)
        draw.line((x + 44, y + 50, x + 75 + int(wave_angle), y + 8), fill=skin_tone, width=13)
        hx = x + 75 + int(wave_angle)
        hy = y + 6
        draw.ellipse((hx - 12, hy - 14, hx + 14, hy + 12), fill=skin_tone, outline=skin_outline, width=2)
        draw.ellipse((hx - 14, hy - 4, hx - 5, hy + 8), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 44, y + 52, x - 68, y + 95), fill=skin_outline, width=18)
        draw.line((x - 44, y + 52, x - 68, y + 95), fill=skin_tone, width=13)
        draw.ellipse((x - 76, y + 90, x - 60, y + 106), fill=skin_tone, outline=skin_outline, width=2)
    elif action == "talk":
        talk_gesture = int(math.sin(t * 6) * 10)
        draw.line((x + 44, y + 52, x + 74, y + 62 + talk_gesture), fill=skin_outline, width=18)
        draw.line((x + 44, y + 52, x + 74, y + 62 + talk_gesture), fill=skin_tone, width=13)
        draw.ellipse((x + 70, y + 56 + talk_gesture, x + 86, y + 72 + talk_gesture), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 44, y + 52, x - 68, y + 85), fill=skin_outline, width=18)
        draw.line((x - 44, y + 52, x - 68, y + 85), fill=skin_tone, width=13)
        draw.ellipse((x - 75, y + 80, x - 60, y + 95), fill=skin_tone, outline=skin_outline, width=2)
    elif action == "dance":
        dance_offset = int(math.sin(t * 8) * 16)
        draw.line((x + 44, y + 52, x + 75, y + 22 + dance_offset), fill=skin_outline, width=18)
        draw.line((x + 44, y + 52, x + 75, y + 22 + dance_offset), fill=skin_tone, width=13)
        draw.ellipse((x + 70, y + 14 + dance_offset, x + 86, y + 30 + dance_offset), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 44, y + 52, x - 75, y + 22 - dance_offset), fill=skin_outline, width=18)
        draw.line((x - 44, y + 52, x - 75, y + 22 - dance_offset), fill=skin_tone, width=13)
        draw.ellipse((x - 86, y + 14 - dance_offset, x - 70, y + 30 - dance_offset), fill=skin_tone, outline=skin_outline, width=2)
    elif action == "think":
        draw.line((x + 44, y + 52, x + 30, y + 18), fill=skin_outline, width=18)
        draw.line((x + 44, y + 52, x + 30, y + 18), fill=skin_tone, width=13)
        draw.ellipse((x + 22, y + 8, x + 38, y + 24), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 44, y + 52, x - 66, y + 92), fill=skin_outline, width=18)
        draw.line((x - 44, y + 52, x - 66, y + 92), fill=skin_tone, width=13)
        draw.ellipse((x - 74, y + 86, x - 58, y + 102), fill=skin_tone, outline=skin_outline, width=2)
    else:  # walk / idle
        draw.line((x - 44, y + 52, x - 66 - leg_offset, y + 92), fill=skin_outline, width=18)
        draw.line((x - 44, y + 52, x - 66 - leg_offset, y + 92), fill=skin_tone, width=13)
        draw.ellipse((x - 74 - leg_offset, y + 86, x - 58 - leg_offset, y + 102), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x + 44, y + 52, x + 66 + leg_offset, y + 92), fill=skin_outline, width=18)
        draw.line((x + 44, y + 52, x + 66 + leg_offset, y + 92), fill=skin_tone, width=13)
        draw.ellipse((x + 58 + leg_offset, y + 86, x + 74 + leg_offset, y + 102), fill=skin_tone, outline=skin_outline, width=2)

    # 6. Head, Ears & Stylized Curls
    draw.ellipse((x - 52, y - 18, x - 36, y + 8), fill=skin_tone, outline=skin_outline, width=3)
    draw.ellipse((x + 36, y - 18, x + 52, y + 8), fill=skin_tone, outline=skin_outline, width=3)
    draw.ellipse((x - 44, y - 56, x + 44, y + 38), fill=skin_tone, outline=skin_outline, width=3)

    # Hair cap with curly textured arcs
    draw.ellipse((x - 46, y - 68, x + 46, y - 24), fill=hair_color, outline=skin_outline, width=3)
    for curl_i in range(-3, 4):
        cx = x + curl_i * 12
        cy = y - 60
        draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=hair_color)

    # 7. Rosy Cheeks
    draw_cartoon_cheeks(draw, x - 26, x + 26, y + 4, radius=8)

    # 8. Animated Cartoon Eyes with Double Catchlights
    draw_cartoon_eyes(draw, x - 18, x + 18, y - 14, t=t, is_female=False, eye_scale=1.1)

    # 9. Animated Cartoon Mouth Visemes / Smile
    draw_cartoon_mouth(draw, x, y + 15, action=action, t=t, mouth_scale=1.1)


def draw_amina_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Amina - charming young African girl hero with majestic emerald & gold Gele
    headwrap, swinging golden hoop earrings, vibrant flared Ankara dress,
    fluttery cartoon eyelashes, and animated facial expressions.
    """
    skin_tone = "#7D4E33"
    skin_outline = "#26140A"
    gele_color = "#0D9488"      # Rich emerald-teal
    gele_accent = "#F59E0B"     # Golden brocade folds
    dress_color = "#E11D48"     # Radiant berry-pink
    dress_pattern = "#FBBF24"   # Sunny gold Ankara motifs
    shoe_color = "#9F1239"

    bob = int(6 * math.sin(t * 7)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2.5))
    if action == "jump":
        y -= int(abs(math.sin(t * 4)) * 55)
    else:
        y += bob

    leg_offset = int(18 * math.sin(t * 7)) if action == "walk" else 0

    # 1. Legs & Cute Cartoon Mary-Jane Shoes
    draw.line((x - 18, y + 130, x - 24 + leg_offset, y + 175), fill=skin_outline, width=18)
    draw.line((x - 18, y + 130, x - 24 + leg_offset, y + 175), fill=skin_tone, width=13)
    draw.line((x + 18, y + 130, x + 24 - leg_offset, y + 175), fill=skin_outline, width=18)
    draw.line((x + 18, y + 130, x + 24 - leg_offset, y + 175), fill=skin_tone, width=13)

    for foot_x, offset, is_left in [(x - 42, leg_offset, True), (x + 12, -leg_offset, False)]:
        fx = foot_x + offset
        fy = y + 168
        draw.rounded_rectangle((fx + 4, fy - 6, fx + 26, fy + 4), radius=3, fill="#FFFFFF", outline=skin_outline, width=2)
        draw.ellipse((fx, fy, fx + 32, fy + 18), fill=shoe_color, outline=skin_outline, width=2)
        bx = fx + 16
        draw.ellipse((bx - 3, fy + 4, bx + 3, fy + 8), fill="#FDE047")

    # 2. Traditional African Ankara Flared Dress
    skirt_points = [
        (x - 34, y + 55), (x + 34, y + 55),
        (x + 58, y + 135), (x - 58, y + 135)
    ]
    draw.polygon(skirt_points, fill=dress_color, outline=skin_outline)
    draw.rounded_rectangle((x - 35, y + 52, x + 35, y + 68), radius=4, fill=dress_pattern, outline=skin_outline, width=2)
    for mx in [x - 32, x, x + 32]:
        draw.polygon([(mx, y + 80), (mx - 10, y + 100), (mx + 10, y + 100)], fill=dress_pattern)
        draw.ellipse((mx - 5, y + 92, mx + 5, y + 102), fill="#0D9488")
    draw.line((x - 58, y + 135, x + 58, y + 135), fill=skin_outline, width=3)
    for hx in range(x - 56, x + 56, 16):
        draw.arc((hx, y + 130, hx + 16, y + 140), start=0, end=180, fill=dress_pattern, width=3)

    # 3. Arms with Golden Bangles & Actions
    draw.ellipse((x - 48, y + 40, x - 26, y + 62), fill=dress_color, outline=skin_outline, width=2)
    draw.ellipse((x + 26, y + 40, x + 48, y + 62), fill=dress_color, outline=skin_outline, width=2)

    if action == "wave":
        wave_angle = math.sin(t * 8) * 22
        draw.line((x + 36, y + 52, x + 68 + int(wave_angle), y + 12), fill=skin_outline, width=16)
        draw.line((x + 36, y + 52, x + 68 + int(wave_angle), y + 12), fill=skin_tone, width=12)
        draw.line((x + 60 + int(wave_angle), y + 24, x + 66 + int(wave_angle), y + 22), fill="#FDE047", width=4)
        draw.ellipse((x + 64 + int(wave_angle), y + 4, x + 78 + int(wave_angle), y + 18), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 36, y + 52, x - 58, y + 95), fill=skin_outline, width=16)
        draw.line((x - 36, y + 52, x - 58, y + 95), fill=skin_tone, width=12)
        draw.ellipse((x - 66, y + 90, x - 52, y + 104), fill=skin_tone, outline=skin_outline, width=2)
    elif action == "dance":
        dance_shift = int(math.sin(t * 8) * 14)
        draw.line((x + 36, y + 52, x + 70, y + 28 + dance_shift), fill=skin_outline, width=16)
        draw.line((x + 36, y + 52, x + 70, y + 28 + dance_shift), fill=skin_tone, width=12)
        draw.ellipse((x + 65, y + 22 + dance_shift, x + 78, y + 36 + dance_shift), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x - 36, y + 52, x - 70, y + 28 - dance_shift), fill=skin_outline, width=16)
        draw.line((x - 36, y + 52, x - 70, y + 28 - dance_shift), fill=skin_tone, width=12)
        draw.ellipse((x - 78, y + 22 - dance_shift, x - 65, y + 36 - dance_shift), fill=skin_tone, outline=skin_outline, width=2)
    else:  # talk / walk / idle
        draw.line((x - 36, y + 52, x - 58 - leg_offset, y + 95), fill=skin_outline, width=16)
        draw.line((x - 36, y + 52, x - 58 - leg_offset, y + 95), fill=skin_tone, width=12)
        draw.ellipse((x - 66 - leg_offset, y + 90, x - 52 - leg_offset, y + 104), fill=skin_tone, outline=skin_outline, width=2)
        draw.line((x + 36, y + 52, x + 58 + leg_offset, y + 95), fill=skin_outline, width=16)
        draw.line((x + 36, y + 52, x + 58 + leg_offset, y + 95), fill=skin_tone, width=12)
        draw.ellipse((x + 52 + leg_offset, y + 90, x + 66 + leg_offset, y + 104), fill=skin_tone, outline=skin_outline, width=2)

    # 4. Head, Ears & Swinging Golden Hoop Earrings
    draw.ellipse((x - 42, y - 50, x + 42, y + 40), fill=skin_tone, outline=skin_outline, width=3)
    ear_swing = int(3 * math.sin(t * 7))
    draw.ellipse((x - 48 + ear_swing, y + 2, x - 38 + ear_swing, y + 16), outline="#FACC15", width=3)
    draw.ellipse((x + 38 + ear_swing, y + 2, x + 48 + ear_swing, y + 16), outline="#FACC15", width=3)

    # 5. Majestic African Gele Headwrap with Layered Folds
    draw.ellipse((x - 56, y - 76, x + 56, y - 16), fill=gele_color, outline=skin_outline, width=3)
    draw.polygon([(x - 48, y - 58), (x, y - 96), (x + 48, y - 58)], fill=gele_color, outline=skin_outline, width=3)
    draw.polygon([(x - 44, y - 56), (x, y - 82), (x + 44, y - 56)], fill=gele_accent, outline=skin_outline, width=2)
    draw.arc((x - 42, y - 72, x + 42, y - 48), start=160, end=380, fill="#FEF08A", width=3)

    # 6. Rosy Peachy Blush Cheeks
    draw_cartoon_cheeks(draw, x - 25, x + 25, y + 8, radius=8)

    # 7. Animated Cartoon Eyes with Fluttery Lashes & Double Catchlights
    draw_cartoon_eyes(draw, x - 18, x + 18, y - 10, t=t, is_female=True, eye_scale=1.1)

    # 8. Animated Cartoon Mouth Visemes / Sweet Smile
    draw_cartoon_mouth(draw, x, y + 18, action=action, t=t, mouth_scale=1.0)


def draw_elder_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Wise Elder / Storyteller ("Babu") with dignified cel-shaded Grand Agbada robe,
    traditional woven Kofia cap, hand-carved spiral walking staff, cloud-textured
    white beard, and warm storytelling expressions.
    """
    skin_tone = "#683B20"
    skin_outline = "#231208"
    robe_color = "#F8FAFC"      # Clean ceremonial white/cream
    embroidery_red = "#B91C1C"  # Royal crimson embroidery
    embroidery_gold = "#D97706" # Golden thread
    staff_wood = "#451A03"

    bob = int(3 * math.sin(t * 2.5))
    y += bob

    # 1. Carved Wooden Storyteller's Staff
    staff_x = x + 68
    draw.line((staff_x, y - 45, staff_x, y + 175), fill=skin_outline, width=12)
    draw.line((staff_x, y - 45, staff_x, y + 175), fill=staff_wood, width=8)
    draw.ellipse((staff_x - 12, y - 58, staff_x + 12, y - 36), fill=staff_wood, outline=skin_outline, width=3)
    draw.line((staff_x - 6, y - 10, staff_x + 6, y - 10), fill="#FDE047", width=4)
    draw.line((staff_x - 6, y + 60, staff_x + 6, y + 60), fill="#FDE047", width=4)

    # 2. Ceremonial Grand Agbada Robe
    robe_points = [
        (x - 48, y + 36), (x + 48, y + 36),
        (x + 68, y + 168), (x - 68, y + 168)
    ]
    draw.polygon(robe_points, fill=robe_color, outline=skin_outline, width=3)
    draw.polygon([(x - 18, y + 36), (x + 18, y + 36), (x + 18, y + 168), (x - 18, y + 168)], fill=embroidery_red)
    draw.line((x, y + 36, x, y + 168), fill=embroidery_gold, width=4)
    for ey in range(y + 45, y + 160, 24):
        draw.polygon([(x - 12, ey), (x, ey - 8), (x + 12, ey), (x, ey + 8)], fill=embroidery_gold)

    # 3. Arms & Staff Grip
    draw.line((x + 36, y + 54, staff_x, y + 60), fill=skin_outline, width=18)
    draw.line((x + 36, y + 54, staff_x, y + 60), fill=skin_tone, width=13)
    draw.ellipse((staff_x - 10, y + 50, staff_x + 10, y + 68), fill=skin_tone, outline=skin_outline, width=2)

    if action == "talk":
        talk_lift = int(math.sin(t * 5) * 12)
        draw.line((x - 36, y + 54, x - 72, y + 65 + talk_lift), fill=skin_outline, width=18)
        draw.line((x - 36, y + 54, x - 72, y + 65 + talk_lift), fill=skin_tone, width=13)
        draw.ellipse((x - 80, y + 58 + talk_lift, x - 64, y + 74 + talk_lift), fill=skin_tone, outline=skin_outline, width=2)
    else:
        draw.line((x - 36, y + 54, x - 65, y + 95), fill=skin_outline, width=18)
        draw.line((x - 36, y + 54, x - 65, y + 95), fill=skin_tone, width=13)
        draw.ellipse((x - 72, y + 90, x - 58, y + 104), fill=skin_tone, outline=skin_outline, width=2)

    # 4. Head and Kofia Embroidered Cap
    draw.ellipse((x - 42, y - 52, x + 42, y + 36), fill=skin_tone, outline=skin_outline, width=3)
    draw.ellipse((x - 44, y - 68, x + 44, y - 28), fill=embroidery_red, outline=skin_outline, width=3)
    draw.line((x - 40, y - 42, x + 40, y - 42), fill=embroidery_gold, width=4)

    # 5. Soft Cloud-Like Full White Beard
    beard_tufts = [
        (x - 36, y + 12, 18), (x + 36, y + 12, 18),
        (x - 24, y + 26, 22), (x + 24, y + 26, 22),
        (x, y + 36, 26), (x, y + 52, 22)
    ]
    for bx, by, br in beard_tufts:
        draw.ellipse((bx - br, by - br, bx + br, by + br), fill="#F1F5F9", outline=skin_outline, width=2)

    # 6. Crinkly Grandfatherly Eyes with Warm Brow Arches
    draw_cartoon_eyes(draw, x - 18, x + 18, y - 12, t=t, is_female=False, eye_scale=0.95)
    draw.line((x - 30, y - 12, x - 36, y - 16), fill=skin_outline, width=2)
    draw.line((x - 30, y - 8, x - 36, y - 6), fill=skin_outline, width=2)
    draw.line((x + 30, y - 12, x + 36, y - 16), fill=skin_outline, width=2)
    draw.line((x + 30, y - 8, x + 36, y - 6), fill=skin_outline, width=2)

    # 7. Animated Speech / Wise Smile
    draw_cartoon_mouth(draw, x, y + 12, action=action, t=t, mouth_scale=1.0)


def draw_lion_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Simba - friendly, courageous cartoon lion hero with fluffy tufted mane,
    cream chest patch, swishing tail with dark tip, twitching comic whiskers,
    and expressive amber eyes with catchlights.
    """
    fur_gold = "#F59E0B"
    fur_cream = "#FEF3C7"
    mane_color = "#78350F"
    ink_outline = "#2B1104"

    bob = int(6 * math.sin(t * 6)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2.5))
    y += bob
    leg_offset = int(14 * math.sin(t * 6)) if action == "walk" else 0

    # 1. Swishing Lion Tail with Fluffy Tuft
    tail_swing = math.sin(t * 5) * 20
    tx1 = x - 50
    ty1 = y + 75
    tx2 = x - 95 + int(tail_swing)
    ty2 = y + 35
    draw.arc((tx2, ty2, tx1 + 10, ty1 + 10), start=120, end=300, fill=fur_gold, width=14)
    draw.ellipse((tx2 - 14, ty2 - 14, tx2 + 14, ty2 + 14), fill=mane_color, outline=ink_outline, width=2)

    # 2. Fluffy Cartoon Lion Mane
    for ang_deg in range(0, 360, 30):
        rad = math.radians(ang_deg)
        mx = x + int(68 * math.cos(rad))
        my = (y - 12) + int(64 * math.sin(rad))
        draw.ellipse((mx - 24, my - 24, mx + 24, my + 24), fill=mane_color, outline=ink_outline, width=2)
    draw.ellipse((x - 72, y - 76, x + 72, y + 54), fill=mane_color, outline=ink_outline, width=3)

    # 3. Lion Body & Cream Chest Patch
    draw.rounded_rectangle((x - 52, y + 25, x + 52, y + 142), radius=24, fill=fur_gold, outline=ink_outline, width=3)
    draw.ellipse((x - 28, y + 40, x + 28, y + 120), fill=fur_cream)

    # 4. Paws with Soft Pads & Walking Strides
    for px, offset in [(x - 48, leg_offset), (x + 14, -leg_offset)]:
        p_x = px + offset
        p_y = y + 134
        draw.rounded_rectangle((p_x, p_y, p_x + 34, p_y + 24), radius=8, fill=fur_gold, outline=ink_outline, width=3)
        draw.line((p_x + 11, p_y + 12, p_x + 11, p_y + 24), fill=ink_outline, width=2)
        draw.line((p_x + 23, p_y + 12, p_x + 23, p_y + 24), fill=ink_outline, width=2)

    # 5. Round Lion Ears
    draw.ellipse((x - 58, y - 68, x - 26, y - 36), fill=fur_gold, outline=ink_outline, width=3)
    draw.ellipse((x - 50, y - 60, x - 34, y - 44), fill="#F472B6")
    draw.ellipse((x + 26, y - 68, x + 58, y - 36), fill=fur_gold, outline=ink_outline, width=3)
    draw.ellipse((x + 34, y - 60, x + 50, y - 44), fill="#F472B6")

    # 6. Friendly Lion Face
    draw.ellipse((x - 48, y - 48, x + 48, y + 36), fill=fur_gold, outline=ink_outline, width=3)
    draw.ellipse((x - 30, y + 2, x, y + 28), fill=fur_cream, outline=ink_outline, width=2)
    draw.ellipse((x, y + 2, x + 30, y + 28), fill=fur_cream, outline=ink_outline, width=2)
    draw.polygon([(x - 10, y + 4), (x + 10, y + 4), (x, y + 16)], fill=mane_color, outline=ink_outline, width=2)

    whisker_wiggle = int(2 * math.sin(t * 8))
    draw.line((x - 18, y + 14, x - 48, y + 10 + whisker_wiggle), fill=ink_outline, width=2)
    draw.line((x - 18, y + 20, x - 46, y + 22 - whisker_wiggle), fill=ink_outline, width=2)
    draw.line((x + 18, y + 14, x + 48, y + 10 - whisker_wiggle), fill=ink_outline, width=2)
    draw.line((x + 18, y + 20, x + 46, y + 22 + whisker_wiggle), fill=ink_outline, width=2)

    # 7. Big Cartoon Eyes with Amber Irises & Double Catchlights
    draw_cartoon_eyes(draw, x - 18, x + 18, y - 18, t=t, is_female=False, eye_scale=1.15)

    # 8. Animated Mouth / Roar / Smile
    draw_cartoon_mouth(draw, x, y + 24, action=action, t=t, mouth_scale=1.1)


def draw_tortoise_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Ijapa / Kobe - the legendary clever African folkloric tortoise.
    Features a bold domed shell with glowing African amber/gold hexagonal scutes,
    craning wrinkly neck with animated curiosity, claws, and cheeky cartoon eyes.
    """
    shell_dark = "#14532D"      # Forest emerald
    shell_border = "#052E16"
    scute_gold = "#D97706"
    scute_light = "#FBBF24"
    skin_tone = "#4ADE80"       # Vibrant cartoon reptilian green
    skin_outline = "#14532D"

    bob = int(4 * math.sin(t * 5)) if action in ["walk", "dance"] else int(2 * math.sin(t * 2))
    y += bob
    leg_offset = int(14 * math.sin(t * 6)) if action == "walk" else 0

    # 1. Wagging Pointy Tail
    draw.polygon([(x - 84, y + 46), (x - 62, y + 38), (x - 62, y + 54)], fill=skin_tone, outline=skin_outline, width=2)

    # 2. Chunky Cartoon Legs with Rounded Claws
    for foot_x, offset in [(x - 65, leg_offset), (x + 25, -leg_offset)]:
        fx = foot_x + offset
        fy = y + 80
        draw.ellipse((fx, fy, fx + 40, fy + 35), fill=skin_tone, outline=skin_outline, width=3)
        for ci in range(3):
            cx = fx + 8 + ci * 12
            draw.line((cx, fy + 30, cx, fy + 38), fill="#FFFFFF", width=3)

    # 3. Magnificent Domed Tortoise Carapace
    draw.ellipse((x - 80, y - 12, x + 80, y + 92), fill=shell_dark, outline=shell_border, width=4)

    # 4. Traditional African Hexagonal Scutes with Amber/Gold Highlights
    scute_centers = [
        (x, y + 18),
        (x - 38, y + 44),
        (x + 38, y + 44),
        (x, y + 66),
    ]
    for sx, sy in scute_centers:
        r = 17
        draw.polygon([
            (sx, sy - r),
            (sx + int(r * 0.86), sy - r // 2),
            (sx + int(r * 0.86), sy + r // 2),
            (sx, sy + r),
            (sx - int(r * 0.86), sy + r // 2),
            (sx - int(r * 0.86), sy - r // 2),
        ], fill=scute_gold, outline=scute_light, width=3)

    # 5. Craning Wrinkly Neck & Head
    head_shift = -18 if action == "think" else int(6 * math.sin(t * 3))
    hx = x + 76 + head_shift
    hy = y + 24

    draw.line((x + 40, y + 36, hx, hy), fill=skin_outline, width=24)
    draw.line((x + 40, y + 36, hx, hy), fill=skin_tone, width=18)
    draw.line((hx - 14, hy - 4, hx - 14, hy + 8), fill=skin_outline, width=2)
    draw.line((hx - 8, hy - 6, hx - 8, hy + 6), fill=skin_outline, width=2)
    draw.ellipse((hx - 16, hy - 26, hx + 38, hy + 22), fill=skin_tone, outline=skin_outline, width=3)

    # 6. Expressive Cartoon Eyes with Double Catchlights
    draw_cartoon_eyes(draw, hx + 4, hx + 22, hy - 12, t=t, is_female=False, eye_scale=0.95)

    # 7. Cheeky Smile / Animated Mouth
    draw_cartoon_mouth(draw, hx + 18, hy + 10, action=action, t=t, mouth_scale=0.9)


def draw_rooster_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Akuko / Jogoo - the proud, vibrant African folkloric rooster.
    Features a jiggling crimson crown comb, wobbling wattle, sweeping iridescent
    tail plumes, golden plumage, and a golden beak that opens wide when crowing.
    """
    body_gold = "#F97316"       # Radiant warm orange
    ruff_gold = "#FBBF24"       # Golden neck cape
    wing_color = "#EA580C"
    comb_crimson = "#DC2626"
    tail_colors = ["#065F46", "#1E1B4B", "#15803D", "#B45309"]
    ink_outline = "#1E1510"

    bob = int(6 * math.sin(t * 8)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2.5))
    y += bob
    leg_offset = int(16 * math.sin(t * 8)) if action == "walk" else 0

    # 1. Chicken Legs with 3 Claws
    for lx, offset in [(x - 16, leg_offset), (x + 16, -leg_offset)]:
        cx = lx + offset
        draw.line((lx, y + 88, cx, y + 148), fill=ink_outline, width=10)
        draw.line((lx, y + 88, cx, y + 148), fill="#FBBF24", width=6)
        draw.line((cx, y + 148, cx - 14, y + 156), fill="#FBBF24", width=5)
        draw.line((cx, y + 148, cx, y + 158), fill="#FBBF24", width=5)
        draw.line((cx, y + 148, cx + 14, y + 156), fill="#FBBF24", width=5)

    # 2. Majestic Sweeping Plumed Tail Feathers
    for i, col in enumerate(tail_colors):
        arch = i * 16
        draw.arc((x - 120 - arch, y - 60 - arch // 2, x - 10, y + 85), start=80, end=275, fill=col, width=16)

    # 3. Plump Round Rooster Body & Golden Neck Ruff
    draw.ellipse((x - 48, y + 12, x + 48, y + 108), fill=body_gold, outline=ink_outline, width=3)
    for ri in range(-2, 3):
        rx = x + ri * 14
        draw.polygon([(rx, y + 10), (rx - 8, y + 42), (rx + 8, y + 42)], fill=ruff_gold, outline=ink_outline, width=1)

    # 4. Flapping Wing
    wing_flap = int(math.sin(t * 10) * 16) if action in ["talk", "dance", "wave"] else 0
    draw.ellipse((x - 28, y + 36 + wing_flap, x + 38, y + 88 + wing_flap), fill=wing_color, outline=ink_outline, width=3)
    draw.arc((x - 18, y + 50 + wing_flap, x + 24, y + 78 + wing_flap), start=0, end=180, fill=ruff_gold, width=3)

    # 5. Rooster Neck and Head
    hx = x + 32
    hy = y - 14
    draw.ellipse((hx - 22, hy - 36, hx + 22, hy + 36), fill=body_gold, outline=ink_outline, width=3)

    # 6. Scalloped Jiggling Crimson Comb (Crown)
    comb_wobble = int(3 * math.sin(t * 10))
    comb_points = [
        (hx - 14, hy - 32),
        (hx - 20, hy - 60 + comb_wobble),
        (hx - 6, hy - 40),
        (hx + 4, hy - 66 + comb_wobble),
        (hx + 12, hy - 40),
        (hx + 24, hy - 58 + comb_wobble),
        (hx + 24, hy - 30)
    ]
    draw.polygon(comb_points, fill=comb_crimson, outline=ink_outline, width=2)
    draw.ellipse((hx + 8, hy + 8, hx + 26, hy + 34), fill=comb_crimson, outline=ink_outline, width=2)

    # 7. Sharp Golden Beak
    if action == "talk":
        mouth_open = int(abs(math.sin(t * 11)) * 16) + 4
        draw.polygon([(hx + 14, hy - 8), (hx + 48, hy - 4), (hx + 16, hy + 2)], fill="#FACC15", outline=ink_outline, width=2)
        draw.polygon([(hx + 16, hy + 2), (hx + 38, hy + 6), (hx + 16, hy + 4 + mouth_open)], fill="#7F1D1D")
        draw.ellipse((hx + 18, hy + 2, hx + 30, hy + 8), fill="#FB7185")
        draw.polygon([(hx + 14, hy + 2), (hx + 44, hy + 4 + mouth_open), (hx + 16, hy + 12 + mouth_open)], fill="#F59E0B", outline=ink_outline, width=2)
    else:
        draw.polygon([(hx + 14, hy - 8), (hx + 46, hy + 2), (hx + 14, hy + 12)], fill="#FACC15", outline=ink_outline, width=2)
        draw.line((hx + 14, hy + 2, hx + 44, hy + 2), fill=ink_outline, width=2)

    # 8. Alert Cartoon Eye with Double Catchlights
    draw_cartoon_eyes(draw, hx + 2, hx + 2, hy - 14, t=t, is_female=False, eye_scale=0.95)


def draw_elephant_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Tembo / Erin - the lovable, wise African cartoon elephant.
    Features enormous flapping ears with pink inner pads, curved ivory tusks,
    a flexible curling trunk with wrinkle rings, and sturdy column legs with white toenails.
    """
    skin_slate = "#64748B"      # Friendly cartoon slate blue-gray
    skin_outline = "#1E293B"
    ear_pink = "#FECDD3"

    bob = int(4 * math.sin(t * 4)) if action in ["walk", "dance"] else int(2 * math.sin(t * 1.5))
    y += bob
    leg_offset = int(10 * math.sin(t * 5)) if action == "walk" else 0

    # 1. Swishing Little Elephant Tail
    tail_sway = int(math.sin(t * 4) * 10)
    draw.line((x - 85, y + 55, x - 110 + tail_sway, y + 95), fill=skin_slate, width=6)
    draw.ellipse((x - 114 + tail_sway, y + 92, x - 104 + tail_sway, y + 106), fill=skin_outline)

    # 2. Giant Sturdy Column Legs with Rounded White Toenails
    for lx, offset in [(x - 68, leg_offset), (x + 24, -leg_offset)]:
        cx = lx + offset
        draw.rounded_rectangle((cx, y + 78, cx + 44, y + 156), radius=14, fill=skin_slate, outline=skin_outline, width=3)
        for ti in range(3):
            tx = cx + 6 + ti * 12
            draw.ellipse((tx - 4, y + 146, tx + 6, y + 158), fill="#FFFFFF", outline=skin_outline, width=1)

    # 3. Giant Rounded Elephant Body
    draw.ellipse((x - 90, y + 8, x + 90, y + 120), fill=skin_slate, outline=skin_outline, width=3)

    # 4. Large Gentle Head
    hx = x + 52
    hy = y + 22
    draw.ellipse((hx - 48, hy - 48, hx + 48, hy + 48), fill=skin_slate, outline=skin_outline, width=3)

    # 5. Enormous Flapping Ear with Soft Pink Inner Pad
    ear_flap = int(math.sin(t * 4) * 12)
    draw.ellipse((hx - 82 + ear_flap, hy - 56, hx - 12 + ear_flap, hy + 50), fill=skin_slate, outline=skin_outline, width=3)
    draw.ellipse((hx - 72 + ear_flap, hy - 44, hx - 22 + ear_flap, hy + 38), fill=ear_pink)

    # 6. Curved Ivory Tusks
    draw.arc((hx + 8, hy + 12, hx + 52, hy + 56), start=0, end=135, fill=skin_outline, width=12)
    draw.arc((hx + 8, hy + 12, hx + 52, hy + 56), start=0, end=135, fill="#FFFBEB", width=8)

    # 7. Animated Flexible Trunk with Wrinkle Rings
    trunk_curl = int(math.sin(t * 6) * 18) if action in ["talk", "dance"] else int(math.sin(t * 2) * 8)
    draw.line((hx + 24, hy + 12, hx + 54, hy + 46), fill=skin_outline, width=24)
    draw.line((hx + 24, hy + 12, hx + 54, hy + 46), fill=skin_slate, width=18)
    tx_end = hx + 72 + trunk_curl
    ty_end = hy + 72 - abs(trunk_curl)
    draw.line((hx + 54, hy + 46, tx_end, ty_end), fill=skin_outline, width=20)
    draw.line((hx + 54, hy + 46, tx_end, ty_end), fill=skin_slate, width=14)
    draw.ellipse((tx_end - 6, ty_end - 6, tx_end + 6, ty_end + 6), fill=skin_outline)
    for ring_frac in [0.3, 0.6]:
        rx = int(hx + 24 + ring_frac * 30)
        ry = int(hy + 12 + ring_frac * 34)
        draw.arc((rx - 8, ry - 6, rx + 8, ry + 6), start=30, end=180, fill=skin_outline, width=2)

    # 8. Warm Expressive Elephant Eye with Double Catchlights
    draw_cartoon_eyes(draw, hx + 12, hx + 12, hy - 14, t=t, is_female=False, eye_scale=1.0)


CHARACTER_RENDERERS = {
    # Human Heroes
    "juma": draw_juma_character,
    "kofi": draw_juma_character,
    "boy": draw_juma_character,
    "hero": draw_juma_character,
    "amina": draw_amina_character,
    "zola": draw_amina_character,
    "girl": draw_amina_character,
    "princess": draw_amina_character,
    "queen": draw_amina_character,

    # Wise Elders
    "elder": draw_elder_character,
    "babu": draw_elder_character,
    "mzee": draw_elder_character,
    "tsoho": draw_elder_character,
    "agba": draw_elder_character,
    "okenye": draw_elder_character,
    "umdala": draw_elder_character,

    # Animal Characters
    "lion": draw_lion_character,
    "simba": draw_lion_character,
    "kiniun": draw_lion_character,
    "zaki": draw_lion_character,
    "odum": draw_lion_character,
    "ingonyama": draw_lion_character,
    "ibhubesi": draw_lion_character,

    "tortoise": draw_tortoise_character,
    "turtle": draw_tortoise_character,
    "ijapa": draw_tortoise_character,
    "kobe": draw_tortoise_character,
    "mbe": draw_tortoise_character,
    "kunkuru": draw_tortoise_character,
    "ufudu": draw_tortoise_character,

    "rooster": draw_rooster_character,
    "cock": draw_rooster_character,
    "cockerel": draw_rooster_character,
    "chicken": draw_rooster_character,
    "akuko": draw_rooster_character,
    "jogoo": draw_rooster_character,
    "zakara": draw_rooster_character,
    "okuko": draw_rooster_character,
    "iqhude": draw_rooster_character,

    "elephant": draw_elephant_character,
    "tembo": draw_elephant_character,
    "ndovu": draw_elephant_character,
    "erin": draw_elephant_character,
    "ajanaku": draw_elephant_character,
    "giwa": draw_elephant_character,
    "enyi": draw_elephant_character,
    "indlovu": draw_elephant_character,
}


# ==============================================================================
# MAIN FRAME RENDERER
# ==============================================================================

def render_frame(scene, time_seconds: float, duration: float) -> Image.Image:
    """
    Renders a complete cartoon frame including dynamic background, character animation,
    squash-and-stretch physics, ground contact shadows, action FX particles,
    vocabulary badges, and audio-synchronized subtitles that follow spoken audio in real-time.
    """
    from app.animation.subtitle_engine import (
        SceneSubtitleTimeline,
        draw_audio_following_subtitles,
    )

    image = Image.new("RGB", (WIDTH, HEIGHT), "#FFFFFF")
    draw = ImageDraw.Draw(image)

    # 1. Background Rendering
    bg_name = getattr(scene, "background", "village").lower()
    bg_func = BACKGROUND_RENDERERS.get(bg_name, draw_village)
    bg_func(draw, time_seconds)

    # 2. Character & Action Animation
    char_name = getattr(scene, "character", "juma").lower()
    char_func = CHARACTER_RENDERERS.get(char_name, draw_juma_character)
    action = getattr(scene, "action", "talk").lower()

    # Gentle cartoon camera pan & character placement
    char_x = int(WIDTH * 0.42 + 12 * math.sin(time_seconds * 0.6))
    char_y = 390

    # Ground Contact Shadow with dynamic squash/stretch based on action
    squash = 1.0 + 0.08 * math.sin(time_seconds * 7) if action in ["walk", "dance", "jump"] else 1.0
    shadow_y = char_y + 168
    if action == "jump":
        jump_offset = int(abs(math.sin(time_seconds * 4)) * 55)
        squash = max(0.4, 1.0 - jump_offset / 70.0)
    draw_cartoon_shadow(draw, char_x, shadow_y, width=130, height=26, squash_factor=squash)

    # Draw Character
    char_func(draw, char_x, char_y, action, time_seconds)

    # Action-Specific Cartoon FX Particles (music notes, walk dust, thought lightbulb, wave sparkles)
    draw_cartoon_fx(draw, char_x, char_y, action, time_seconds)

    # 3. Scene Title Sticker Badge (Top-Left)
    title_text = getattr(scene, "title", "AfrikLingo Story")
    title_font = load_font(26, bold=True)
    box_w = max(380, len(title_text) * 16 + 80)
    draw.rounded_rectangle((38, 28, 38 + box_w, 88), radius=16, fill="#0F172A")
    draw.rounded_rectangle((35, 25, 35 + box_w, 85), radius=16, fill="#FFFFFF", outline="#F59E0B", width=3)
    draw.text((55, 38), f"★ {title_text}", font=title_font, fill="#1E293B")

    # 4. Target Vocabulary Badges (Top-Right)
    vocab_list = getattr(scene, "vocabulary", [])
    if vocab_list:
        vocab_font = load_font(20, bold=True)
        vy = 25
        for item in vocab_list[:2]:
            v_box_w = len(item) * 13 + 60
            vx = WIDTH - v_box_w - 35
            draw.rounded_rectangle((vx + 3, vy + 3, vx + v_box_w + 3, vy + 51), radius=14, fill="#0F172A")
            draw.rounded_rectangle((vx, vy, vx + v_box_w, vy + 48), radius=14, fill="#1E293B", outline="#FBBF24", width=2)
            draw.text((vx + 18, vy + 12), f"💡 {item}", font=vocab_font, fill="#FEF08A")
            vy += 58

    # 5. Dynamic Audio-Following Subtitles Banner (Bottom-Center)
    raw_sub = getattr(scene, "subtitle", "") or getattr(scene, "narration", "")
    if raw_sub:
        timeline = getattr(scene, "_cached_timeline", None)
        cached_sub = getattr(scene, "_cached_raw_sub", None)
        cached_dur = getattr(scene, "_cached_dur", None)

        if timeline is None or cached_sub != raw_sub or cached_dur != duration:
            char_speaker = getattr(scene, "character", "juma")
            timeline = SceneSubtitleTimeline(raw_sub, duration, default_speaker=char_speaker)
            setattr(scene, "_cached_timeline", timeline)
            setattr(scene, "_cached_raw_sub", raw_sub)
            setattr(scene, "_cached_dur", duration)

        sub_font = load_font(25, bold=True)
        badge_font = load_font(18, bold=True)

        draw_audio_following_subtitles(
            draw=draw,
            timeline=timeline,
            time_seconds=time_seconds,
            duration=duration,
            width=WIDTH,
            height=HEIGHT,
            font=sub_font,
            badge_font=badge_font,
        )

    return image