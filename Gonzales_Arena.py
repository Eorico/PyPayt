"""The battle arena: a tiny low-resolution framebuffer scaled up so every pixel stays chunky.

ArenaWidget      - draws background, fighters, projectiles, particles and banners.
FighterActor     - one fighter's animation state machine (idle / attack / hurt / ko / win).
ArenaAnimation   - adapter with the same methods as Gonzales_Logic_Code.Animation
                   (idleAnim, attackAnim, hurtAnim, runAnim) so the logic can drive the
                   arena without any change (Liskov substitution / dependency inversion).
"""
import math
import random

from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter, QPolygon, QTransform
from PyQt5.QtWidgets import QSizePolicy, QWidget
from PyQt5.QtCore import QPoint

from Gonzales_Characters import CharacterRoster, FighterSprite
from Gonzales_Pixel import Palette, PixelFont

BUFFER_H = 100
FPS = 30

THEMES = {
    "DUSK CASTLE": {
        "sky": ["#1d1238", "#3b1f5c", "#6b2f6e", "#a3406b", "#e0705a", "#f6a65a"],
        "sun": "#ffd27a", "sun_y": 0.52, "stars": False,
        "far": "#3a2450", "near": "#251735", "castle": "#1a0f29", "window": "#ffcc66",
        "floor": ("#5a4a6e", "#4a3c5e", "#2c2140"), "edge": "#8c7aa8",
        "ambient": "firefly", "ambient_color": "#ffe066", "volcano": False, "snow": False,
    },
    "FROST PEAK": {
        "sky": ["#06122b", "#0b1d3a", "#16305e", "#2a4f8a", "#4f7fbf", "#8fbfe8"],
        "sun": "#f1f5ff", "sun_y": 0.18, "stars": True,
        "far": "#2a4a7a", "near": "#1b3157", "castle": "#13223f", "window": "#9be7ff",
        "floor": ("#a9d6f0", "#86bde0", "#5a8fb8"), "edge": "#e6f7ff",
        "ambient": "snow", "ambient_color": "#ffffff", "volcano": False, "snow": True,
    },
    "LAVA FORGE": {
        "sky": ["#120202", "#2a0606", "#4a0d0a", "#7a1c0c", "#b0350f", "#e0611a"],
        "sun": "#ff8c1a", "sun_y": 0.30, "stars": False,
        "far": "#2e0c0c", "near": "#1c0707", "castle": "#140505", "window": "#ff6a00",
        "floor": ("#4a3434", "#3a2828", "#1f1212"), "edge": "#ff6a00",
        "ambient": "ember", "ambient_color": "#ff9a3c", "volcano": True, "snow": False,
    },
}

