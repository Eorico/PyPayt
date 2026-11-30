"""Game flow for the pixel UI: title -> mode + fighter select -> stage -> battle.

Everything here is *added* around the existing GameManager objects - Gonzales_Logic_Code.py
is not modified. Each class has one job (SRP) and depends on the logic only through the
objects GameManager already exposes (status, timer, Tools.status_handler, Tools.animation).
"""
import random
from dataclasses import dataclass

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QApplication, QMessageBox, QShortcut

from Gonzales_Arena import THEMES, ArenaAnimation
from Gonzales_Characters import CharacterRoster, FighterSlot, SkillContext
from Gonzales_Logic_Code import SpriteAnimation
from Gonzales_Pixel import LogoArt, Palette
from Gonzales_Sound import ButtonClickSounds, SoundBoard, create_sound_board
from Gonzales_UI_Code import (PAGE_ABOUT, PAGE_HISTORY, PAGE_PVP, PAGE_SELECT, PAGE_SOLO, PAGE_STAGE,
                              PAGE_TITLE)


@dataclass
class MatchSetup:
    mode: str = "solo"            # "solo" | "pvp"
    p1: str = "axiom"
    p2: str = "pyra"              # player 2, or the CPU rival in solo
    theme: str = "DUSK CASTLE"

    @property
    def is_pvp(self):
        return self.mode == "pvp"

    def profiles(self):
        return CharacterRoster.get(self.p1), CharacterRoster.get(self.p2)


class LegacyAnimationSilencer:
    """Stops the sprite timers of the original Animation class (the arena replaces it)."""

    @staticmethod
    def silence(animation):
        for value in vars(animation).values():
            if isinstance(value, SpriteAnimation):
                value.stopAnim()


class ModeBridge:
    """Turns the MODE dropdown into clicks on the hidden SOLORB / PVPRB radio buttons."""

    def __init__(self, ui, operation_buttons):
        self.ui = ui
        self.operation_buttons = operation_buttons

    def clear_operations(self):
        # A still-checked operation would start a battle the moment the mode is clicked.
        for button in self.operation_buttons:
            button.setAutoExclusive(False)
            button.setChecked(False)
            button.setAutoExclusive(True)

    def apply(self, mode):
        self.clear_operations()
        (self.ui.PVPRB if mode == "pvp" else self.ui.SOLORB).click()


class SkillSystem:
    """Charges each fighter's skill on every landed hit and fires it when full."""

    def __init__(self, sound: SoundBoard):
        self.sound = sound
        self.entries = {}     # number -> dict(profile, slot, meter, input, arena, charge)

    def configure(self, arena, entries):
        self.arena = arena
        self.entries = {number: dict(entry, charge=0) for number, entry in entries.items()}
        for entry in self.entries.values():
            skill = entry["profile"].skill
            entry["meter"].set_skill(skill.name, skill.charge_needed, entry["profile"].color)

    def reset(self):
        for entry in self.entries.values():
            entry["charge"] = 0
            entry["meter"].set_charge(0)

    def register_hit(self, number):
        entry = self.entries.get(number)
        if entry is None:
            return
        entry["charge"] += 1
        entry["meter"].set_charge(entry["charge"])
        if entry["charge"] >= entry["profile"].skill.charge_needed:
            entry["charge"] = 0
            # Run after the logic finished processing this answer (it may reset the clock).
            QTimer.singleShot(60, lambda: self._activate(number))

    def _battle_running(self, entry):
        handler = entry["slot"].handler
        return (entry["input"].isEnabled() and handler.hearts > 0 and handler.score < handler.target_score
                and QApplication.activeModalWidget() is None)

    def _activate(self, number):
        entry = self.entries[number]
        entry["meter"].set_charge(0)
        if not self._battle_running(entry):
            return
        rival = self.entries.get(2 if number == 1 else 1)
        context = SkillContext(entry["slot"], rival["slot"] if rival else None)
        result = entry["profile"].skill.activate(context)
        self.sound.play("skill")
        self.sound.voice(f"skill_{entry['profile'].key}")
        color = entry["profile"].color
        self.arena.show_banner(entry["profile"].skill.name + "!", color, number)
        self.arena.float_text(number, result, color, big=True)
        entry["meter"].flash()


