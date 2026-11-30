"""Sound for Py-Payt: retro SFX, chiptune music and announcer / fighter voices.

Same design as the rest of the project:
- SoundBoard is the abstraction every screen depends on (dependency inversion).
- QtSoundBoard plays the WAVs made by tools/build_sounds.py; SilentSoundBoard is a no-op
  stand-in when audio is unavailable - both are interchangeable (Liskov substitution).
- ButtonClickSounds adds a click to every button without touching any button class.
"""
from abc import ABC, abstractmethod
from pathlib import Path

from PyQt5.QtCore import QEvent, QObject, QUrl
from PyQt5.QtWidgets import QAbstractButton, QComboBox

SOUND_DIR = Path(__file__).resolve().parent / "public" / "sounds"


class SoundBoard(ABC):
    @abstractmethod
    def play(self, name):
        """One-shot sound effect from sounds/sfx."""

    @abstractmethod
    def voice(self, name):
        """Voice line from sounds/voice (a new line cuts the previous one)."""

    @abstractmethod
    def music(self, name):
        """Loops a track from sounds/music; does nothing if it is already playing."""

    @abstractmethod
    def stop_music(self):
        pass

    @abstractmethod
    def set_muted(self, muted):
        pass

    @property
    @abstractmethod
    def muted(self):
        pass

    def toggle_mute(self):
        self.set_muted(not self.muted)
        return self.muted


class SilentSoundBoard(SoundBoard):
    def __init__(self):
        self._muted = True

    def play(self, name):
        pass

    def voice(self, name):
        pass

    def music(self, name):
        pass

    def stop_music(self):
        pass

    def set_muted(self, muted):
        self._muted = muted

    def shutdown(self):
        pass

    @property
    def muted(self):
        return self._muted


class QtSoundBoard(SoundBoard):
    VOLUME = {"sfx": 0.55, "voice": 1.0, "music": 0.32}

    def __init__(self, parent=None):
        from PyQt5.QtMultimedia import QSoundEffect
        self._effect_class = QSoundEffect
        self._parent = parent
        self._cache = {}
        self._current_voice = None
        self._current_music = None
        self._music_name = None
        self._muted = False

    def _effect(self, folder, name):
        key = (folder, name)
        if key not in self._cache:
            path = SOUND_DIR / folder / f"{name}.wav"
            if not path.exists():
                self._cache[key] = None
                return None
            effect = self._effect_class(self._parent)
            effect.setSource(QUrl.fromLocalFile(str(path)))
            effect.setVolume(self.VOLUME[folder])
            self._cache[key] = effect
        return self._cache[key]

    def warm_up(self, interval_ms=60):
        """Loads the sounds one by one in the background so startup never freezes."""
        from PyQt5.QtCore import QTimer
        queue = [(folder, path.stem) for folder in ("sfx", "voice", "music")
                 for path in sorted((SOUND_DIR / folder).glob("*.wav"))]
        timer = QTimer(self._parent)
        timer.setInterval(interval_ms)

        def load_next():
            if not queue:
                timer.stop()
                return
            self._effect(*queue.pop(0))
        timer.timeout.connect(load_next)
        timer.start()
        self._warm_timer = timer

    def shutdown(self):
        """Stops every sound before Qt tears down (avoids crashes on exit)."""
        for effect in self._cache.values():
            if effect:
                effect.stop()
        self._current_music = self._current_voice = None

    def play(self, name):
        effect = self._effect("sfx", name)
        if effect and not self._muted:
            effect.play()

    def voice(self, name):
        effect = self._effect("voice", name)
        if not effect or self._muted:
            return
        if self._current_voice and self._current_voice is not effect:
            self._current_voice.stop()
        self._current_voice = effect
        effect.play()

    def music(self, name):
        if name == self._music_name and self._current_music and self._current_music.isPlaying():
            return
        self.stop_music()
        self._music_name = name
        effect = self._effect("music", name)
        if effect is None:
            return
        effect.setLoopCount(self._effect_class.Infinite)
        self._current_music = effect
        if not self._muted:
            effect.play()

    def stop_music(self):
        if self._current_music:
            self._current_music.stop()
        self._current_music = None
        self._music_name = None

    def set_muted(self, muted):
        self._muted = muted
        for effect in self._cache.values():
            if effect:
                effect.setMuted(muted)
        if not muted and self._current_music and not self._current_music.isPlaying():
            self._current_music.play()

    @property
    def muted(self):
        return self._muted


def create_sound_board(parent=None) -> SoundBoard:
    """QtSoundBoard when QtMultimedia and the sound files exist, otherwise a silent board."""
    try:
        if not (SOUND_DIR / "sfx").exists():
            return SilentSoundBoard()
        board = QtSoundBoard(parent)
        board.warm_up()
        from PyQt5.QtWidgets import QApplication
        QApplication.instance().aboutToQuit.connect(board.shutdown)
        return board
    except ImportError:
        return SilentSoundBoard()


class ButtonClickSounds(QObject):
    """Application-wide event filter: every enabled button / dropdown press gives a click."""

    def __init__(self, board: SoundBoard, parent=None):
        super().__init__(parent)
        self.board = board

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress:
            if isinstance(obj, QAbstractButton) and obj.isEnabled():
                self.board.play("click")
            elif isinstance(obj, QComboBox) and obj.isEnabled():
                self.board.play("cursor")
        return False