EFFECT_COLORS = {
    "slash": ("#ffffff", "#ffcc33"),
    "fireball": ("#ffdd00", "#ff6a00"),
    "ice": ("#ffffff", "#90e0ef"),
    "lightning": ("#ffffff", "#00f5d4"),
    "arrow": ("#d8f3dc", "#52b788"),
    "shadow": ("#e0aaff", "#7b2cbf"),
}


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "gravity")

    def __init__(self, x, y, vx, vy, life, color, size=1, gravity=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.size, self.gravity = color, size, gravity

    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0


class Projectile:
    def __init__(self, kind, start, target, duration, on_arrive):
        self.kind, self.start, self.target = kind, start, target
        self.duration, self.elapsed, self.on_arrive = duration, 0.0, on_arrive

    @property
    def progress(self):
        return min(1.0, self.elapsed / self.duration)

    def position(self):
        p = self.progress
        x = self.start[0] + (self.target[0] - self.start[0]) * p
        y = self.start[1] + (self.target[1] - self.start[1]) * p
        if self.kind == "arrow":
            y -= math.sin(p * math.pi) * 4
        if self.kind == "shadow":
            y += math.sin(p * math.pi * 4) * 3
        return x, y

    def update(self, dt):
        self.elapsed += dt
        if self.progress >= 1.0:
            self.on_arrive(self)
            return False
        return True


class Floater:
    def __init__(self, text, x, y, color, life=1.0, big=False):
        self.text, self.x, self.y, self.color = text, x, y, color
        self.life = self.max_life = life
        self.big = big

    def update(self, dt):
        self.life -= dt
        self.y -= 14 * dt
        return self.life > 0


class FighterActor:
    ATTACK_TIME = 0.65
    HURT_TIME = 0.45

    def __init__(self, arena, side, profile):
        self.arena = arena
        self.side = side          # 0 = left (faces right), 1 = right (faces left)
        self.profile = profile
        self.state = "idle"
        self.t = 0.0
        self.effect_fired = False
        self._flipped = {}
        self._flash = {}

    # -- commands ---------------------------------------------------------
    def set_profile(self, profile):
        self.profile = profile
        self._flipped.clear()
        self._flash.clear()

    def idle(self):
        if self.state not in ("ko", "win"):
            self._enter("idle")

    def reset(self):
        self._enter("idle")

    def attack(self):
        if self.state != "ko":
            self._enter("attack")

    def run(self):
        if self.state != "ko":
            self._enter("run")

    def hurt(self):
        if self.state != "ko":
            self._enter("hurt")

    def knock_out(self):
        self._enter("ko")

    def victory(self):
        self._enter("win")

    def _enter(self, state):
        self.state, self.t, self.effect_fired = state, 0.0, False

    # -- simulation -------------------------------------------------------
    @property
    def forward(self):
        return 1 if self.side == 0 else -1

    def home_x(self):
        return self.arena.buffer_w * (0.28 if self.side == 0 else 0.72)

    def update(self, dt):
        self.t += dt
        if self.state == "attack":
            if not self.effect_fired and self.t >= 0.16:
                self.effect_fired = True
                self.arena.fire_effect(self)
            if self.t >= self.ATTACK_TIME:
                self._enter("idle")
        elif self.state == "run" and self.t >= 0.5:
            self._enter("idle")
        elif self.state == "hurt" and self.t >= self.HURT_TIME:
            self._enter("idle")

    def pose_and_offset(self):
        """Returns (pose, dx, dy) for the current moment."""
        t = self.t
        lunge = self.arena.buffer_w * 0.12
        if self.state == "attack":
            if t < 0.12:
                return "windup", -2 * self.forward, 0
            if t < 0.22:
                k = (t - 0.12) / 0.10
                return "strike", lunge * k * self.forward, 0
            if t < 0.45:
                return "strike", lunge * self.forward, 0
            k = 1 - (t - 0.45) / 0.20
            return "idle0", lunge * max(0.0, k) * self.forward, 0
        if self.state == "run":
            k = math.sin(min(1.0, t / 0.5) * math.pi)
            return ("idle1" if int(t * 12) % 2 else "idle0"), lunge * 0.6 * k * self.forward, -int(k * 2)
        if self.state == "hurt":
            knock = 5 * (1 - t / self.HURT_TIME)
            shake = 1 if int(t * 30) % 2 else -1
            return "hurt", -knock * self.forward + shake, 0
        if self.state == "win":
            return ("idle0" if int(t * 4) % 2 else "windup"), 0, -int(abs(math.sin(t * 6)) * 4)
        if self.state == "ko":
            return "hurt", -4 * self.forward, 0
        return ("idle1" if int(t * 2.5) % 2 else "idle0"), 0, 0

    def body_center(self):
        _, dx, dy = self.pose_and_offset()
        return self.home_x() + dx, self.arena.floor_y - 12 + dy

    def hand_world(self):
        pose, dx, dy = self.pose_and_offset()
        hx, hy = FighterSprite.hand_point(pose)
        x0, y0 = self._origin(dx, dy)
        if self.side == 1:
            hx = 31 - hx
        return x0 + hx, y0 + hy

    def _origin(self, dx, dy):
        anchor = 13 if self.side == 0 else 19
        return int(round(self.home_x() + dx - anchor)), int(self.arena.floor_y - 27 + dy)

    def _image(self, pose, flash):
        image = self.profile.sprite.frame(pose)
        if self.side == 1:
            if pose not in self._flipped:
                self._flipped[pose] = image.mirrored(True, False)
            image = self._flipped[pose]
        if flash:
            key = (pose, self.side)
            if key not in self._flash:
                white = QImage(image)
                p = QPainter(white)
                p.setCompositionMode(QPainter.CompositionMode_SourceIn)
                p.fillRect(white.rect(), QColor("#ffffff"))
                p.end()
                self._flash[key] = white
            image = self._flash[key]
        return image

    def draw(self, painter):
        pose, dx, dy = self.pose_and_offset()
        x0, y0 = self._origin(dx, dy)
        floor = self.arena.floor_y
        shadow_w = 14 if dy == 0 else 10
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 90))
        painter.drawEllipse(QRect(int(self.home_x() + dx - shadow_w / 2), floor - 2, shadow_w, 3))

        flash = self.state == "hurt" and self.t < 0.25 and int(self.t * 30) % 2 == 0
        image = self._image(pose, flash)
        if self.state == "ko":
            painter.save()
            cx, cy = x0 + 16, floor - 6
            painter.translate(cx, cy)
            painter.rotate(-90 if self.side == 0 else 90)
            painter.drawImage(-16, -14, image)
            painter.restore()
            return
        painter.drawImage(x0, y0, image)