class SoloBattleObserver:
    """The solo logic never calls Animation, so this watches the solo HUD instead:
    score up = the player hits the CPU, hearts down = the CPU hits the player."""

    def __init__(self, ui, animation: ArenaAnimation, handler):
        self.ui = ui
        self.animation = animation
        self.handler = handler
        self.last_score = 0
        self.last_hearts = 3
        ui.score.valueChanged.connect(self._on_score)
        ui.Heart.valueChanged.connect(self._on_hearts)

    def reset(self):
        self.last_score = self.ui.score.int_value()
        self.last_hearts = self.ui.Heart.int_value()
        self._update_enemy_health(self.last_score)
        self.animation.arena.reset()

    def _update_enemy_health(self, score):
        target = self.handler.target_score
        self.ui.soloEnemyHealth.setText(f"{max(0, target - score)}/{target}")

    def _on_score(self, _text):
        score = self.ui.score.int_value()
        if score > self.last_score:
            arena = self.animation.arena
            self.animation.attackAnim(1)
            QTimer.singleShot(220, lambda: self.animation.hurtAnim(2))
        elif score < self.last_score:
            self.animation.arena.reset()
        self._update_enemy_health(score)
        self.last_score = score

    def _on_hearts(self, _text):
        hearts = self.ui.Heart.int_value()
        if hearts < self.last_hearts:
            arena = self.animation.arena
            arena.fighter(2).attack()          # the CPU does not charge a skill
            QTimer.singleShot(220, lambda: self.animation.hurtAnim(1))
            if hearts <= 0:
                QTimer.singleShot(500, arena.fighter(1).knock_out)
                QTimer.singleShot(650, arena.fighter(2).victory)
        self.last_hearts = hearts


class PvpBattleWatcher:
    """Adds KO / victory poses and time-out hits to the PVP arena by watching the HUD."""

    def __init__(self, ui, arena, target_score=10):
        self.ui, self.arena, self.target = ui, arena, target_score
        self.last = {1: None, 2: None}
        for number, heart, score in ((1, ui.Heart_3, ui.score_3), (2, ui.Heart_4, ui.score_4)):
            heart.valueChanged.connect(lambda _t, n=number, h=heart: self._on_hearts(n, h))
            score.valueChanged.connect(lambda _t, n=number, s=score: self._on_score(n, s))

    def reset(self):
        self.last = {1: self.ui.Heart_3.int_value(), 2: self.ui.Heart_4.int_value()}
        self.arena.reset()

    def _on_hearts(self, number, label):
        hearts = label.int_value()
        previous = self.last[number]
        rival = 2 if number == 1 else 1
        if previous is not None and hearts < previous:
            if self.arena.fighter(rival).state != "attack":   # no attack = the clock ran out
                self.arena.fighter(number).hurt()
                self.arena.float_text(number, "TIME UP!", Palette.RED)
            if hearts <= 0:
                QTimer.singleShot(500, self.arena.fighter(number).knock_out)
        elif previous is not None and hearts > previous and previous > 0:
            self.arena.float_text(number, f"+{hearts - previous} ♥", Palette.GREEN)
        self.last[number] = hearts

    def _on_score(self, number, label):
        if label.int_value() >= self.target:
            rival = 2 if number == 1 else 1
            QTimer.singleShot(500, self.arena.fighter(rival).knock_out)
            QTimer.singleShot(650, self.arena.fighter(number).victory)


class WindowBranding:
    """Py-Payt name and logo on the window, the taskbar and every dialog."""

    APP_ID = "Gonzales.PyPayt.Game"

    @classmethod
    def apply(cls, window):
        icon = LogoArt.icon()
        window.setWindowIcon(icon)
        QApplication.instance().setWindowIcon(icon)
        QApplication.instance().setApplicationName("Py-Payt")
        try:   # lets Windows show our icon in the taskbar instead of python.exe's
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(cls.APP_ID)
        except (AttributeError, OSError):
            pass


