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
    Draws a fluffy cartoon cloud.
    """
    color = "#FFFFFF"
    r = int(28 * scale)
    draw.ellipse((x, y + r // 2, x + int(120 * scale), y + int(60 * scale)), fill=color)
    draw.ellipse((x + int(20 * scale), y, x + int(70 * scale), y + int(50 * scale)), fill=color)
    draw.ellipse((x + int(55 * scale), y - int(10 * scale), x + int(105 * scale), y + int(50 * scale)), fill=color)


def draw_bird_silhouette(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 15):
    """
    Draws a silhouetted bird flying in the distance.
    """
    color = "#2D3748"
    draw.arc((x - size, y - size // 2, x, y + size // 2), start=180, end=360, fill=color, width=2)
    draw.arc((x, y - size // 2, x + size, y + size // 2), start=180, end=360, fill=color, width=2)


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

    # Warm sun
    draw.ellipse((1040, 50, 1160, 170), fill="#FFD152")
    draw.ellipse((1055, 65, 1145, 155), fill="#FFE484")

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

    # Distant birds
    draw_bird_silhouette(draw, 420, 150, size=14)
    draw_bird_silhouette(draw, 460, 135, size=11)
    draw_bird_silhouette(draw, 500, 155, size=13)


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

    # Flying birds in sunset
    draw_bird_silhouette(draw, 400, 220, size=15)
    draw_bird_silhouette(draw, 440, 205, size=12)


def draw_market(draw: ImageDraw.ImageDraw, t: float = 0.0):
    # African Open Market with colorful fabric canopies and fruit baskets
    draw.rectangle((0, 0, WIDTH, 420), fill="#64B5F6")
    draw.rectangle((0, 420, WIDTH, HEIGHT), fill="#D7CCC8")

    # Sun
    draw.ellipse((90, 50, 190, 150), fill="#FDD835")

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

    # Sun
    draw.ellipse((1080, 50, 1190, 160), fill="#FFCA28")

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
    Renders Juma - young African boy hero with warm skin tone and colorful attire.
    """
    skin_tone = "#784A30"
    hair_color = "#1F1511"
    shirt_color = "#F39C12"
    pattern_color = "#D35400"
    shorts_color = "#2C3E50"

    # Natural bobbing and breathing motion
    bob = int(6 * math.sin(t * 6)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2))
    if action == "jump":
        jump_h = int(abs(math.sin(t * 4)) * 45)
        y -= jump_h
    else:
        y += bob

    # Walking leg strides
    leg_offset = int(18 * math.sin(t * 7)) if action == "walk" else 0

    # Legs & Shoes
    draw.line((x - 20, y + 120, x - 28 + leg_offset, y + 175), fill=skin_tone, width=18)
    draw.line((x + 20, y + 120, x + 28 - leg_offset, y + 175), fill=skin_tone, width=18)
    # Shorts
    draw.rounded_rectangle((x - 42, y + 95, x + 42, y + 130), radius=6, fill=shorts_color)
    # Shoes
    draw.ellipse((x - 52 + leg_offset, y + 165, x - 14 + leg_offset, y + 185), fill="#212121")
    draw.ellipse((x + 14 - leg_offset, y + 165, x + 52 - leg_offset, y + 185), fill="#212121")

    # Body & Patterned Shirt
    draw.rounded_rectangle((x - 48, y + 35, x + 48, y + 105), radius=16, fill=shirt_color)
    # Decorative dashiki shirt pattern
    draw.polygon([(x - 20, y + 35), (x, y + 70), (x + 20, y + 35)], fill=pattern_color)
    draw.line((x, y + 70, x, y + 105), fill=pattern_color, width=4)

    # Arms and actions
    if action == "wave":
        wave_angle = math.sin(t * 8) * 20
        draw.line((x + 40, y + 55, x + 75 + int(wave_angle), y + 10), fill=skin_tone, width=16)
        draw.ellipse((x + 65 + int(wave_angle), y - 2, x + 88 + int(wave_angle), y + 22), fill=skin_tone)
        # Left arm relaxed
        draw.line((x - 40, y + 55, x - 65, y + 95), fill=skin_tone, width=16)
    elif action == "talk":
        talk_gesture = int(math.sin(t * 5) * 8)
        draw.line((x + 40, y + 55, x + 70, y + 60 + talk_gesture), fill=skin_tone, width=16)
        draw.line((x - 40, y + 55, x - 65, y + 90), fill=skin_tone, width=16)
    elif action == "dance":
        draw.line((x + 40, y + 55, x + 75, y + 20 + int(math.sin(t * 8) * 15)), fill=skin_tone, width=16)
        draw.line((x - 40, y + 55, x - 75, y + 20 - int(math.sin(t * 8) * 15)), fill=skin_tone, width=16)
    elif action == "point":
        draw.line((x + 40, y + 55, x + 85, y + 35), fill=skin_tone, width=16)
        draw.ellipse((x + 80, y + 28, x + 98, y + 46), fill=skin_tone)
        draw.line((x - 40, y + 55, x - 65, y + 95), fill=skin_tone, width=16)
    elif action == "think":
        draw.line((x + 40, y + 55, x + 35, y + 10), fill=skin_tone, width=16)
        draw.line((x - 40, y + 55, x - 65, y + 95), fill=skin_tone, width=16)
        # Thought bubble
        draw.ellipse((x + 60, y - 60, x + 80, y - 45), fill="#FFFFFF")
        draw.ellipse((x + 85, y - 90, x + 130, y - 55), fill="#FFFFFF")
        draw.text((x + 98, y - 82), "...", font=load_font(18, bold=True), fill="#2C3E50")
    else:  # idle / walk
        draw.line((x - 40, y + 55, x - 65 - leg_offset, y + 95), fill=skin_tone, width=16)
        draw.line((x + 40, y + 55, x + 65 + leg_offset, y + 95), fill=skin_tone, width=16)

    # Head and Hair
    draw.ellipse((x - 44, y - 55, x + 44, y + 40), fill=skin_tone)
    draw.ellipse((x - 46, y - 65, x + 46, y - 22), fill=hair_color)

    # Blinking Eyes
    is_blinking = (t % 3.5) < 0.15
    if is_blinking:
        draw.line((x - 25, y - 10, x - 10, y - 10), fill="#1F1511", width=3)
        draw.line((x + 10, y - 10, x + 25, y - 10), fill="#1F1511", width=3)
    else:
        draw.ellipse((x - 26, y - 18, x - 11, y - 3), fill="white")
        draw.ellipse((x + 11, y - 18, x + 26, y - 3), fill="white")
        draw.ellipse((x - 21, y - 14, x - 13, y - 6), fill="#212121")
        draw.ellipse((x + 14, y - 14, x + 22, y - 6), fill="#212121")

    # Animated Mouth (Opens & Closes when talking)
    if action == "talk":
        mouth_open = int(abs(math.sin(t * 11)) * 12) + 4
        draw.ellipse((x - 14, y + 8, x + 14, y + 8 + mouth_open), fill="#800020")
        draw.arc((x - 12, y + 8, x + 12, y + 14), start=0, end=180, fill="white", width=2)
    else:
        # Happy smile
        draw.arc((x - 18, y - 2, x + 18, y + 22), start=0, end=180, fill="#3E2723", width=4)


