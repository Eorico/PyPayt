"""Pixel-styled Qt widgets.

Every widget the logic talks to keeps the method it expects (setText / text / clear /
isChecked / clicked / setEnabled), so Gonzales_Logic_Code.py works unchanged; the widgets
just *draw* that state as a game HUD.
"""
from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetrics, QImage, QPainter
from PyQt5.QtWidgets import (QAbstractButton, QFrame, QLabel, QPushButton, QRadioButton,
                             QSizePolicy, QWidget)

from Gonzales_Characters import SPRITE_H, SPRITE_W
from Gonzales_Pixel import (LogoArt, OperationCatalog, Palette, PixelFont, PixelGrid, ensure_arrow_asset,
                            paint_pixel_frame, pixel_text_image, scale_image, shade)


# ---------------------------------------------------------------------------
# Responsive typography
# ---------------------------------------------------------------------------
class UiScaler(QObject):
    """Watches the main window size and switches every registered label between two sizes."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.labels = []
        self.large = None
        window.installEventFilter(self)

    def register(self, label, compact_px, large_px):
        self.labels.append((label, compact_px, large_px))
        label.setFont(PixelFont.font(large_px if self.large else compact_px))
        return label

    def eventFilter(self, obj, event):
        if obj is self.window and event.type() == QEvent.Resize:
            large = self.window.width() >= 1250 and self.window.height() >= 780
            if large != self.large:
                self.large = large
                for label, compact_px, large_px in self.labels:
                    label.setFont(PixelFont.font(large_px if large else compact_px))
        return False


def pixel_label(text="", px=20, color=Palette.TEXT, align=Qt.AlignLeft | Qt.AlignVCenter, parent=None):
    label = QLabel(text, parent)
    label.setFont(PixelFont.font(px))
    label.setAlignment(align)
    label.setStyleSheet(f"color: {color}; background: transparent;")
    return label


def draw_text_shadowed(painter, rect, flags, text, color, shadow=Palette.OUTLINE, offset=2):
    painter.setPen(QColor(shadow))
    painter.drawText(rect.translated(offset, offset), flags, text)
    painter.setPen(QColor(color))
    painter.drawText(rect, flags, text)


def fitting_font(text, width, height, maximum=40, minimum=10):
    """Largest crisp pixel font (multiple of 10) whose single line fits inside width x height."""
    size = PixelFont.crisp_size(height, minimum, maximum)
    while size > minimum:
        metrics = QFontMetrics(PixelFont.font(size))
        if metrics.horizontalAdvance(text) <= width and metrics.height() <= height:
            break
        size -= 10
    return PixelFont.font(size)


# ---------------------------------------------------------------------------
# Buttons
# ---------------------------------------------------------------------------
class PixelButton(QPushButton):
    VARIANTS = {
        "gold": (Palette.GOLD, Palette.OUTLINE),
        "p1": (Palette.P1, Palette.OUTLINE),
        "p2": (Palette.P2, Palette.TEXT),
        "green": (Palette.GREEN, Palette.OUTLINE),
        "neutral": (Palette.PANEL_EDGE, Palette.TEXT),
        "danger": (Palette.RED, Palette.TEXT),
    }

    def __init__(self, text="", variant="neutral", parent=None, min_height=44):
        super().__init__(text, parent)
        self.variant = variant
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(min_height)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._hover = False

    def sizeHint(self):
        metrics = QFontMetrics(PixelFont.font(20))
        return QSize(metrics.horizontalAdvance(self.text()) + 48, max(self.minimumHeight(), 44))

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        base, text_color = self.VARIANTS.get(self.variant, self.VARIANTS["neutral"])
        if not self.isEnabled():
            base, text_color = "#3d3552", "#77708f"
        elif self._hover:
            base = shade(base, 1.15)
        pressed = self.isDown()
        depth = 4
        p = QPainter(self)
        r = self.rect()
        top = r.top() + (depth if pressed else 0)
        body = QRect(r.left(), top, r.width(), r.height() - depth)
        p.fillRect(QRect(r.left() + 2, r.top() + depth, r.width() - 4, r.height() - depth), QColor(Palette.OUTLINE))
        p.fillRect(body.adjusted(2, 0, -2, 0), QColor(Palette.OUTLINE))
        p.fillRect(body.adjusted(0, 2, 0, -2), QColor(Palette.OUTLINE))
        inner = body.adjusted(2, 2, -2, -2)
        p.fillRect(inner, QColor(base))
        p.fillRect(QRect(inner.left(), inner.top(), inner.width(), 2), QColor(shade(base, 1.35)))
        p.fillRect(QRect(inner.left(), inner.bottom() - 2, inner.width(), 3), QColor(shade(base, 0.7)))
        if self.hasFocus():
            p.fillRect(QRect(inner.left() + 4, inner.bottom() - 6, inner.width() - 8, 2), QColor(text_color))
        p.setFont(fitting_font(self.text(), inner.width() - 16, inner.height() - 6, maximum=30))
        p.setPen(QColor(text_color))
        p.drawText(inner, Qt.AlignCenter, self.text())


class OperationCard(QRadioButton):
    """A radio button drawn as a selectable 'stage' card with a pixel icon."""

    def __init__(self, widget_name, parent=None):
        super().__init__(parent)
        self.setObjectName(widget_name)
        self.style_data = OperationCatalog.by_widget(widget_name)
        self.setText(self.style_data.title.title())
        self.icon_image = OperationCatalog.icon_image(self.style_data)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(170, 64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._hover = False

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        return QSize(230, 76)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        style = self.style_data
        p = QPainter(self)
        lift = 2 if self._hover and self.isEnabled() else 0
        rect = self.rect().adjusted(0, 2 - lift, 0, -lift)
        edge = Palette.GOLD if self.isChecked() else (style.color if self._hover else Palette.PANEL_EDGE)
        fill = Palette.PANEL_LIGHT if (self.isChecked() or self._hover) else Palette.PANEL
        paint_pixel_frame(p, rect, fill, edge, unit=3, highlight=shade(fill, 1.25))

        inner = rect.adjusted(10, 8, -10, -8)
        icon_scale = max(2, min(5, inner.height() // 15))
        icon = scale_image(self.icon_image, icon_scale)
        icon_y = inner.top() + (inner.height() - icon.height()) // 2
        p.drawImage(inner.left(), icon_y, icon)

        text_rect = QRect(inner.left() + icon.width() + 10, inner.top(),
                          inner.width() - icon.width() - 10, inner.height())
        title_h = text_rect.height() * 0.55
        p.setFont(fitting_font(style.title, text_rect.width(), title_h, maximum=30))
        title_color = Palette.GOLD if self.isChecked() else Palette.TEXT
        draw_text_shadowed(p, QRect(text_rect.left(), text_rect.top(), text_rect.width(), int(title_h)),
                           Qt.AlignLeft | Qt.AlignBottom, style.title, title_color)
        tag = f"{style.seconds}s • {style.difficulty}"
        p.setFont(PixelFont.font(10 if text_rect.height() < 60 else 20))
        p.setPen(QColor(style.color))
        p.drawText(QRect(text_rect.left(), text_rect.top() + int(title_h) + 4, text_rect.width(),
                         text_rect.height() - int(title_h) - 4), Qt.AlignLeft | Qt.AlignTop, tag)
        if not self.isEnabled():
            p.fillRect(rect, QColor(11, 8, 20, 150))


# ---------------------------------------------------------------------------
# HUD widgets: the logic writes text into them, they render it as game graphics
# ---------------------------------------------------------------------------
class ValueLabel(QLabel):
    valueChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setText(self, text):
        changed = text != self.text()
        super().setText(text)
        if changed:
            self.valueChanged.emit(text)
        self.update()

    def int_value(self, default=0):
        try:
            return int(self.text().split("/")[0])
        except ValueError:
            return default


HEART_PATTERN = (".##.##.", "#######", "#######", ".#####.", "..###..", "...#...")


def heart_image(color=Palette.RED):
    grid = PixelGrid(9, 8)
    grid.pattern(1, 1, HEART_PATTERN, color)
    grid.dot(2, 2, "#ffffff")
    return grid.outline().to_image()


class HeartMeter(ValueLabel):
    """Shows the logic's heart count as pixel hearts. Shakes when a heart is lost."""

    def __init__(self, color=Palette.RED, mirrored=False, parent=None):
        super().__init__(parent)
        self.mirrored = mirrored
        self.heart = heart_image(color)
        self.empty = heart_image("#3d3552")
        self.setMinimumHeight(34)
        self.max_seen = 3
        self._shake = 0
        self._last = None
        self._shaker = QTimer(self)
        self._shaker.setInterval(40)
        self._shaker.timeout.connect(self._shake_step)
        self.valueChanged.connect(self._on_value)

    def _on_value(self, _text):
        value = self.int_value()
        if self._last is not None and value < self._last:
            self._shake = 8
            self._shaker.start()
        self.max_seen = max(self.max_seen, value)
        self._last = value

    def reset_scale(self):
        self.max_seen = max(3, self.int_value())

    def _shake_step(self):
        self._shake -= 1
        if self._shake <= 0:
            self._shaker.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        value = self.int_value()
        scale = max(2, min(4, self.height() // 9))
        icon_w = self.heart.width() * scale
        label = f"x{value}"
        font = PixelFont.font(20 if self.height() >= 30 else 10)
        p.setFont(font)
        label_w = QFontMetrics(font).horizontalAdvance("x00") + 6
        slots = max(1, min(self.max_seen, (self.width() - label_w) // (icon_w - scale)))
        jitter = (self._shake % 2) * 2 - 1 if self._shake else 0
        full, empty = scale_image(self.heart, scale), scale_image(self.empty, scale)
        y = (self.height() - full.height()) // 2
        for i in range(slots):
            image = full if i < value else empty
            x = i * (icon_w - scale)
            if self.mirrored:
                x = self.width() - x - icon_w
            p.drawImage(x + jitter * 2, y, image)
        text_x = slots * (icon_w - scale) + 4
        flags = Qt.AlignVCenter | (Qt.AlignRight if self.mirrored else Qt.AlignLeft)
        rect = QRect(text_x, 0, self.width() - text_x, self.height())
        if self.mirrored:
            rect = QRect(0, 0, self.width() - text_x, self.height())
        draw_text_shadowed(p, rect, flags, label, Palette.TEXT if value > 0 else Palette.RED)


class ScoreMeter(ValueLabel):
    """Renders 'score/target' as a segmented progress bar."""

    def __init__(self, color=Palette.GOLD, mirrored=False, parent=None):
        super().__init__(parent)
        self.color = color
        self.mirrored = mirrored
        self.setMinimumHeight(30)

    def values(self):
        try:
            score, target = self.text().split("/")
            return int(score), max(1, int(target))
        except ValueError:
            return 0, 10

    def paintEvent(self, event):
        score, target = self.values()
        p = QPainter(self)
        font = PixelFont.font(20 if self.height() >= 30 else 10)
        p.setFont(font)
        caption = f"{score}/{target}"
        caption_w = QFontMetrics(font).horizontalAdvance("00/00") + 10
        bar = QRect(0, 4, self.width() - caption_w, self.height() - 8)
        if self.mirrored:
            bar.moveLeft(caption_w)
        p.fillRect(bar, QColor(Palette.OUTLINE))
        inner = bar.adjusted(3, 3, -3, -3)
        gap = 2
        seg_w = (inner.width() - gap * (target - 1)) / target
        for i in range(target):
            index = target - 1 - i if self.mirrored else i
            x = inner.left() + int(index * (seg_w + gap))
            filled = i < min(score, target)
            color = QColor(self.color if filled else "#2c2442")
            p.fillRect(QRect(x, inner.top(), max(1, int(seg_w)), inner.height()), color)
            if filled:
                p.fillRect(QRect(x, inner.top(), max(1, int(seg_w)), 2), QColor(shade(self.color, 1.4)))
        text_rect = QRect(bar.right() + 8, 0, caption_w - 8, self.height())
        if self.mirrored:
            text_rect = QRect(0, 0, caption_w - 8, self.height())
        draw_text_shadowed(p, text_rect, Qt.AlignVCenter | (Qt.AlignRight if self.mirrored else Qt.AlignLeft),
                           caption, Palette.TEXT)


class TimerDisplay(ValueLabel):
    """Round countdown clock; turns red and pulses in the last 10 seconds."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(80, 56)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def sizeHint(self):
        return QSize(110, 64)

    def paintEvent(self, event):
        value = self.int_value()
        urgent = 0 < value <= 10
        p = QPainter(self)
        rect = self.rect().adjusted(2, 2, -2, -2)
        edge = Palette.RED if urgent else Palette.GOLD
        fill = "#3a0d16" if urgent and value % 2 else Palette.PANEL
        paint_pixel_frame(p, rect, fill, edge, unit=3)
        p.setFont(fitting_font(str(value), rect.width() - 20, rect.height() - 16, maximum=40))
        draw_text_shadowed(p, rect, Qt.AlignCenter, str(value), Palette.RED if urgent else Palette.TEXT)


class StatChip(ValueLabel):
    """Small 'CAPTION value' box (streak, mistakes)."""

    def __init__(self, caption, color=Palette.TEXT, parent=None):
        super().__init__(parent)
        self.caption = caption
        self.color = color
        self.setMinimumHeight(34)

    def paintEvent(self, event):
        p = QPainter(self)
        rect = self.rect()
        p.fillRect(rect, QColor(Palette.OUTLINE))
        p.fillRect(rect.adjusted(2, 2, -2, -2), QColor(Palette.PANEL))
        font = PixelFont.font(20 if rect.height() >= 34 and rect.width() >= 130 else 10)
        p.setFont(font)
        inner = rect.adjusted(10, 0, -10, 0)
        p.setPen(QColor(Palette.MUTED))
        p.drawText(inner, Qt.AlignVCenter | Qt.AlignLeft, self.caption)
        p.setPen(QColor(self.color))
        p.drawText(inner, Qt.AlignVCenter | Qt.AlignRight, self.text())


class FeedbackLabel(QLabel):
    """Answer feedback banner. Colour follows what the logic writes into it."""

    TONES = (("WRONG", Palette.RED), ("VALID", Palette.RED), ("ENTER", Palette.GOLD),
             ("COMBO", Palette.GOLD), ("REDEMPTION", Palette.GOLD), ("CLICK", Palette.MUTED))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setMinimumHeight(34)
        self.setFont(PixelFont.font(20))
        self._apply("")

    def setText(self, text):
        super().setText(text)
        self._apply(text)

    def clear(self):
        super().clear()
        self._apply("")

    def _apply(self, text):
        if not text:
            self.setStyleSheet("background: transparent; color: transparent;")
            return
        upper = text.upper()
        color = next((c for word, c in self.TONES if word in upper), Palette.GREEN)
        self.setStyleSheet(f"background: {Palette.OUTLINE}; color: {color}; border: 2px solid {color}; padding: 4px;")


class FitTextLabel(QLabel):
    """Word-wrapped label that picks the largest crisp pixel size fitting its box (questions)."""

    def __init__(self, maximum=40, color=Palette.TEXT, parent=None):
        super().__init__(parent)
        self.maximum = maximum
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(f"color: {color}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(40)

    def setText(self, text):
        super().setText(text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def minimumSizeHint(self):
        return QSize(60, 40)

    def sizeHint(self):
        return QSize(200, 60)

    def _fit(self):
        size = self.maximum
        box = self.contentsRect()
        while size > 10:
            metrics = QFontMetrics(PixelFont.font(size))
            bound = metrics.boundingRect(QRect(0, 0, max(10, box.width()), 10000),
                                         Qt.TextWordWrap | Qt.AlignCenter, self.text())
            if bound.height() <= box.height() and bound.width() <= box.width():
                break
            size -= 10
        if self.font().pixelSize() != size:
            self.setFont(PixelFont.font(size))


class SkillMeter(QWidget):
    """Charge bar of a character's skill. Glows when the skill fires."""

    def __init__(self, mirrored=False, parent=None):
        super().__init__(parent)
        self.mirrored = mirrored
        self.name, self.needed, self.charge, self.color = "SKILL", 3, 0, Palette.GOLD
        self._flash = 0
        self.setMinimumHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._step)

    def set_skill(self, name, needed, color):
        self.name, self.needed, self.color, self.charge = name, needed, color, 0
        self.update()

    def set_charge(self, charge):
        self.charge = charge
        self.update()

    def flash(self):
        self._flash = 14
        self._timer.start()

    def _step(self):
        self._flash -= 1
        if self._flash <= 0:
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        font = PixelFont.font(10 if self.height() < 30 else 20)
        p.setFont(font)
        metrics = QFontMetrics(font)
        caption = self.name
        pip = max(8, self.height() - 10)
        total_w = self.needed * (pip + 3)
        flashing = self._flash > 0 and self._flash % 2 == 0
        if self.mirrored:
            x = self.width() - total_w
            text_rect = QRect(0, 0, x - 6, self.height())
            align = Qt.AlignVCenter | Qt.AlignRight
        else:
            x = 0
            text_rect = QRect(total_w + 6, 0, self.width() - total_w - 6, self.height())
            align = Qt.AlignVCenter | Qt.AlignLeft
        y = (self.height() - pip) // 2
        for i in range(self.needed):
            idx = self.needed - 1 - i if self.mirrored else i
            r = QRect(x + idx * (pip + 3), y, pip, pip)
            p.fillRect(r, QColor(Palette.OUTLINE))
            on = i < self.charge or flashing
            p.fillRect(r.adjusted(2, 2, -2, -2), QColor("#ffffff" if flashing else (self.color if on else "#2c2442")))
        if text_rect.width() > 20:
            p.setPen(QColor(self.color if self.charge >= self.needed - 1 or flashing else Palette.MUTED))
            p.drawText(text_rect, align, metrics.elidedText(caption, Qt.ElideRight, text_rect.width()))


# ---------------------------------------------------------------------------
# Panels, sprites and cards
# ---------------------------------------------------------------------------
class PixelPanel(QFrame):
    def __init__(self, fill=Palette.PANEL, edge=Palette.PANEL_EDGE, parent=None):
        super().__init__(parent)
        self.fill, self.edge = fill, edge
        self.setAttribute(Qt.WA_StyledBackground, False)

    def set_edge(self, edge):
        self.edge = edge
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_pixel_frame(p, self.rect(), self.fill, self.edge, unit=3, highlight=shade(self.fill, 1.2))


class SpriteClock(QObject):
    """One shared animation clock for all sprite previews (keeps idle loops in sync)."""

    tick = pyqtSignal(int)
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = SpriteClock()
        return cls._instance

    def __init__(self):
        super().__init__()
        self.frame = 0
        self._timer = QTimer(self)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    def _advance(self):
        self.frame += 1
        self.tick.emit(self.frame)


class SpriteView(QWidget):
    """Shows a fighter's idle loop at the biggest whole-number scale that fits."""

    def __init__(self, profile=None, flipped=False, pedestal=True, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.flipped = flipped
        self.pedestal = pedestal
        self.pose_override = None
        self.setMinimumSize(64, 64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        SpriteClock.instance().tick.connect(lambda _f: self.update())

    def set_profile(self, profile):
        self.profile = profile
        self.update()

    def paintEvent(self, event):
        if self.profile is None:
            return
        frame_no = SpriteClock.instance().frame
        pose = self.pose_override or ("idle1" if frame_no % 2 else "idle0")
        image = self.profile.sprite.frame(pose)
        if self.flipped:
            image = image.mirrored(True, False)
        scale = max(1, min(self.width() // SPRITE_W, (self.height() - 6) // SPRITE_H))
        big = scale_image(image, scale)
        x = (self.width() - big.width()) // 2
        y = self.height() - big.height() - 4
        p = QPainter(self)
        if self.pedestal:
            p.fillRect(QRect(x + 6 * scale, self.height() - 4 - scale * 2, 20 * scale, scale * 2),
                       QColor(0, 0, 0, 110))
        p.drawImage(x, y, big)


class CharacterCard(QAbstractButton):
    """Roster tile on the select screen. Shows P1 / P2 tags when picked."""

    def __init__(self, profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.p1 = self.p2 = False
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(96, 110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip(f"{profile.name} - {profile.title}\nSkill: {profile.skill.name}")
        SpriteClock.instance().tick.connect(lambda _f: self.update())

    def set_marks(self, p1, p2):
        self.p1, self.p2 = p1, p2
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def sizeHint(self):
        return QSize(130, 150)

    def paintEvent(self, event):
        p = QPainter(self)
        edge = Palette.P1 if self.p1 else Palette.P2 if self.p2 else (self.profile.color if self._hover else Palette.PANEL_EDGE)
        if self.p1 and self.p2:
            edge = Palette.GOLD
        fill = Palette.PANEL_LIGHT if self._hover or self.p1 or self.p2 else Palette.PANEL
        rect = self.rect()
        paint_pixel_frame(p, rect, fill, edge, unit=3, highlight=shade(fill, 1.25))
        name_h = max(20, rect.height() // 6)
        area = rect.adjusted(10, 10, -10, -name_h - 10)
        pose = "idle1" if SpriteClock.instance().frame % 2 else "idle0"
        if self._hover:
            pose = "strike" if SpriteClock.instance().frame % 2 else "windup"
        image = self.profile.sprite.frame(pose)
        scale = max(1, min(area.width() // SPRITE_W, area.height() // SPRITE_H))
        big = scale_image(image, scale)
        p.drawImage(area.left() + (area.width() - big.width()) // 2, area.bottom() - big.height(), big)
        name_rect = QRect(rect.left() + 6, rect.bottom() - name_h - 8, rect.width() - 12, name_h)
        p.setFont(fitting_font(self.profile.name, name_rect.width(), name_h, maximum=20))
        draw_text_shadowed(p, name_rect, Qt.AlignCenter, self.profile.name, Palette.TEXT)
        tag_font = PixelFont.font(10 if rect.width() < 140 else 20)
        p.setFont(tag_font)
        tag_h = QFontMetrics(tag_font).height() + 6
        for active, text, color, align_right in ((self.p1, "P1", Palette.P1, False), (self.p2, "P2", Palette.P2, True)):
            if not active:
                continue
            w = QFontMetrics(tag_font).horizontalAdvance(text) + 10
            x = rect.right() - w - 6 if align_right else rect.left() + 6
            tag = QRect(x, rect.top() + 6, w, tag_h)
            p.fillRect(tag, QColor(Palette.OUTLINE))
            p.fillRect(tag.adjusted(2, 2, -2, -2), QColor(color))
            p.setPen(QColor(Palette.OUTLINE))
            p.drawText(tag, Qt.AlignCenter, text)


class StatBars(QWidget):
    """POWER / SPEED / BRAIN flavour bars for the select screen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stats, self.color = {}, Palette.GOLD
        self.setMinimumHeight(66)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def set_stats(self, stats, color):
        self.stats, self.color = stats, color
        self.update()

    def paintEvent(self, event):
        if not self.stats:
            return
        p = QPainter(self)
        font = PixelFont.font(10 if self.height() < 90 else 20)
        p.setFont(font)
        row_h = self.height() // len(self.stats)
        label_w = QFontMetrics(font).horizontalAdvance("POWER ") + 6
        for i, (name, value) in enumerate(self.stats.items()):
            y = i * row_h
            p.setPen(QColor(Palette.MUTED))
            p.drawText(QRect(0, y, label_w, row_h), Qt.AlignVCenter | Qt.AlignLeft, name)
            seg_w = (self.width() - label_w - 8) // 5
            for s in range(5):
                r = QRect(label_w + s * seg_w, y + row_h // 4, seg_w - 3, row_h // 2)
                p.fillRect(r, QColor(Palette.OUTLINE))
                p.fillRect(r.adjusted(2, 2, -2, -2), QColor(self.color if s < value else "#2c2442"))


class PixelTitle(QWidget):
    """Big outlined logo text drawn with the pixel font."""

    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        self.title, self.subtitle = title, subtitle
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._t = 0
        timer = QTimer(self)
        timer.timeout.connect(self._step)
        timer.start(500)

    def _step(self):
        self._t += 1
        self.update()

    def _logo(self):
        """Emblem + wordmark composed at 1x; painted with a whole-number upscale."""
        if getattr(self, "_logo_image", None) is None:
            emblem = LogoArt.emblem_image(1)
            text = scale_image(pixel_text_image(self.title), 2)
            image = QImage(emblem.width() + 4 + text.width(), emblem.height(), QImage.Format_ARGB32)
            image.fill(Qt.transparent)
            painter = QPainter(image)
            painter.drawImage(0, 0, emblem)
            painter.drawImage(emblem.width() + 4, (emblem.height() - text.height()) // 2 + 2, text)
            painter.end()
            self._logo_image = image
        return self._logo_image

    def paintEvent(self, event):
        p = QPainter(self)
        title_h = int(self.height() * (0.72 if self.subtitle else 1.0))
        logo = self._logo()
        scale = max(1, min((self.width() - 20) // logo.width(), title_h // logo.height()))
        big = scale_image(logo, scale)
        bob = scale if self._t % 2 else 0
        p.drawImage((self.width() - big.width()) // 2, (title_h - big.height()) // 2 + bob, big)
        if self.subtitle:
            sub_rect = QRect(0, title_h, self.width(), self.height() - title_h)
            p.setFont(fitting_font(self.subtitle, self.width() - 20, sub_rect.height(), maximum=30))
            draw_text_shadowed(p, sub_rect, Qt.AlignCenter, self.subtitle,
                               Palette.TEXT if self._t % 2 else Palette.P1)


# ---------------------------------------------------------------------------
# Global stylesheet (inputs, dropdowns, tables, message boxes, scrollbars)
# ---------------------------------------------------------------------------
def global_stylesheet():
    family = PixelFont.family()
    arrow = ensure_arrow_asset()
    return f"""
    QMainWindow, QWidget#centralwidget {{ background: {Palette.NIGHT}; }}
    QWidget {{ font-family: "{family}"; font-size: 20px; color: {Palette.TEXT}; }}
    QToolTip {{ background: {Palette.OUTLINE}; color: {Palette.TEXT}; border: 2px solid {Palette.GOLD};
               padding: 6px; font-size: 20px; }}
    QLineEdit {{ background: {Palette.OUTLINE}; color: {Palette.GOLD}; border: 3px solid {Palette.PANEL_EDGE};
                padding: 6px 10px; font-size: 30px; selection-background-color: {Palette.GOLD};
                selection-color: {Palette.OUTLINE}; }}
    QLineEdit:focus {{ border: 3px solid {Palette.GOLD}; }}
    QLineEdit:disabled {{ color: #5d5478; border-color: #2c2442; }}
    QLineEdit#Le1_2:focus {{ border-color: {Palette.P1}; }}
    QLineEdit#Le1_3:focus {{ border-color: {Palette.P2}; }}
    QComboBox {{ background: {Palette.PANEL}; color: {Palette.GOLD}; border: 3px solid {Palette.PANEL_EDGE};
                padding: 6px 12px; min-height: 30px; font-size: 20px; }}
    QComboBox:hover, QComboBox:focus {{ border-color: {Palette.GOLD}; }}
    QComboBox::drop-down {{ border: none; width: 34px; }}
    QComboBox::down-arrow {{ image: url("{arrow}"); width: 18px; height: 12px; }}
    QComboBox QAbstractItemView {{ background: {Palette.OUTLINE}; color: {Palette.TEXT};
                selection-background-color: {Palette.GOLD}; selection-color: {Palette.OUTLINE};
                border: 3px solid {Palette.GOLD}; outline: 0; padding: 4px; font-size: 20px; }}
    QTableWidget {{ background: {Palette.OUTLINE}; alternate-background-color: {Palette.PANEL};
                   gridline-color: {Palette.PANEL_EDGE}; border: 3px solid {Palette.PANEL_EDGE};
                   color: {Palette.TEXT}; font-size: 20px; selection-background-color: {Palette.PANEL_LIGHT}; }}
    QHeaderView::section {{ background: {Palette.PANEL_LIGHT}; color: {Palette.GOLD}; border: none;
                           border-right: 2px solid {Palette.OUTLINE}; padding: 8px; font-size: 20px; }}
    QTableCornerButton::section {{ background: {Palette.PANEL_LIGHT}; border: none; }}
    QScrollBar:vertical {{ background: {Palette.OUTLINE}; width: 14px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {Palette.PANEL_EDGE}; min-height: 30px; }}
    QScrollBar:horizontal {{ background: {Palette.OUTLINE}; height: 14px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {Palette.PANEL_EDGE}; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollArea {{ background: transparent; border: none; }}
    QMessageBox {{ background: {Palette.PANEL}; border: 4px solid {Palette.GOLD}; }}
    QMessageBox QLabel {{ color: {Palette.TEXT}; font-size: 20px; min-width: 360px; }}
    QMessageBox QPushButton {{ background: {Palette.GOLD}; color: {Palette.OUTLINE}; border: 3px solid {Palette.OUTLINE};
                              padding: 8px 26px; font-size: 20px; min-width: 90px; }}
    QMessageBox QPushButton:hover {{ background: #ffe066; }}
    """
