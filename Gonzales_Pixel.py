"""Pixel-art toolkit shared by every UI module.

- Palette: the colour tokens of the whole game.
- PixelFont: loads the bundled bitmap font (public/fonts/PyPaytPixel.ttf).
- PixelGrid: paints rectangles on a tiny grid, auto-outlines it, turns it into a QImage.
- OperationCatalog: display data (icon, colour, time) for every math operation.

UI only: nothing in here touches the game logic.
"""
from dataclasses import dataclass
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter

ROOT = Path(__file__).resolve().parent
FONT_PATH = ROOT / "public" / "fonts" / "PyPaytPixel.ttf"
UI_ASSET_DIR = ROOT / "public" / "assets" / "ui"


class Palette:
    VOID = "#0b0814"
    NIGHT = "#14101f"
    PANEL = "#221a36"
    PANEL_LIGHT = "#34285a"
    PANEL_EDGE = "#5b4a8f"
    TEXT = "#f4f0e6"
    MUTED = "#a396c9"
    GOLD = "#ffcc33"
    GOLD_DARK = "#b8860b"
    P1 = "#3ec6ff"
    P1_DARK = "#1a6fa3"
    P2 = "#ff4d6d"
    P2_DARK = "#a3213a"
    GREEN = "#5ee05e"
    GREEN_DARK = "#2e8b2e"
    RED = "#ff3b3b"
    OUTLINE = "#120c1c"


class PixelFont:
    """Loads the pixel font once. Pixel sizes that are multiples of 10 render perfectly crisp."""

    _family = None

    @classmethod
    def family(cls):
        if cls._family is None:
            cls._family = cls._load()
        return cls._family

    @staticmethod
    def _load():
        if not FONT_PATH.exists():
            return "Consolas"
        font_id = QFontDatabase.addApplicationFont(str(FONT_PATH))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        return families[0] if families else "Consolas"

    @classmethod
    def font(cls, pixel_size=20):
        font = QFont(cls.family())
        font.setPixelSize(max(10, int(pixel_size)))
        font.setStyleStrategy(QFont.NoAntialias)
        font.setHintingPreference(QFont.PreferNoHinting)
        return font

    @staticmethod
    def crisp_size(available_px, minimum=10, maximum=80):
        """Largest multiple of 10 that fits the available pixel height."""
        size = int(available_px) // 10 * 10
        return max(minimum, min(maximum, size))