def draw_amina_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Amina - young African girl with colorful headwrap (gele) and vibrant dress.
    """
    skin_tone = "#7B4B2E"
    wrap_color = "#00897B"  # Teal headwrap
    dress_color = "#E91E63"  # Vibrant pink/coral
    pattern_color = "#FFD54F"

    bob = int(6 * math.sin(t * 6)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2))
    if action == "jump":
        y -= int(abs(math.sin(t * 4)) * 45)
    else:
        y += bob

    leg_offset = int(18 * math.sin(t * 7)) if action == "walk" else 0

    # Legs & Shoes
    draw.line((x - 16, y + 130, x - 22 + leg_offset, y + 175), fill=skin_tone, width=16)
    draw.line((x + 16, y + 130, x + 22 - leg_offset, y + 175), fill=skin_tone, width=16)
    draw.ellipse((x - 42 + leg_offset, y + 168, x - 10 + leg_offset, y + 186), fill="#C2185B")
    draw.ellipse((x + 10 - leg_offset, y + 168, x + 42 - leg_offset, y + 186), fill="#C2185B")

    # Traditional African Patterned Dress (A-line flare)
    draw.polygon([
        (x - 35, y + 45), (x + 35, y + 45),
        (x + 55, y + 135), (x - 55, y + 135)
    ], fill=dress_color)
    # Pattern band
    draw.rectangle((x - 52, y + 100, x + 52, y + 115), fill=pattern_color)

    # Arms
    if action == "wave":
        wave_angle = math.sin(t * 8) * 20
        draw.line((x + 35, y + 55, x + 70 + int(wave_angle), y + 12), fill=skin_tone, width=15)
        draw.line((x - 35, y + 55, x - 60, y + 95), fill=skin_tone, width=15)
    elif action == "talk":
        draw.line((x + 35, y + 55, x + 65, y + 60), fill=skin_tone, width=15)
        draw.line((x - 35, y + 55, x - 60, y + 95), fill=skin_tone, width=15)
    else:
        draw.line((x - 35, y + 55, x - 58 - leg_offset, y + 95), fill=skin_tone, width=15)
        draw.line((x + 35, y + 55, x + 58 + leg_offset, y + 95), fill=skin_tone, width=15)

    # Head
    draw.ellipse((x - 42, y - 50, x + 42, y + 40), fill=skin_tone)

    # Beautiful African Gele / Headwrap
    draw.ellipse((x - 52, y - 75, x + 52, y - 20), fill=wrap_color)
    draw.polygon([(x - 45, y - 60), (x, y - 90), (x + 45, y - 60)], fill=pattern_color)

    # Eyes & Smile
    is_blinking = (t % 3.5) < 0.15
    if is_blinking:
        draw.line((x - 24, y - 8, x - 10, y - 8), fill="#1F1511", width=3)
        draw.line((x + 10, y - 8, x + 24, y - 8), fill="#1F1511", width=3)
    else:
        draw.ellipse((x - 25, y - 16, x - 10, y - 2), fill="white")
        draw.ellipse((x + 10, y - 16, x + 25, y - 2), fill="white")
        draw.ellipse((x - 20, y - 13, x - 13, y - 5), fill="#212121")
        draw.ellipse((x + 14, y - 13, x + 21, y - 5), fill="#212121")

    # Mouth
    if action == "talk":
        mouth_open = int(abs(math.sin(t * 11)) * 12) + 4
        draw.ellipse((x - 13, y + 8, x + 13, y + 8 + mouth_open), fill="#800020")
    else:
        draw.arc((x - 17, y, x + 17, y + 22), start=0, end=180, fill="#3E2723", width=4)


def draw_elder_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Wise Elder / Storyteller ("Babu") with dignified tunic and walking staff.
    """
    skin_tone = "#6D4128"
    tunic_color = "#ECEFF1"
    trim_color = "#B71C1C"

    bob = int(3 * math.sin(t * 2))
    y += bob

    # Walking Staff
    draw.line((x + 65, y - 40, x + 65, y + 175), fill="#5D4037", width=10)

    # Long Tunic
    draw.polygon([(x - 45, y + 35), (x + 45, y + 35), (x + 60, y + 165), (x - 60, y + 165)], fill=tunic_color)
    draw.line((x, y + 35, x, y + 165), fill=trim_color, width=6)

    # Arms
    draw.line((x + 35, y + 55, x + 65, y + 60), fill=skin_tone, width=16)  # Holding staff
    draw.line((x - 35, y + 55, x - 65, y + 90), fill=skin_tone, width=16)

    # Head with grey beard
    draw.ellipse((x - 42, y - 50, x + 42, y + 40), fill=skin_tone)
    # Grey beard
    draw.ellipse((x - 30, y + 10, x + 30, y + 50), fill="#CFD8DC")

    # Eyes & Smile
    draw.ellipse((x - 24, y - 12, x - 11, y - 1), fill="white")
    draw.ellipse((x + 11, y - 12, x + 24, y - 1), fill="white")
    draw.ellipse((x - 19, y - 9, x - 13, y - 3), fill="#212121")
    draw.ellipse((x + 14, y - 9, x + 20, y - 3), fill="#212121")
    draw.arc((x - 16, y + 5, x + 16, y + 25), start=0, end=180, fill="#3E2723", width=4)