class BattleSoundCues:
    """Correct / wrong / time-out / countdown sounds, read from the HUD values the logic writes."""

    def __init__(self, ui, sound: SoundBoard):
        self.sound = sound
        self.last = {}
        for label in (ui.score, ui.score_3, ui.score_4):
            self._watch(label, self._on_score)
        for label in (ui.mistakes, ui.mistakes_3, ui.mistakes_4):
            self._watch(label, self._on_mistake)
        for label in (ui.Timer, ui.Timer_3, ui.Timer_4):
            self._watch(label, self._on_timer)

    def _watch(self, label, handler):
        self.last[label] = label.int_value()

        def changed(_text, label=label):
            old, new = self.last[label], label.int_value()
            self.last[label] = new
            handler(old, new)
        label.valueChanged.connect(changed)

    def _on_score(self, old, new):
        if new > old:
            self.sound.play("correct")

    def _on_mistake(self, old, new):
        if new > old:
            self.sound.play("wrong")

    def _on_timer(self, old, new):
        if new < old:
            if new == 0:
                self.sound.play("timeout")
            elif new <= 5:
                self.sound.play("tick")


class RoundAnnouncer:
    """Announces the end of a round. It reads the result dialog the logic opens
    (CONGRATULATIONS / GAME OVER / Player Eliminated), so no game rule is duplicated here."""

    def __init__(self, ui, sound: SoundBoard):
        self.ui, self.sound = ui, sound
        self._pending = False
        self._announced = None
        labels = (ui.score, ui.Heart, ui.mistakes, ui.score_3, ui.Heart_3, ui.mistakes_3,
                  ui.score_4, ui.Heart_4, ui.mistakes_4)
        for label in labels:
            label.valueChanged.connect(self._schedule)

    def _schedule(self, _text):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(150, self._inspect)

    def _inspect(self):
        self._pending = False
        box = QApplication.activeModalWidget()
        if not isinstance(box, QMessageBox) or box is self._announced:
            return
        self._announced = box
        title, text = box.windowTitle().upper(), box.text().upper()
        solo = self.ui.stackedWidget.currentIndex() == PAGE_SOLO
        if "CONGRATULATIONS" in title:
            self._finish("victory", "perfect" if solo else ("p2_wins" if "PLAYER 2" in text else "p1_wins"))
            if solo:
                self._final_pose(winner=1)
        elif "GAME OVER" in title:
            self.sound.play("ko")
            self._finish("defeat", "game_over")
            if solo:
                self._final_pose(winner=2)
        elif "ELIMINATED" in title:
            self.sound.play("ko")
            self.sound.voice("eliminated")

    def _finish(self, jingle, line):
        self.sound.stop_music()
        self.sound.play(jingle)
        self.sound.voice(line)

    def _final_pose(self, winner):
        arena = self.ui.soloArena
        arena.fighter(2 if winner == 1 else 1).knock_out()
        arena.fighter(winner).victory()