class PixelGrid:
    """A tiny canvas of colour cells. Shapes are drawn as rectangles, then outlined."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.cells = [[None] * width for _ in range(height)]

    def rect(self, x, y, w, h, color):
        for row in range(max(0, y), min(self.height, y + h)):
            for col in range(max(0, x), min(self.width, x + w)):
                self.cells[row][col] = color

    def dot(self, x, y, color):
        self.rect(x, y, 1, 1, color)

    def pattern(self, x, y, rows, color):
        """Stamps an ASCII pattern ('#' = filled) at x, y."""
        for dy, row in enumerate(rows):
            for dx, char in enumerate(row):
                if char == "#":
                    self.dot(x + dx, y + dy, color)

    def outline(self, color=Palette.OUTLINE):
        filled = [[cell is not None for cell in row] for row in self.cells]
        for y in range(self.height):
            for x in range(self.width):
                if filled[y][x]:
                    continue
                neighbours = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                if any(0 <= nx < self.width and 0 <= ny < self.height and filled[ny][nx]
                       for nx, ny in neighbours):
                    self.cells[y][x] = color
        return self

    def to_image(self):
        image = QImage(self.width, self.height, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        for y, row in enumerate(self.cells):
            for x, color in enumerate(row):
                if color is not None:
                    image.setPixelColor(x, y, QColor(color))
        return image


def scale_image(image, factor):
    """Nearest-neighbour upscale: keeps every pixel sharp."""
    return image.scaled(image.width() * factor, image.height() * factor,
                        Qt.IgnoreAspectRatio, Qt.FastTransformation)


def shade(color, factor):
    """factor < 1 darkens, > 1 lightens."""
    c = QColor(color)
    if factor >= 1:
        return c.lighter(int(factor * 100)).name()
    return c.darker(int(100 / factor)).name()


@dataclass(frozen=True)
class OperationStyle:
    widget_name: str
    title: str
    color: str
    seconds: int
    icon: tuple

    @property
    def difficulty(self):
        return {30: "EASY", 40: "NORMAL"}.get(self.seconds, "HARD")


class OperationCatalog:
    """Display data for the 12 operation radio buttons the logic already knows by name."""

    STYLES = (
        OperationStyle("rb1_3", "ADDITION", "#3ddc84", 30, (
            "...###...", "...###...", "...###...", "#########", "#########",
            "#########", "...###...", "...###...", "...###...")),
        OperationStyle("rb2_3", "SUBTRACTION", "#4ea8de", 30, (
            ".........", ".........", ".........", "#########", "#########",
            "#########", ".........", ".........", ".........")),
        OperationStyle("rb3_3", "MULTIPLICATION", "#ff9f1c", 40, (
            "##.....##", "###...###", ".###.###.", "..#####..", "...###...",
            "..#####..", ".###.###.", "###...###", "##.....##")),
        OperationStyle("rb4_3", "DIVISION", "#f15bb5", 40, (
            "...###...", "...###...", ".........", "#########", "#########",
            ".........", "...###...", "...###...", ".........")),
        OperationStyle("rb5_3", "SQUARE ROOT", "#9b5de5", 40, (
            "....#####", "....#....", "....#....", "#...#....", "##..#....",
            ".#.#.....", ".###.....", "..#......", ".........")),
        OperationStyle("rb7_3", "ALGEBRA", "#00bbf9", 40, (
            "....#....", ".#######.", ".#..#..#.", "#.#.#.#.#", "#.#.#.#.#",
            "###.#.###", "....#....", "..#####..", ".........")),
        OperationStyle("rb6_3", "CALCULUS", "#ef476f", 60, (
            ".....##..", "....#..#.", "....#....", "....#....", "....#....",
            "....#....", "....#....", ".#..#....", "..##.....")),
        OperationStyle("rb8_5", "STATISTICS", "#06d6a0", 60, (
            ".......##", ".......##", "....##.##", "....##.##", ".##.##.##",
            ".##.##.##", ".##.##.##", "#########", ".........")),
        OperationStyle("rb9", "FACTORIAL", "#ffd166", 60, (
            "...###...", "...###...", "...###...", "...###...", "...###...",
            ".........", "...###...", "...###...", ".........")),
        OperationStyle("rb10", "PHYSICS", "#e63946", 60, (
            "....#....", "....##...", ".###.###.", "#########", "#########",
            "#########", ".#######.", "..##.##..", ".........")),
        OperationStyle("rb4_5", "GEOMETRY", "#8ac926", 60, (
            "....#....", "...#.#...", "...#.#...", "..#...#..", "..#...#..",
            ".#.....#.", ".#.....#.", "#########", ".........")),
        OperationStyle("rb12", "LOGARITHM", "#4cc9f0", 60, (
            "#........", "#.....###", "#...##...", "#..#.....", "#.#......",
            "#.#......", "##.......", "#########", ".........")),
    )

    @classmethod
    def by_widget(cls, widget_name):
        return next(style for style in cls.STYLES if style.widget_name == widget_name)

    @staticmethod
    def icon_image(style):
        """13x13 tile: coloured block, white glyph with a drop shadow, pixel outline."""
        grid = PixelGrid(15, 15)
        grid.rect(1, 1, 13, 13, style.color)
        grid.rect(1, 1, 13, 1, shade(style.color, 1.35))
        grid.rect(1, 1, 1, 13, shade(style.color, 1.2))
        grid.rect(1, 13, 13, 1, shade(style.color, 0.6))
        grid.rect(13, 1, 1, 13, shade(style.color, 0.7))
        grid.pattern(4, 4, style.icon, shade(style.color, 0.45))
        grid.pattern(3, 3, style.icon, "#ffffff")
        return grid.outline().to_image()


def ensure_arrow_asset():
    """Writes the dropdown arrow used by the QComboBox stylesheet; returns a stylesheet-safe path."""
    path = UI_ASSET_DIR / "arrow_down.png"
    if not path.exists():
        UI_ASSET_DIR.mkdir(parents=True, exist_ok=True)
        grid = PixelGrid(9, 6)
        grid.pattern(0, 0, ("#########", ".#######.", "..#####..", "...###...", "....#....", "........."),
                     Palette.GOLD)
        scale_image(grid.to_image(), 2).save(str(path))
    return path.as_posix()


def paint_pixel_frame(painter: QPainter, rect, fill, edge=Palette.PANEL_EDGE, unit=3, highlight=None):
    """Chunky 'notched corner' frame used by panels and cards."""
    r = rect.adjusted(0, 0, -1, -1)
    u = unit
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(Palette.OUTLINE))
    painter.drawRect(r.left() + u, r.top(), r.width() - 2 * u + 1, r.height() + 1)
    painter.drawRect(r.left(), r.top() + u, r.width() + 1, r.height() - 2 * u + 1)
    painter.setBrush(QColor(edge))
    painter.drawRect(r.left() + u, r.top() + u, r.width() - 2 * u + 1, r.height() - 2 * u + 1)
    painter.setBrush(QColor(fill))
    painter.drawRect(r.left() + 2 * u, r.top() + 2 * u, r.width() - 4 * u + 1, r.height() - 4 * u + 1)
    if highlight:
        painter.setBrush(QColor(highlight))
        painter.drawRect(r.left() + 2 * u, r.top() + 2 * u, r.width() - 4 * u + 1, u)


class LogoArt:
    """The Py-Payt emblem: a versus shield (P1 blue / P2 red) with crossed swords and 'Py'."""

    GAME_NAME = "PY-PAYT"
    LETTER_P = ("###.", "#..#", "#..#", "###.", "#...", "#...", "#...")
    LETTER_Y = ("#..#", "#..#", "#..#", ".###", "...#", "###.")
    ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)

    @staticmethod
    def _shield_span(y, inset=0):
        if y < 2 + inset or y > 29 - inset:
            return None
        left, right = 4, 27
        if y == 2:
            left, right = 6, 25
        if y >= 19:
            shrink = int((y - 18) * 1.15)
            left, right = 4 + shrink, 27 - shrink
        left, right = left + inset, right - inset
        return (left, right) if left <= right else None

    @classmethod
    def emblem_grid(cls):
        grid = PixelGrid(32, 32)
        for i in range(7):                                   # crossed swords behind the shield
            grid.dot(1 + i, 1 + i, "#e8f1ff")
            grid.dot(30 - i, 1 + i, "#e8f1ff")
        for x, y in ((6, 8), (8, 6), (25, 8), (23, 6)):
            grid.dot(x, y, Palette.GOLD)
        for y in range(32):
            span = cls._shield_span(y)
            if span:
                grid.rect(span[0], y, span[1] - span[0] + 1, 1, Palette.GOLD)
            inner = cls._shield_span(y, inset=2)
            if inner:
                left, right = inner
                grid.rect(left, y, 16 - left, 1, Palette.P1_DARK if y > 16 else Palette.P1)
                grid.rect(16, y, right - 15, 1, Palette.P2_DARK if y > 16 else Palette.P2)
        grid.rect(7, 4, 18, 1, "#ffffff")                    # top shine
        for pattern, x0, y0 in ((cls.LETTER_P, 7, 7), (cls.LETTER_Y, 17, 11)):
            for dy, row in enumerate(pattern):
                for dx, ch in enumerate(row):
                    if ch == "#":
                        grid.rect(x0 + dx * 2 + 1, y0 + dy * 2 + 1, 2, 2, Palette.OUTLINE)
            for dy, row in enumerate(pattern):
                for dx, ch in enumerate(row):
                    if ch == "#":
                        grid.rect(x0 + dx * 2, y0 + dy * 2, 2, 2, "#ffffff")
        grid.pattern(14, 0, ("..#..", ".###.", "#####", ".###.", "..#.."), Palette.GOLD)
        return grid.outline()

    @classmethod
    def emblem_image(cls, scale=1):
        return scale_image(cls.emblem_grid().to_image(), scale)

    @classmethod
    def icon(cls):
        from PyQt5.QtGui import QIcon, QPixmap
        icon = QIcon()
        base = cls.emblem_grid().to_image()
        for size in cls.ICON_SIZES:
            icon.addPixmap(QPixmap.fromImage(
                base.scaled(size, size, Qt.IgnoreAspectRatio, Qt.FastTransformation)))
        return icon


def pixel_text_image(text, color=Palette.GOLD, shadow=Palette.GOLD_DARK, outline=Palette.OUTLINE):
    """Renders text at 1 font-pixel = 1 image-pixel, adds a 3D shadow and a clean pixel outline.
    Scale the result with scale_image() for big, perfectly crisp logo text."""
    from PyQt5.QtGui import QFontMetrics
    font = PixelFont.font(10)
    metrics = QFontMetrics(font)
    w, h = metrics.horizontalAdvance(text) + 4, metrics.height() + 4
    raw = QImage(w, h, QImage.Format_ARGB32)
    raw.fill(Qt.transparent)
    painter = QPainter(raw)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(2, 2 + metrics.ascent(), text)
    painter.end()
    lit = [(x, y) for y in range(h) for x in range(w) if raw.pixelColor(x, y).alpha() > 128]
    grid = PixelGrid(w, h + 1)
    for x, y in lit:
        grid.dot(x, y + 1, shadow)
    for x, y in lit:
        grid.dot(x, y, color)
    for x, y in lit:                      # top highlight on each glyph stroke
        if (x, y - 1) not in lit and y > 0:
            grid.dot(x, y, shade(color, 1.3))
    return grid.outline(outline).to_image()