def draw_lion_character(draw: ImageDraw.ImageDraw, x: int, y: int, action: str, t: float):
    """
    Renders Simba - friendly cartoon lion mascot.
    """
    fur_color = "#F39C12"
    mane_color = "#795548"

    bob = int(6 * math.sin(t * 6)) if action in ["walk", "dance"] else int(3 * math.sin(t * 2))
    y += bob

    # Fluffy Mane
    draw.ellipse((x - 75, y - 75, x + 75, y + 65), fill=mane_color)

    # Body
    draw.rounded_rectangle((x - 50, y + 25, x + 50, y + 145), radius=22, fill=fur_color)
    # Paws
    draw.ellipse((x - 55, y + 135, x - 15, y + 165), fill=fur_color)
    draw.ellipse((x + 15, y + 135, x + 55, y + 165), fill=fur_color)

    # Head
    draw.ellipse((x - 50, y - 50, x + 50, y + 40), fill=fur_color)
    # Cute round ears
    draw.ellipse((x - 55, y - 65, x - 25, y - 35), fill=mane_color)
    draw.ellipse((x + 25, y - 65, x + 55, y - 35), fill=mane_color)

    # Eyes
    draw.ellipse((x - 26, y - 15, x - 10, y + 1), fill="white")
    draw.ellipse((x + 10, y - 15, x + 26, y + 1), fill="white")
    draw.ellipse((x - 20, y - 11, x - 13, y - 3), fill="#212121")
    draw.ellipse((x + 14, y - 11, x + 21, y - 3), fill="#212121")

    # Cute nose and whiskers
    draw.polygon([(x - 10, y + 8), (x + 10, y + 8), (x, y + 18)], fill="#4E342E")
    draw.line((x - 12, y + 15, x - 35, y + 10), fill="#212121", width=2)
    draw.line((x + 12, y + 15, x + 35, y + 10), fill="#212121", width=2)

    # Smile
    draw.arc((x - 14, y + 12, x + 14, y + 28), start=0, end=180, fill="#212121", width=3)


