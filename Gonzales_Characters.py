"""Fighters of PY-PAYT: pixel sprites, character profiles and unique skills.

Follows the same principles as Gonzales_Logic_Code.py:
- Skill is an abstract base class; every character has its own subclass (polymorphism).
- Skills only talk to the existing logic objects through their public pieces
  (Scorehandler fields, Status.status_update, Timer.countdown) - the logic code is untouched.
- CharacterRoster is the single place that knows which characters exist (open for extension:
  add a profile to ROSTER and the select screen, arena and skills pick it up automatically).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from Gonzales_Pixel import PixelGrid

SPRITE_W, SPRITE_H = 32, 28
POSES = ("idle0", "idle1", "windup", "strike", "hurt")

# Front-hand position (top-left of the 2x2 hand) for every pose, before bob offsets.
HAND = {"idle0": (16, 17), "idle1": (16, 17), "windup": (16, 9), "strike": (19, 15), "hurt": (17, 10)}


@dataclass(frozen=True)
class Look:
    """Colours and parts that make up one fighter."""
    head: str          # helmet | hood | wizard | robot | ninja
    weapon: str        # sword | staff | dagger | gauntlet | bow | scythe
    skin: str
    body: str
    body_shade: str
    accent: str
    legs: str
    boots: str
    gear: str          # helmet / hood / hat / metal / hair colour
    gear_shade: str
    weapon_main: str
    weapon_shade: str
    eye: str = "#1b1b2f"
    glow: str = "#ffffff"
    cape: str = None


class FighterSprite:
    """Builds every animation frame of a fighter from its Look (no image files needed)."""

    def __init__(self, look: Look):
        self.look = look
        self._frames = {}

    def frame(self, pose):
        if pose not in self._frames:
            self._frames[pose] = self._build(pose).to_image()
        return self._frames[pose]

    @staticmethod
    def hand_point(pose):
        hx, hy = HAND[pose]
        bob = 1 if pose == "idle1" else 0
        return hx + 1, hy + bob

    # -- frame assembly -------------------------------------------------
    def _build(self, pose):
        grid = PixelGrid(SPRITE_W, SPRITE_H)
        look = self.look
        oy = 1 if pose == "idle1" else 0
        ox = -1 if pose == "hurt" else 0

        def r(x, y, w, h, color):
            grid.rect(x + ox, y + oy, w, h, color)

        self._legs(grid, pose)
        if look.cape:
            r(6, 13, 3, 9, look.cape)
            r(6, 13, 1, 9, look.gear_shade)
            if pose == "idle1":
                r(5, 19, 1, 3, look.cape)
        r(8, 14, 1, 5, look.body_shade)            # back arm
        r(8, 19, 1, 1, look.skin)
        r(9, 13, 7, 8, look.body)                  # torso
        r(9, 13, 1, 8, look.body_shade)
        r(9, 19, 7, 1, look.accent)                # belt
        r(13, 15, 1, 1, look.accent)               # emblem
        r(10, 5, 6, 7, look.skin)                  # head
        r(14, 8, 1, 1, look.eye)
        getattr(self, f"_head_{look.head}")(r)
        hx, hy = HAND[pose]
        getattr(self, f"_weapon_{look.weapon}")(r, pose, hx, hy)
        self._front_arm(r, pose, hx, hy)
        return grid.outline()

    def _legs(self, grid, pose):
        look = self.look
        front_x = 15 if pose == "strike" else 14
        grid.rect(10, 21, 2, 4, look.legs)
        grid.rect(9, 25, 3, 2, look.boots)
        grid.rect(front_x, 21, 2, 4, look.legs)
        grid.rect(front_x, 25, 3, 2, look.boots)

    def _front_arm(self, r, pose, hx, hy):
        look = self.look
        if pose == "strike":
            r(16, 15, 3, 2, look.body)
        elif pose == "windup":
            r(16, 11, 2, 3, look.body)
        elif pose == "hurt":
            r(16, 12, 2, 3, look.body)
        else:
            r(16, 14, 2, 3, look.body)
        if look.weapon == "gauntlet":
            size = 4 if pose == "strike" else 3
            r(hx, hy - (1 if pose == "strike" else 0), size, size, look.weapon_main)
            r(hx + size - 1, hy - (1 if pose == "strike" else 0), 1, size, look.glow)
        else:
            r(hx, hy, 2, 2, look.skin)

    # -- heads ----------------------------------------------------------
    def _head_helmet(self, r):
        lk = self.look
        r(9, 4, 8, 8, lk.gear)
        r(9, 4, 1, 8, lk.gear_shade)
        r(10, 4, 6, 1, "#eef2ff")
        r(12, 8, 4, 1, "#1a1a2e")
        r(14, 8, 1, 1, lk.glow)
        r(11, 1, 3, 3, lk.cape or lk.accent)
        r(10, 2, 1, 2, lk.cape or lk.accent)

    def _head_hood(self, r):
        lk = self.look
        r(9, 4, 7, 8, lk.gear)
        r(9, 4, 1, 8, lk.gear_shade)
        r(10, 3, 5, 1, lk.gear)
        r(12, 6, 4, 5, lk.skin)
        r(14, 8, 1, 1, lk.eye)
        r(8, 9, 1, 4, lk.gear_shade)

    def _head_wizard(self, r):
        lk = self.look
        r(9, 6, 2, 6, lk.weapon_shade)   # long hair
        r(8, 5, 10, 1, lk.gear)          # brim
        r(10, 3, 6, 2, lk.gear)
        r(11, 1, 4, 2, lk.gear)
        r(13, 0, 3, 1, lk.gear)
        r(10, 4, 6, 1, lk.accent)        # band
        r(12, 2, 1, 1, lk.accent)
        r(10, 3, 1, 2, lk.gear_shade)

    def _head_robot(self, r):
        lk = self.look
        r(9, 4, 8, 8, lk.gear)
        r(9, 4, 1, 8, lk.gear_shade)
        r(12, 7, 5, 2, lk.glow)
        r(11, 1, 1, 3, lk.gear_shade)
        r(11, 0, 1, 1, lk.glow)
        r(13, 10, 3, 1, lk.gear_shade)

    def _head_ninja(self, r):
        lk = self.look
        r(9, 3, 7, 3, lk.gear)
        r(8, 4, 1, 3, lk.gear)
        r(10, 2, 1, 1, lk.gear)
        r(13, 2, 1, 1, lk.gear)
        r(11, 9, 5, 3, lk.weapon_shade)  # mask
        r(9, 5, 7, 1, lk.accent)         # headband
        r(8, 5, 1, 1, lk.accent)
        r(6, 6, 2, 1, lk.accent)
        r(5, 7, 1, 1, lk.accent)

    # -- weapons --------------------------------------------------------
    def _weapon_sword(self, r, pose, hx, hy):
        lk = self.look
        if pose == "strike":
            r(hx + 2, hy - 1, 1, 4, lk.accent)
            r(hx + 3, hy, 9, 2, lk.weapon_main)
            r(hx + 3, hy + 1, 9, 1, lk.weapon_shade)
            r(hx + 12, hy, 1, 1, lk.weapon_main)
        else:
            r(hx, hy - 10, 2, 9, lk.weapon_main)
            r(hx + 1, hy - 10, 1, 9, lk.weapon_shade)
            r(hx, hy - 11, 1, 1, lk.weapon_main)
            r(hx - 1, hy - 1, 4, 1, lk.accent)

    def _weapon_staff(self, r, pose, hx, hy):
        lk = self.look
        if pose == "strike":
            r(hx - 3, hy + 1, 13, 1, lk.weapon_shade)
            r(hx + 10, hy, 3, 3, lk.glow)
            r(hx + 10, hy, 1, 1, "#ffffff")
        else:
            length = 14 if pose == "windup" else 19
            r(hx + 1, hy - 9, 1, length, lk.weapon_shade)
            r(hx, hy - 12, 3, 3, lk.glow)
            r(hx, hy - 12, 1, 1, "#ffffff")

    def _weapon_dagger(self, r, pose, hx, hy):
        lk = self.look
        if pose == "strike":
            r(hx + 2, hy - 1, 1, 3, lk.accent)
            r(hx + 3, hy, 6, 1, lk.weapon_main)
            r(hx + 3, hy + 1, 5, 1, lk.glow)
        elif pose == "windup":
            r(hx + 2, hy - 4, 1, 4, lk.weapon_main)
        else:
            r(hx + 2, hy, 1, 1, lk.accent)
            r(hx + 2, hy + 1, 1, 4, lk.weapon_main)

    def _weapon_gauntlet(self, r, pose, hx, hy):
        pass  # the gauntlet replaces the hand (see _front_arm)

    def _weapon_bow(self, r, pose, hx, hy):
        lk = self.look
        r(hx + 2, hy - 5, 1, 11, lk.weapon_main)
        r(hx + 1, hy - 6, 1, 1, lk.weapon_main)
        r(hx + 1, hy + 6, 1, 1, lk.weapon_main)
        if pose == "windup":
            r(hx - 1, hy - 4, 1, 9, "#e9ecef")
            r(hx - 1, hy, 7, 1, lk.weapon_shade)
            r(hx + 6, hy, 1, 1, lk.accent)
        else:
            r(hx + 1, hy - 5, 1, 11, "#e9ecef")

    def _weapon_scythe(self, r, pose, hx, hy):
        lk = self.look
        if pose == "strike":
            r(hx - 3, hy + 1, 14, 1, lk.weapon_shade)
            r(hx + 10, hy + 2, 1, 5, lk.weapon_main)
            r(hx + 9, hy + 6, 1, 2, lk.weapon_main)
            r(hx + 11, hy + 1, 1, 1, lk.glow)
        else:
            top = hy - 12
            r(hx + 1, top, 1, 21 if pose != "windup" else 15, lk.weapon_shade)
            r(hx - 5, top, 7, 1, lk.weapon_main)
            r(hx - 6, top + 1, 2, 1, lk.weapon_main)
            r(hx - 6, top + 2, 1, 1, lk.weapon_main)
            r(hx - 4, top + 1, 4, 1, lk.glow)


# =====================================================================
# Skills - one abstract base, one subclass per character (polymorphism)
# =====================================================================
@dataclass
class FighterSlot:
    """What a skill may touch for one side of the battle (all existing logic objects)."""
    handler: object            # Scorehandler
    status: object             # Status subclass (SoloStatus, PlayerOneStatus, ...)
    timer: object              # Timer
    timer_label: object        # QLabel showing that timer
    ui: object

    def refresh(self):
        self.status.status_update(self.ui, self.handler)

    def add_seconds(self, seconds, minimum=3):
        self.timer.countdown = max(minimum, self.timer.countdown + seconds)
        self.timer_label.setText(str(self.timer.countdown))


@dataclass
class SkillContext:
    owner: FighterSlot
    opponent: FighterSlot = None   # None in SOLO mode (the CPU has no stats)


class Skill(ABC):
    name = "SKILL"
    description = ""
    solo_description = ""
    charge_needed = 3

    @abstractmethod
    def activate(self, context: SkillContext) -> str:
        """Applies the effect and returns the short text shown in the arena."""


class AegisShield(Skill):
    name = "AEGIS SHIELD"
    description = "Restore 1 heart."
    solo_description = "Restore 1 heart."
    charge_needed = 3

    def activate(self, context):
        context.owner.handler.hearts += 1
        context.owner.refresh()
        return "+1 ♥"


class InfernoBlast(Skill):
    name = "INFERNO BLAST"
    description = "Burn 1 heart from the rival (never the last one)."
    solo_description = "Scorch the clock: +5 seconds."
    charge_needed = 4

    def activate(self, context):
        rival = context.opponent
        if rival is None:
            context.owner.add_seconds(5)
            return "+5 SEC"
        if rival.handler.hearts <= 1:
            return "RESISTED!"
        rival.handler.hearts -= 1
        rival.refresh()
        return "RIVAL -1 ♥"


class TimeFreeze(Skill):
    name = "TIME FREEZE"
    description = "Freeze your clock: +10 seconds."
    solo_description = "Freeze your clock: +10 seconds."
    charge_needed = 3

    def activate(self, context):
        context.owner.add_seconds(10)
        return "+10 SEC"


class DebugProtocol(Skill):
    name = "DEBUG PROTOCOL"
    description = "Erase 1 mistake from your record."
    solo_description = "Erase 1 mistake - a perfect run is still possible!"
    charge_needed = 4

    def activate(self, context):
        handler = context.owner.handler
        if handler.mistakes == 0:
            handler.streak += 1
            context.owner.refresh()
            return "+1 STREAK"
        handler.mistakes -= 1
        context.owner.refresh()
        return "-1 MISTAKE"


class ThornSnare(Skill):
    name = "THORN SNARE"
    description = "Tangle the rival's clock: -8 seconds."
    solo_description = "Grow time: +5 seconds."
    charge_needed = 3

    def activate(self, context):
        rival = context.opponent
        if rival is None:
            context.owner.add_seconds(5)
            return "+5 SEC"
        rival.add_seconds(-8)
        return "RIVAL -8 SEC"


class SoulSiphon(Skill):
    name = "SOUL SIPHON"
    description = "Steal 1 heart from the rival."
    solo_description = "Drain the CPU's soul: +1 heart."
    charge_needed = 5

    def activate(self, context):
        rival = context.opponent
        if rival is not None and rival.handler.hearts > 1:
            rival.handler.hearts -= 1
            rival.refresh()
        context.owner.handler.hearts += 1
        context.owner.refresh()
        return "STEAL ♥"


# =====================================================================
# Profiles and roster
# =====================================================================
@dataclass
class CharacterProfile:
    key: str
    name: str
    title: str
    look: Look
    effect: str              # slash | fireball | ice | lightning | arrow | shadow
    skill: Skill
    stats: dict = field(default_factory=dict)   # POWER / SPEED / BRAIN, 1-5, flavour only
    sprite: FighterSprite = None

    def __post_init__(self):
        self.sprite = FighterSprite(self.look)

    @property
    def color(self):
        return self.look.accent


class CharacterRoster:
    ROSTER = [
        CharacterProfile(
            "axiom", "AXIOM", "THE IRON PROOF",
            Look("helmet", "sword", skin="#f1c27d", body="#2f5fd0", body_shade="#1e3c8a",
                 accent="#ffcc33", legs="#3b3f55", boots="#5a3b28", gear="#c0c8d8",
                 gear_shade="#7f8aa3", weapon_main="#e8f1ff", weapon_shade="#9fb3c8",
                 glow="#9be7ff", cape="#e63946"),
            "slash", AegisShield(), {"POWER": 4, "SPEED": 2, "BRAIN": 3}),
        CharacterProfile(
            "pyra", "PYRA", "CINDER SAGE",
            Look("wizard", "staff", skin="#ffd6a5", body="#e85d04", body_shade="#9d0208",
                 accent="#ffba08", legs="#370617", boots="#6a040f", gear="#c62828",
                 gear_shade="#7f1d1d", weapon_main="#ffdd00", weapon_shade="#8b4513",
                 glow="#ffdd00"),
            "fireball", InfernoBlast(), {"POWER": 5, "SPEED": 2, "BRAIN": 4}),
        CharacterProfile(
            "glacia", "GLACIA", "FROST NINJA",
            Look("ninja", "dagger", skin="#ffe0c2", body="#1d7fb8", body_shade="#135a85",
                 accent="#90e0ef", legs="#0b3d5c", boots="#e0fbfc", gear="#a8dadc",
                 gear_shade="#5e9ea0", weapon_main="#caf0f8", weapon_shade="#e0fbfc",
                 glow="#ffffff"),
            "ice", TimeFreeze(), {"POWER": 2, "SPEED": 5, "BRAIN": 3}),
        CharacterProfile(
            "voltex", "VOLTEX", "STORM MECH",
            Look("robot", "gauntlet", skin="#8d99ae", body="#e9c46a", body_shade="#b08a2e",
                 accent="#00f5d4", legs="#4a4e69", boots="#22223b", gear="#8d99ae",
                 gear_shade="#5c677d", weapon_main="#4a4e69", weapon_shade="#22223b",
                 glow="#00f5d4"),
            "lightning", DebugProtocol(), {"POWER": 3, "SPEED": 3, "BRAIN": 5}),
        CharacterProfile(
            "sylva", "SYLVA", "GROVE RANGER",
            Look("hood", "bow", skin="#c68642", body="#52b788", body_shade="#2d6a4f",
                 accent="#d8f3dc", legs="#40322a", boots="#6f4e37", gear="#2d6a4f",
                 gear_shade="#1b4332", weapon_main="#8b5a2b", weapon_shade="#d4a373",
                 glow="#b7e4c7"),
            "arrow", ThornSnare(), {"POWER": 3, "SPEED": 4, "BRAIN": 3}),
        CharacterProfile(
            "umbra", "UMBRA", "SHADE REAPER",
            Look("hood", "scythe", skin="#d8d8e8", body="#5a189a", body_shade="#3c096c",
                 accent="#e0aaff", legs="#240046", boots="#10002b", gear="#3c096c",
                 gear_shade="#240046", weapon_main="#dee2e6", weapon_shade="#2b2d42",
                 eye="#e0aaff", glow="#c77dff", cape="#240046"),
            "shadow", SoulSiphon(), {"POWER": 4, "SPEED": 3, "BRAIN": 2}),
    ]

    @classmethod
    def all(cls):
        return list(cls.ROSTER)

    @classmethod
    def get(cls, key):
        return next((p for p in cls.ROSTER if p.key == key), cls.ROSTER[0])

    @classmethod
    def index_of(cls, key):
        return next((i for i, p in enumerate(cls.ROSTER) if p.key == key), 0)

    @classmethod
    def step(cls, key, direction):
        return cls.ROSTER[(cls.index_of(key) + direction) % len(cls.ROSTER)].key


def export_sprite_sheets(folder):
    """Saves every fighter as a PNG strip (idle0, idle1, windup, strike, hurt) - handy for docs."""
    from pathlib import Path
    from PyQt5.QtGui import QImage, QPainter
    from Gonzales_Pixel import scale_image

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for profile in CharacterRoster.all():
        sheet = QImage(SPRITE_W * len(POSES), SPRITE_H, QImage.Format_ARGB32)
        sheet.fill(0)
        painter = QPainter(sheet)
        for i, pose in enumerate(POSES):
            painter.drawImage(i * SPRITE_W, 0, profile.sprite.frame(pose))
        painter.end()
        scale_image(sheet, 4).save(str(folder / f"{profile.key}.png"))