class FighterSelectScreen:
    """Mode dropdown, arena dropdown and the P1 / P2 character pickers."""

    def __init__(self, ui, setup: MatchSetup, sound: SoundBoard):
        self.ui, self.setup, self.sound = ui, setup, sound
        self.active = 1
        for card in ui.characterCards:
            card.clicked.connect(lambda _c=False, key=card.profile.key: self.pick(key))
        ui.p1Prev.clicked.connect(lambda: self.step(1, -1))
        ui.p1Next.clicked.connect(lambda: self.step(1, 1))
        ui.p2Prev.clicked.connect(lambda: self.step(2, -1))
        ui.p2Next.clicked.connect(lambda: self.step(2, 1))
        ui.modeDropdown.currentIndexChanged.connect(self._mode_changed)
        ui.arenaDropdown.currentTextChanged.connect(self._theme_changed)
        for key, number, direction in (("A", 1, -1), ("D", 1, 1), ("Left", 2, -1), ("Right", 2, 1)):
            shortcut = QShortcut(QKeySequence(key), ui.selectPage)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda n=number, d=direction: self.step(n, d))
        self.refresh()

    def _mode_changed(self, index):
        self.setup.mode = "pvp" if index == 1 else "solo"
        self.active = 1
        self.sound.play("confirm")
        self.refresh()

    def _theme_changed(self, text):
        if text in THEMES:
            self.setup.theme = text

    def pick(self, key):
        self.sound.voice(f"name_{key}")
        if self.active == 1:
            self.setup.p1 = key
            if self.setup.is_pvp:
                self.active = 2
        else:
            self.setup.p2 = key
            self.active = 1
        self.refresh()

    def step(self, number, direction):
        if number == 1:
            self.setup.p1 = CharacterRoster.step(self.setup.p1, direction)
        else:
            self.setup.p2 = CharacterRoster.step(self.setup.p2, direction)
        self.sound.play("cursor")
        self.sound.voice(f"name_{self.setup.p1 if number == 1 else self.setup.p2}")
        self.refresh()

    def refresh(self):
        ui, setup = self.ui, self.setup
        p1, p2 = setup.profiles()
        for prefix, profile in (("p1", p1), ("p2", p2)):
            getattr(ui, f"{prefix}Preview").set_profile(profile)
            getattr(ui, f"{prefix}Name").setText(profile.name)
            getattr(ui, f"{prefix}Title").setText(profile.title)
            getattr(ui, f"{prefix}SkillName").setText(f"► {profile.skill.name}")
            description = profile.skill.description if setup.is_pvp or prefix == "p2" else profile.skill.solo_description
            getattr(ui, f"{prefix}SkillDesc").setText(f"{description}  ({profile.skill.charge_needed} hits)")
            getattr(ui, f"{prefix}Stats").set_stats(profile.stats, profile.color)
        ui.p2Tag.setText("PLAYER 2" if setup.is_pvp else "CPU RIVAL")
        ui.p1Panel.set_edge(Palette.GOLD if self.active == 1 else Palette.P1)
        ui.p2Panel.set_edge(Palette.GOLD if setup.is_pvp and self.active == 2 else Palette.P2)
        for card in ui.characterCards:
            card.set_marks(card.profile.key == setup.p1, card.profile.key == setup.p2)
        if setup.is_pvp:
            ui.selectHint.setText(f"PLAYER {self.active}: CLICK A FIGHTER")
            ui.selectHint.setStyleSheet(f"color: {Palette.P1 if self.active == 1 else Palette.P2};")
        else:
            ui.selectHint.setText("CLICK A FIGHTER • ◄ ► PICKS THE CPU RIVAL")
            ui.selectHint.setStyleSheet(f"color: {Palette.GOLD};")