CHARACTER_RENDERERS = {
    "juma": draw_juma_character,
    "amina": draw_amina_character,
    "kofi": draw_juma_character,
    "zola": draw_amina_character,
    "elder": draw_elder_character,
    "babu": draw_elder_character,
    "lion": draw_lion_character,
    "simba": draw_lion_character,
}


# ==============================================================================
# MAIN FRAME RENDERER
# ==============================================================================

def render_frame(scene, time_seconds: float, duration: float) -> Image.Image:
    """
    Renders a complete cartoon frame including background, character, animations,
    educational vocabulary badges, and burned-in subtitles.
    """
    image = Image.new("RGB", (WIDTH, HEIGHT), "#FFFFFF")
    draw = ImageDraw.Draw(image)

    # 1. Background
    bg_name = getattr(scene, "background", "village").lower()
    bg_func = BACKGROUND_RENDERERS.get(bg_name, draw_village)
    bg_func(draw, time_seconds)

    # 2. Character Rendering
    char_name = getattr(scene, "character", "juma").lower()
    char_func = CHARACTER_RENDERERS.get(char_name, draw_juma_character)
    action = getattr(scene, "action", "talk").lower()

    # Gentle camera/character movement across frame
    char_x = int(WIDTH * 0.42 + 15 * math.sin(time_seconds * 0.7))
    char_y = 390
    char_func(draw, char_x, char_y, action, time_seconds)

    # 3. Scene Title Badge (Top-Left)
    title_text = getattr(scene, "title", "AfrikLingo Story")
    title_font = load_font(26, bold=True)
    box_w = max(380, len(title_text) * 16 + 80)
    draw.rounded_rectangle((35, 25, 35 + box_w, 85), radius=15, fill="#FFFFFF")
    draw.rounded_rectangle((35, 25, 35 + box_w, 85), radius=15, outline="#E67E22", width=3)
    draw.text((55, 40), f"★ {title_text}", font=title_font, fill="#1A365D")

    # 4. Target Vocabulary Badges (Top-Right)
    vocab_list = getattr(scene, "vocabulary", [])
    if vocab_list:
        vocab_font = load_font(20, bold=True)
        vy = 25
        for item in vocab_list[:2]:  # Show up to 2 key vocabulary terms
            v_box_w = len(item) * 13 + 60
            vx = WIDTH - v_box_w - 35
            draw.rounded_rectangle((vx, vy, vx + v_box_w, vy + 48), radius=14, fill="#1A202C")
            draw.rounded_rectangle((vx, vy, vx + v_box_w, vy + 48), radius=14, outline="#F6AD55", width=2)
            draw.text((vx + 18, vy + 12), f"💡 {item}", font=vocab_font, fill="#FEFCBF")
            vy += 56

    # 5. Burned-in Subtitles Banner (Bottom-Center)
    subtitle_text = getattr(scene, "subtitle", "")
    if subtitle_text:
        subtitle_lines = textwrap.wrap(subtitle_text, width=62)
        line_height = 36
        box_h = 35 + line_height * len(subtitle_lines)
        box_y1 = HEIGHT - box_h - 25
        box_y2 = HEIGHT - 25

        # Elegant translucent dark pill container
        draw.rounded_rectangle((80, box_y1, WIDTH - 80, box_y2), radius=18, fill="#111827")
        draw.rounded_rectangle((80, box_y1, WIDTH - 80, box_y2), radius=18, outline="#4B5563", width=2)

        sub_font = load_font(25, bold=True)
        text_y = box_y1 + 18
        for line in subtitle_lines:
            draw_centered_text(draw, line, text_y, sub_font, "#F9FAFB")
            text_y += line_height

    return image