class ArenaWidget(QWidget):
    """Responsive pixel arena. Size changes only change the buffer width; pixels stay square."""

    def __init__(self, parent=None, theme="DUSK CASTLE", demo=False):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(160)
        self.theme_name = theme if theme in THEMES else "DUSK CASTLE"
        self.demo = demo
        self.buffer_w = 180
        self.fighters = [FighterActor(self, 0, CharacterRoster.get("axiom")),
                         FighterActor(self, 1, CharacterRoster.get("pyra"))]
        self.particles, self.projectiles, self.floaters = [], [], []
        self.banner = None
        self.shake = 0.0
        self.time = 0.0
        self.sound = None          # optional SoundBoard; the title demo stays silent
        self._background = None
        self._background_key = None
        self._ambient = []
        self._demo_clock = 0.0
        self._rng = random.Random(7)
        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / FPS))
        self._timer.timeout.connect(self._tick)

    # -- public API -----------------------------------------------------------
    @property
    def floor_y(self):
        return BUFFER_H - 20

    def set_theme(self, name):
        if name in THEMES and name != self.theme_name:
            self.theme_name = name
            self._background_key = None
            self._ambient.clear()
            self.update()

    def set_fighters(self, left_profile, right_profile):
        self.fighters[0].set_profile(left_profile)
        self.fighters[1].set_profile(right_profile)
        self.reset()

    def fighter(self, number):
        """number follows the logic convention: 1 = left player, 2 = right player."""
        return self.fighters[0 if number == 1 else 1]

    def reset(self):
        for fighter in self.fighters:
            fighter.reset()
        self.particles.clear()
        self.projectiles.clear()
        self.floaters.clear()
        self.banner = None

    def float_text(self, number, text, color, big=False):
        x, y = self.fighter(number).body_center()
        self.floaters = [f for f in self.floaters if not (f.text == text and f.life > 0.5)]
        self.floaters.append(Floater(text, x, y - (24 if big else 16), color, 1.3 if big else 0.7, big))

    def show_banner(self, text, color, side_number=1):
        self.banner = {"text": text, "color": color, "t": 0.0, "side": side_number}
        x, y = self.fighter(side_number).body_center()
        for _ in range(40):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(10, 40)
            self.particles.append(Particle(x, y, math.cos(angle) * speed, math.sin(angle) * speed - 10,
                                           self._rng.uniform(0.4, 0.9), color, 1, 20))

    def fire_effect(self, attacker):
        target = self.fighters[1 - attacker.side]
        kind = attacker.profile.effect
        if self.sound:
            self.sound.play(f"fx_{kind}")
        start = attacker.hand_world()
        end = target.body_center()
        burst = lambda _p: self._burst(end[0], end[1], kind)
        if kind == "slash":
            self._slash(end, attacker.forward)
        elif kind == "lightning":
            self.projectiles.append(Projectile("lightning", (end[0], 0), end, 0.12, burst))
        elif kind == "ice":
            for i in range(3):
                offset = (i - 1) * 3
                self.projectiles.append(Projectile("ice", (start[0], start[1] + offset),
                                                   (end[0], end[1] + offset), 0.16 + i * 0.03,
                                                   burst if i == 1 else (lambda _p: None)))
        else:
            self.projectiles.append(Projectile(kind, start, end, 0.18, burst))

    # -- loop -------------------------------------------------------------------
    def showEvent(self, event):
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event):
        h = max(1, self.height())
        self.buffer_w = max(140, min(340, int(round(BUFFER_H * self.width() / h))))
        super().resizeEvent(event)

    def _tick(self):
        dt = 1.0 / FPS
        self.time += dt
        for fighter in self.fighters:
            fighter.update(dt)
        self.projectiles = [p for p in self.projectiles if p.update(dt)]
        self._trail()
        self.particles = [p for p in self.particles if p.update(dt)]
        self.floaters = [f for f in self.floaters if f.update(dt)]
        self._update_ambient(dt)
        if self.banner:
            self.banner["t"] += dt
            if self.banner["t"] > 1.6:
                self.banner = None
        self.shake = max(0.0, self.shake - dt * 8)
        if self.demo:
            self._demo_step(dt)
        self.update()

    def _demo_step(self, dt):
        self._demo_clock += dt
        if self._demo_clock >= 1.7:
            self._demo_clock = 0.0
            attacker = self._rng.choice([1, 2])
            defender = 2 if attacker == 1 else 1
            self.fighter(attacker).attack()
            QTimer.singleShot(260, lambda: self.fighter(defender).hurt())

    # -- effects ------------------------------------------------------------------
    def _burst(self, x, y, kind):
        light, dark = EFFECT_COLORS.get(kind, ("#ffffff", "#ffcc33"))
        self.shake = 1.0
        if self.sound:
            self.sound.play("hit")
        for _ in range(22):
            angle = self._rng.uniform(0, math.tau)
            speed = self._rng.uniform(15, 55)
            color = light if self._rng.random() < 0.4 else dark
            self.particles.append(Particle(x, y, math.cos(angle) * speed, math.sin(angle) * speed,
                                           self._rng.uniform(0.2, 0.5), color, 1, 60))

    def _slash(self, center, forward):
        cx, cy = center
        for i in range(14):
            a = -1.2 + i * 0.18
            for r in (8, 9):
                x = cx - forward * 3 + math.cos(a) * r * forward
                y = cy + math.sin(a) * r
                color = "#ffffff" if r == 8 else "#ffcc33"
                self.particles.append(Particle(x, y, forward * 10, 0, 0.18 + i * 0.01, color))
        self._burst(cx, cy, "slash")

    def _trail(self):
        for p in self.projectiles:
            if p.kind in ("fireball", "shadow"):
                x, y = p.position()
                light, dark = EFFECT_COLORS[p.kind]
                self.particles.append(Particle(x + self._rng.uniform(-1, 1), y + self._rng.uniform(-1, 1),
                                               0, -8, 0.25, dark))

    def _update_ambient(self, dt):
        theme = THEMES[self.theme_name]
        w, kind = self.buffer_w, theme["ambient"]
        while len(self._ambient) < 26:
            y = self._rng.uniform(0, BUFFER_H) if kind != "ember" else BUFFER_H
            if kind == "snow":
                y = self._rng.uniform(-BUFFER_H, 0) if self._ambient else self._rng.uniform(0, BUFFER_H)
            self._ambient.append([self._rng.uniform(0, w), y, self._rng.uniform(0, math.tau)])
        for a in self._ambient:
            a[2] += dt
            if kind == "snow":
                a[1] += 12 * dt
                a[0] += math.sin(a[2] * 2) * 6 * dt
            elif kind == "ember":
                a[1] -= 14 * dt
                a[0] += math.sin(a[2] * 3) * 5 * dt
            else:
                a[0] += math.sin(a[2]) * 4 * dt
                a[1] += math.cos(a[2] * 0.7) * 3 * dt
        self._ambient = [a for a in self._ambient if -5 < a[1] < BUFFER_H + 1 and -5 < a[0] < w + 5]

    # -- drawing ----------------------------------------------------------------
    def paintEvent(self, event):
        frame = QImage(self.buffer_w, BUFFER_H, QImage.Format_ARGB32)
        p = QPainter(frame)
        p.drawImage(0, 0, self._static_background())
        self._draw_dynamic_scenery(p)
        for fighter in sorted(self.fighters, key=lambda f: f.state == "attack"):
            fighter.draw(p)
        self._draw_projectiles(p)
        for part in self.particles:
            color = QColor(part.color)
            color.setAlphaF(max(0.0, min(1.0, part.life / part.max_life * 1.5)))
            p.fillRect(QRectF(int(part.x), int(part.y), part.size, part.size), color)
        self._draw_floaters(p)
        self._draw_banner(p)
        p.end()

        screen = QPainter(self)
        screen.setRenderHint(QPainter.SmoothPixmapTransform, False)
        scale = self.height() / BUFFER_H
        sx = sy = 0
        if self.shake > 0:
            sx = int(self._rng.choice([-1, 1]) * self.shake * scale)
            sy = int(self._rng.choice([-1, 0, 1]) * self.shake * scale)
        screen.fillRect(self.rect(), QColor(Palette.VOID))
        screen.drawImage(QRect(sx, sy, self.width(), self.height()), frame)
        screen.end()

    def _draw_projectiles(self, p):
        for proj in self.projectiles:
            x, y = proj.position()
            light, dark = EFFECT_COLORS.get(proj.kind, ("#ffffff", "#ffffff"))
            if proj.kind == "fireball":
                p.fillRect(int(x) - 2, int(y) - 2, 5, 5, QColor(dark))
                p.fillRect(int(x) - 1, int(y) - 1, 3, 3, QColor(light))
            elif proj.kind == "ice":
                p.fillRect(int(x) - 2, int(y), 4, 1, QColor(dark))
                p.fillRect(int(x) + 2, int(y), 1, 1, QColor(light))
            elif proj.kind == "arrow":
                direction = 1 if proj.target[0] > proj.start[0] else -1
                p.fillRect(int(x) - 3 * direction, int(y), 6 * direction, 1, QColor("#8b5a2b"))
                p.fillRect(int(x) + 3 * direction, int(y), 1, 1, QColor("#ffffff"))
            elif proj.kind == "shadow":
                p.fillRect(int(x) - 2, int(y) - 2, 4, 4, QColor(dark))
                p.fillRect(int(x) - 1, int(y) - 1, 2, 2, QColor(light))
            elif proj.kind == "lightning":
                rng = random.Random(int(self.time * 60))
                points, cy, cx = [], 0, proj.target[0]
                while cy < proj.target[1]:
                    points.append(QPoint(int(cx), int(cy)))
                    cy += 6
                    cx = proj.target[0] + rng.randint(-4, 4)
                points.append(QPoint(int(proj.target[0]), int(proj.target[1])))
                for colour, offset in ((dark, 1), (light, 0)):
                    p.setPen(QColor(colour))
                    for a, b in zip(points, points[1:]):
                        p.drawLine(a + QPoint(offset, 0), b + QPoint(offset, 0))
                p.setPen(Qt.NoPen)

    def _draw_floaters(self, p):
        p.setFont(PixelFont.font(10))
        for f in self.floaters:
            metrics = p.fontMetrics()
            w = metrics.horizontalAdvance(f.text)
            x, y = int(f.x - w / 2), int(f.y)
            alpha = max(0.0, min(1.0, f.life / f.max_life * 2))
            shadow = QColor(Palette.OUTLINE)
            shadow.setAlphaF(alpha)
            color = QColor(f.color)
            color.setAlphaF(alpha)
            p.setPen(shadow)
            p.drawText(x + 1, y + 1, f.text)
            p.setPen(color)
            p.drawText(x, y, f.text)

    def _draw_banner(self, p):
        if not self.banner:
            return
        t, text, color = self.banner["t"], self.banner["text"], self.banner["color"]
        p.setFont(PixelFont.font(10))
        w = p.fontMetrics().horizontalAdvance(text)
        band_h = p.fontMetrics().height() + 4
        slide = min(1.0, t / 0.15) if t < 1.3 else max(0.0, 1 - (t - 1.3) / 0.3)
        y = 8
        p.fillRect(0, y, int(self.buffer_w * slide), band_h, QColor(Palette.OUTLINE))
        p.fillRect(0, y + 1, int(self.buffer_w * slide), band_h - 2, QColor(color).darker(220))
        if slide >= 1.0:
            x = int((self.buffer_w - w) / 2)
            p.setPen(QColor(Palette.OUTLINE))
            p.drawText(x + 1, y + band_h - 4, text)
            p.setPen(QColor("#ffffff") if int(t * 8) % 2 else QColor(color))
            p.drawText(x, y + band_h - 5, text)

    def _draw_dynamic_scenery(self, p):
        theme = THEMES[self.theme_name]
        w, floor = self.buffer_w, self.floor_y
        rng = random.Random(int(self.time * 12))
        for tx in (int(w * 0.07), int(w * 0.93)):
            p.fillRect(tx - 1, floor - 16, 2, 16, QColor("#3b2a1a"))
            p.fillRect(tx - 2, floor - 17, 4, 2, QColor("#5a3b28"))
            for _ in range(6):
                fx = tx + rng.randint(-2, 1)
                fy = floor - 18 - rng.randint(0, 5)
                p.fillRect(fx, fy, 1, 1, QColor(rng.choice(["#ffdd00", "#ff9a3c", "#ff6a00", "#ffffff"])))
            glow = QColor(theme["window"])
            glow.setAlpha(40 + rng.randint(0, 25))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QRect(tx - 6, floor - 25, 12, 12))
        for x, y, phase in self._ambient:
            color = QColor(theme["ambient_color"])
            if theme["ambient"] == "firefly":
                color.setAlphaF(0.3 + 0.7 * abs(math.sin(phase * 2)))
            p.fillRect(int(x), int(y), 1, 1, color)

    def _static_background(self):
        key = (self.theme_name, self.buffer_w)
        if self._background_key != key:
            self._background = render_background(self.theme_name, self.buffer_w, BUFFER_H, self.floor_y)
            self._background_key = key
        return self._background