class GameFlowController:
    """Owns the whole screen flow and plugs the pixel arena into the existing GameManagers."""

    def __init__(self, window, ui, solo, player_1, player_2):
        self.window, self.ui = window, ui
        self.solo, self.player_1, self.player_2 = solo, player_1, player_2
        self.setup = MatchSetup()
        self._previous_page = PAGE_TITLE
        self._return_page = PAGE_TITLE

        WindowBranding.apply(window)
        self.sound = create_sound_board(window)
        self._click_sounds = ButtonClickSounds(self.sound, window)
        QApplication.instance().installEventFilter(self._click_sounds)
        ui.soloArena.sound = ui.pvpArena.sound = self.sound

        self.mode_bridge = ModeBridge(ui, solo.math_operation.operation_buttons)
        self.skills = SkillSystem(self.sound)
        self.select_screen = FighterSelectScreen(ui, self.setup, self.sound)
        self._install_arena_animations()
        self.solo_observer = SoloBattleObserver(ui, self.solo_animation, solo.Tools.status_handler)
        self.pvp_watcher = PvpBattleWatcher(ui, ui.pvpArena, player_1.Tools.status_handler.target_score)
        self.cues = BattleSoundCues(ui, self.sound)
        self.announcer = RoundAnnouncer(ui, self.sound)
        self._connect_navigation()
        self._connect_battle_controls()
        self._connect_sound_controls()
        self._randomize_title()
        QTimer.singleShot(300, self._enter_title_audio)

    # -- wiring ------------------------------------------------------------
    def _install_arena_animations(self):
        for manager in (self.solo, self.player_1, self.player_2):
            LegacyAnimationSilencer.silence(manager.animation)
        self.solo_animation = ArenaAnimation(self.ui.soloArena, self.skills.register_hit)
        self.pvp_animation = ArenaAnimation(self.ui.pvpArena, self.skills.register_hit)
        self.solo.Tools.animation = self.solo.animation = self.solo_animation
        for manager in (self.player_1, self.player_2):
            manager.Tools.animation = manager.animation = self.pvp_animation

    def _connect_navigation(self):
        ui = self.ui
        ui.stackedWidget.currentChanged.connect(self._on_page_changed)
        ui.startButton.clicked.connect(lambda: self.go(PAGE_SELECT))
        ui.quitButton.clicked.connect(self.window.close)
        ui.selectBackButton.clicked.connect(lambda: self.go(PAGE_TITLE))
        ui.selectContinueButton.clicked.connect(self._continue_to_stage)
        ui.stageBackButton.clicked.connect(lambda: self.go(PAGE_SELECT))
        ui.stageMenuButton.clicked.connect(lambda: self.go(PAGE_TITLE))
        ui.stageHistoryButton.clicked.connect(ui.HistoryButton.click)
        ui.stageAboutButton.clicked.connect(ui.pb4.click)
        # Main.home() sends BACK to page 0; send the player back to where they came from instead.
        ui.pb3.clicked.connect(self._return_from_info)
        ui.pb5.clicked.connect(self._return_from_info)
        ui.page.setFocusPolicy(Qt.ClickFocus)
        QShortcut(QKeySequence("Return"), ui.titlePage).activated.connect(ui.startButton.click)

    def _connect_battle_controls(self):
        ui = self.ui
        for entry, submit in ((ui.Le1, ui.Submit), (ui.Le1_2, ui.Submit_2), (ui.Le1_3, ui.Submit_3)):
            entry.returnPressed.connect(submit.click)
        ui.Retry.clicked.connect(self._reset_solo_battle)
        ui.Retry_2.clicked.connect(self._reset_pvp_battle)
        ui.soloQuitButton.clicked.connect(self._quit_solo)
        ui.pvpQuitButton.clicked.connect(self._quit_pvp)

    # -- navigation --------------------------------------------------------
    def go(self, page):
        self.ui.stackedWidget.setCurrentIndex(page)

    def _on_page_changed(self, index):
        if index in (PAGE_ABOUT, PAGE_HISTORY) and self._previous_page not in (PAGE_ABOUT, PAGE_HISTORY):
            self._return_page = self._previous_page
        self._previous_page = index
        if index == PAGE_STAGE:
            self._refresh_stage()
            self.sound.music("menu")
        elif index == PAGE_SOLO:
            self._prepare_solo_battle()
            self._enter_battle_audio()
        elif index == PAGE_PVP:
            self._prepare_pvp_battle()
            self._enter_battle_audio()
        elif index == PAGE_TITLE:
            self._randomize_title()
            self._enter_title_audio()
        elif index == PAGE_SELECT:
            self.sound.music("menu")
            self.sound.voice("choose")

    def _enter_title_audio(self):
        if self.ui.stackedWidget.currentIndex() != PAGE_TITLE:
            return
        self.sound.music("menu")
        self.sound.voice("title")

    def _enter_battle_audio(self):
        self.sound.music("battle")
        QTimer.singleShot(250, lambda: self.sound.voice("fight"))

    def _connect_sound_controls(self):
        ui = self.ui
        for button in (ui.soundButton, ui.stageSoundButton):
            button.clicked.connect(self._toggle_sound)
        shortcut = QShortcut(QKeySequence("Ctrl+M"), self.window)
        shortcut.setContext(Qt.ApplicationShortcut)
        shortcut.activated.connect(self._toggle_sound)
        self._update_sound_labels()

    def _toggle_sound(self):
        self.sound.toggle_mute()
        self._update_sound_labels()

    def _update_sound_labels(self):
        text = "SOUND: OFF" if self.sound.muted else "SOUND: ON"
        for button in (self.ui.soundButton, self.ui.stageSoundButton):
            button.setText(text)
            button.update()

    def _return_from_info(self):
        target = self._return_page if self._return_page in (PAGE_TITLE, PAGE_STAGE, PAGE_SELECT) else PAGE_TITLE
        self.go(target)

    def _continue_to_stage(self):
        self.mode_bridge.apply(self.setup.mode)
        self.go(PAGE_STAGE)

    def _refresh_stage(self):
        p1, p2 = self.setup.profiles()
        ui = self.ui
        ui.stageP1Sprite.set_profile(p1)
        ui.stageP2Sprite.set_profile(p2)
        ui.stageP1Name.setText(f"P1 {p1.name}")
        ui.stageP2Name.setText(f"{'P2' if self.setup.is_pvp else 'CPU'} {p2.name}")
        ui.stageModeLabel.setText(f"{'PVP' if self.setup.is_pvp else 'SOLO'} • {self.setup.theme}")

    def _randomize_title(self):
        a, b = random.sample(CharacterRoster.all(), 2)
        self.ui.titleArena.set_theme(random.choice(list(THEMES)))
        self.ui.titleArena.set_fighters(a, b)

    # -- battles -----------------------------------------------------------
    def _slot(self, manager, timer_label):
        return FighterSlot(manager.Tools.status_handler, manager.status, manager.timer, timer_label, self.ui)

    def _prepare_solo_battle(self):
        ui = self.ui
        p1, rival = self.setup.profiles()
        ui.soloArena.set_theme(self.setup.theme)
        ui.soloArena.set_fighters(p1, rival)
        ui.lb7.setText(f"P1 {p1.name}")
        ui.soloEnemyName.setText(f"CPU {rival.name}")
        ui.Heart.reset_scale()
        self.skills.configure(ui.soloArena, {
            1: {"profile": p1, "slot": self._slot(self.solo, ui.Timer), "meter": ui.soloSkillMeter, "input": ui.Le1},
        })
        self.solo_observer.reset()
        QTimer.singleShot(0, ui.Le1.setFocus)

    def _prepare_pvp_battle(self):
        ui = self.ui
        p1, p2 = self.setup.profiles()
        ui.pvpArena.set_theme(self.setup.theme)
        ui.pvpArena.set_fighters(p1, p2)
        ui.player1.setText(f"P1 {p1.name}")
        ui.player1_2.setText(f"{p2.name} P2")
        ui.Heart_3.reset_scale()
        ui.Heart_4.reset_scale()
        self.skills.configure(ui.pvpArena, {
            1: {"profile": p1, "slot": self._slot(self.player_1, ui.Timer_3), "meter": ui.p1SkillMeter, "input": ui.Le1_2},
            2: {"profile": p2, "slot": self._slot(self.player_2, ui.Timer_4), "meter": ui.p2SkillMeter, "input": ui.Le1_3},
        })
        self.pvp_watcher.reset()
        QTimer.singleShot(0, ui.page.setFocus)   # nobody's clock starts until they click their box

    def _reset_solo_battle(self):
        self._enter_battle_audio()
        self.skills.reset()
        self.ui.Heart.reset_scale()
        self.solo_observer.reset()

    def _reset_pvp_battle(self):
        self._enter_battle_audio()
        self.skills.reset()
        self.ui.Heart_3.reset_scale()
        self.ui.Heart_4.reset_scale()
        self.pvp_watcher.reset()
        QTimer.singleShot(0, self.ui.page.setFocus)

    def _quit_solo(self):
        self.solo.timer._stop()
        self.solo.renew.try_again(self.ui)        # existing logic: clears stats, back to page 0

    def _quit_pvp(self):
        self.window.TryAnother_PVP(self.ui, self.player_1, self.player_2)   # existing Main logic
        self.go(PAGE_STAGE)