def render_background(theme_name, w, h, floor):
    """Paints sky, sun/moon, mountains, castle and stone floor into a small image."""
    theme = THEMES[theme_name]
    rng = random.Random(42)
    image = QImage(w, h, QImage.Format_ARGB32)
    p = QPainter(image)
    p.setPen(Qt.NoPen)

    sky = theme["sky"]
    band = floor / len(sky)
    for i, color in enumerate(sky):
        top = int(i * band)
        p.fillRect(0, top, w, int(band) + 1, QColor(color))
        if i + 1 < len(sky):                       # dithered transition row
            for x in range(0, w, 2):
                p.fillRect(x + (int(top + band) % 2), int(top + band) - 1, 1, 1, QColor(sky[i + 1]))
    if theme["stars"]:
        for _ in range(w // 3):
            p.fillRect(rng.randrange(w), rng.randrange(int(floor * 0.5)), 1, 1, QColor("#ffffff"))

    sun_y = int(floor * theme["sun_y"])
    p.setBrush(QColor(theme["sun"]))
    p.drawEllipse(QRect(int(w * 0.78), sun_y, 14, 14))

    if theme["volcano"]:
        p.setBrush(QColor("#240909"))
        p.drawPolygon(QPolygon([QPoint(int(w * 0.05), floor), QPoint(int(w * 0.25), int(floor * 0.35)),
                                QPoint(int(w * 0.33), int(floor * 0.35)), QPoint(int(w * 0.55), floor)]))
        p.fillRect(int(w * 0.25), int(floor * 0.35) - 1, int(w * 0.08), 2, QColor("#ff6a00"))
        for i in range(12):
            p.fillRect(int(w * 0.27) + rng.randint(-2, 3), int(floor * 0.35) + i * 3, 1, 3, QColor("#ff4500"))

    _ridge(p, w, floor, int(floor * 0.55), 9, theme["far"], rng, snow=theme["snow"])
    _castle(p, w, floor, theme)
    _ridge(p, w, floor, int(floor * 0.82), 5, theme["near"], rng)

    floor_a, floor_b, joint = theme["floor"]
    p.fillRect(0, floor, w, h - floor, QColor(floor_a))
    p.fillRect(0, floor, w, 1, QColor(theme["edge"]))
    for row, y in enumerate(range(floor + 1, h, 5)):
        p.fillRect(0, y + 4, w, 1, QColor(joint))
        offset = 0 if row % 2 == 0 else 6
        for x in range(offset, w, 12):
            p.fillRect(x, y, 1, 4, QColor(joint))
            p.fillRect(x + 1, y, 5, 1, QColor(floor_b))
    if theme_name == "LAVA FORGE":
        for _ in range(6):
            x, y = rng.randrange(w), rng.randrange(floor + 4, h - 2)
            for step in range(rng.randint(4, 9)):
                p.fillRect(x + step, y + rng.randint(-1, 1), 1, 1, QColor("#ff6a00"))
    p.end()
    return image


def _ridge(p, w, floor, base, roughness, color, rng, snow=False):
    points = [QPoint(0, floor)]
    y = base
    heights = []
    for x in range(0, w + 6, 6):
        y = max(int(floor * 0.25), min(floor - 4, y + rng.randint(-roughness, roughness)))
        points.append(QPoint(x, y))
        heights.append((x, y))
    points.append(QPoint(w, floor))
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygon(points))
    if snow:
        for x, y in heights:
            if y < base:
                p.fillRect(x - 1, y, 3, 2, QColor("#e6f7ff"))


def _castle(p, w, floor, theme):
    color, window = QColor(theme["castle"]), QColor(theme["window"])
    cx = w // 2
    keep = QRect(cx - 14, int(floor * 0.42), 28, floor - int(floor * 0.42))
    p.fillRect(keep, color)
    for tx in (cx - 22, cx + 14):
        p.fillRect(tx, int(floor * 0.32), 8, floor - int(floor * 0.32), color)
        for bx in range(tx, tx + 8, 3):
            p.fillRect(bx, int(floor * 0.32) - 2, 2, 2, color)
        p.fillRect(tx + 3, int(floor * 0.42), 2, 3, window)
    for bx in range(keep.left(), keep.right(), 4):
        p.fillRect(bx, keep.top() - 2, 2, 2, color)
    p.fillRect(cx - 1, keep.top() - 10, 1, 8, color)
    p.fillRect(cx, keep.top() - 10, 5, 3, QColor(Palette.P2))
    for wx in (cx - 8, cx + 5):
        p.fillRect(wx, keep.top() + 6, 3, 4, window)
    p.fillRect(cx - 4, floor - 9, 8, 9, QColor("#000000"))


class ArenaAnimation:
    """Drop-in replacement for the logic's Animation class (same four methods).

    The logic calls attackAnim/hurtAnim exactly as before; this adapter forwards the
    calls to the pixel arena and tells the skill system that a hit has landed.
    """

    def __init__(self, arena: ArenaWidget, hit_listener=None):
        self.arena = arena
        self.hit_listener = hit_listener

    def idleAnim(self, char):
        self.arena.fighter(char).idle()

    def attackAnim(self, char):
        self.arena.fighter(char).attack()
        if self.hit_listener:
            self.hit_listener(char)

    def hurtAnim(self, char):
        self.arena.fighter(char).hurt()
        self.arena.float_text(char, "HIT!", Palette.RED)

    def runAnim(self, char):
        self.arena.fighter(char).run()
