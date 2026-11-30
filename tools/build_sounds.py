"""Generates every Py-Payt sound into public/sounds/ - nothing is downloaded.

  sfx/    retro sound effects synthesised with square / triangle / noise waves
  music/  two looping chiptune tracks (menu + battleground)
  voice/  arcade-announcer and character voice lines, recorded with the Windows
          speech engine (SAPI) and then crushed / pitched / echoed for a retro feel

Run:  python tools/build_sounds.py            (all)
      python tools/build_sounds.py --no-voice (skip SAPI, e.g. on non-Windows)
"""
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 22050
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public" / "sounds"
RNG = np.random.default_rng(1983)


# ---------------------------------------------------------------------------
# synthesis helpers
# ---------------------------------------------------------------------------
def seconds(duration):
    return np.arange(int(SR * duration)) / SR


def osc(freq, duration, wave_type="square", duty=0.5):
    n = int(SR * duration)
    freq = np.broadcast_to(np.asarray(freq, dtype=float), (n,)) if np.ndim(freq) else np.full(n, float(freq))
    phase = np.cumsum(freq / SR) % 1.0
    if wave_type == "square":
        return np.where(phase < duty, 1.0, -1.0)
    if wave_type == "triangle":
        return 4 * np.abs(phase - 0.5) - 1
    if wave_type == "saw":
        return 2 * phase - 1
    if wave_type == "sine":
        return np.sin(2 * np.pi * phase)
    raise ValueError(wave_type)


def noise(duration, hold=1):
    n = int(SR * duration)
    raw = RNG.uniform(-1, 1, n // hold + 1)
    return np.repeat(raw, hold)[:n]


def sweep(f0, f1, duration):
    return np.geomspace(f0, f1, int(SR * duration))


def env(n, attack=0.005, decay=8.0):
    t = np.arange(n) / SR
    shape = np.exp(-t * decay)
    a = max(1, int(SR * attack))
    shape[:a] *= np.linspace(0, 1, a)
    return shape


def lowpass(x, alpha):
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def crush(x, bits=6, hold=2):
    levels = 2 ** (bits - 1)
    y = np.round(x * levels) / levels
    return np.repeat(y[::hold], hold)[:len(x)]


def concat(*parts):
    return np.concatenate(parts)


def mix(*tracks):
    n = max(len(t) for t in tracks)
    out = np.zeros(n)
    for t in tracks:
        out[:len(t)] += t
    return out


def note_freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


NOTE_INDEX = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def midi(name):
    pitch, octave = name[:-1], int(name[-1])
    return 12 * (octave + 1) + NOTE_INDEX[pitch]


def tone(name, duration, wave_type="square", duty=0.5, decay=6.0, volume=0.5):
    if name is None:
        return np.zeros(int(SR * duration))
    x = osc(note_freq(midi(name)), duration, wave_type, duty)
    shaped = x * env(len(x), 0.004, decay)
    release = min(len(x), int(SR * 0.012))
    shaped[-release:] *= np.linspace(1, 0, release)
    return shaped * volume


def write_wav(path, samples, normalize=0.85):
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(samples)) or 1.0
    data = np.clip(samples / peak * normalize, -1, 1)
    fade = min(len(data), int(SR * 0.004))
    data[-fade:] *= np.linspace(1, 0, fade)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((data * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as f:
        rate, width, channels = f.getframerate(), f.getsampwidth(), f.getnchannels()
        raw = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(float) / 32768
    if channels == 2:
        raw = raw.reshape(-1, 2).mean(axis=1)
    if rate != SR:
        raw = np.interp(np.arange(0, len(raw), rate / SR), np.arange(len(raw)), raw)
    return raw


# ---------------------------------------------------------------------------
# sound effects
# ---------------------------------------------------------------------------
def build_sfx():
    sfx = {}
    sfx["click"] = concat(tone("E6", 0.025, duty=0.25, decay=30), tone("B6", 0.03, duty=0.25, decay=40))
    sfx["cursor"] = tone("A5", 0.035, duty=0.125, decay=50)
    sfx["confirm"] = concat(*[tone(n, 0.045, duty=0.25, decay=20) for n in ("C6", "E6", "G6")],
                            tone("C7", 0.12, duty=0.25, decay=12))
    sfx["back"] = concat(tone("G5", 0.05, duty=0.25, decay=20), tone("C5", 0.09, duty=0.25, decay=18))
    sfx["tick"] = tone("C7", 0.03, duty=0.5, decay=60, volume=0.4)

    hit = noise(0.12, hold=2) * env(int(SR * 0.12), 0.001, 30)
    thump = osc(sweep(160, 40, 0.12), 0.12, "square") * env(int(SR * 0.12), 0.001, 25)
    sfx["hit"] = mix(hit * 0.7, thump * 0.6)

    swoosh = noise(0.18) * np.hanning(int(SR * 0.18))
    sfx["fx_slash"] = mix(lowpass(swoosh, 0.6) * 0.8, osc(sweep(1800, 500, 0.18), 0.18, "square", 0.125) * 0.12)

    roar = lowpass(noise(0.35, hold=3), 0.25) * env(int(SR * 0.35), 0.02, 5)
    sfx["fx_fireball"] = mix(roar, osc(sweep(400, 90, 0.35), 0.35, "square", 0.25) * env(int(SR * 0.35), 0.01, 6) * 0.35)

    sparkle = concat(*[tone(n, 0.04, "triangle", decay=25) for n in ("E7", "B6", "G7", "D7", "A7")])
    sfx["fx_ice"] = mix(sparkle, noise(0.2, hold=1) * env(int(SR * 0.2), 0.001, 20) * 0.25)

    crackle = noise(0.3, hold=1) * (RNG.uniform(0, 1, int(SR * 0.3)) > 0.6)
    gate = np.repeat(RNG.uniform(0.2, 1, 31), int(SR * 0.01))[:int(SR * 0.3)]
    sfx["fx_lightning"] = mix(crackle * gate * env(int(SR * 0.3), 0.001, 6),
                              osc(60, 0.3, "square") * env(int(SR * 0.3), 0.001, 10) * 0.3)

    whistle = osc(sweep(900, 2400, 0.12), 0.12, "square", 0.125) * env(int(SR * 0.12), 0.002, 12)
    sfx["fx_arrow"] = concat(whistle * 0.4, sfx["hit"][: int(SR * 0.05)] * 0.6)

    wobble = osc(sweep(220, 55, 0.4) * (1 + 0.08 * np.sin(2 * np.pi * 18 * seconds(0.4))), 0.4, "square", 0.3)
    sfx["fx_shadow"] = mix(wobble * env(int(SR * 0.4), 0.02, 4) * 0.5,
                           osc(sweep(233, 58, 0.4), 0.4, "square", 0.5) * env(int(SR * 0.4), 0.02, 4) * 0.3)

    sfx["correct"] = concat(tone("E6", 0.07, duty=0.25, decay=10), tone("B6", 0.16, duty=0.25, decay=8))
    buzz = osc(110 * (1 + 0.03 * np.sin(2 * np.pi * 12 * seconds(0.28))), 0.28, "square", 0.5)
    sfx["wrong"] = buzz * env(len(buzz), 0.002, 4) * 0.6
    sfx["timeout"] = concat(tone("A3", 0.12, decay=4), tone("F3", 0.25, decay=4))

    power = concat(*[tone(n, 0.05, duty=0.25, decay=10) for n in ("C5", "E5", "G5", "C6", "E6", "G6")],
                   tone("C7", 0.25, duty=0.125, decay=5))
    sfx["skill"] = mix(power, osc(sweep(200, 1600, 0.55), 0.55, "triangle") * env(int(SR * 0.55), 0.01, 3) * 0.3)

    boom = lowpass(noise(0.9, hold=4), 0.3) * env(int(SR * 0.9), 0.001, 4)
    sfx["ko"] = mix(boom, osc(sweep(120, 30, 0.9), 0.9, "square") * env(int(SR * 0.9), 0.001, 3) * 0.5)

    lead = concat(*[tone(n, 0.12, duty=0.25, decay=6) for n in ("C5", "E5", "G5", "C6")],
                  tone("G5", 0.12, duty=0.25, decay=6), tone("C6", 0.7, duty=0.25, decay=2.5))
    harm = concat(*[tone(n, 0.12, "triangle", decay=6) for n in ("E4", "G4", "C5", "E5")],
                  tone("E5", 0.12, "triangle", decay=6), tone("E5", 0.7, "triangle", decay=2.5))
    sfx["victory"] = mix(lead, harm * 0.8)

    sad = concat(*[tone(n, 0.28, duty=0.5, decay=3) for n in ("G4", "F#4", "F4")], tone("E4", 0.9, duty=0.5, decay=1.8))
    sfx["defeat"] = mix(sad, concat(*[tone(n, 0.28, "triangle", decay=3) for n in ("C3", "B2", "A#2")],
                                    tone("A2", 0.9, "triangle", decay=1.8)))
    for name, samples in sfx.items():
        write_wav(OUT / "sfx" / f"{name}.wav", samples)
    return list(sfx)


# ---------------------------------------------------------------------------
# chiptune music
# ---------------------------------------------------------------------------
def sequence(notes, bpm, wave_type="square", duty=0.5, decay=4.0, volume=0.5):
    beat = 60.0 / bpm
    return concat(*[tone(n, b * beat, wave_type, duty, decay, volume) for n, b in notes])


def drums(pattern, bpm, bars):
    """pattern: 16 steps per bar of 'k' kick, 's' snare, 'h' hat, '.' rest."""
    step = 60.0 / bpm / 4
    n = int(SR * step)
    kick = osc(sweep(150, 45, step), step, "sine") * env(n, 0.001, 18) * 0.9
    snare = (noise(step, hold=1) * 0.6 + osc(190, step, "triangle") * 0.3) * env(n, 0.001, 22)
    hat = noise(step, hold=1) * env(n, 0.001, 70) * 0.25
    sounds = {"k": kick, "s": snare, "h": hat, ".": np.zeros(n)}
    return np.tile(concat(*[sounds[c] for c in pattern]), bars)


def arpeggio(chords, bpm, octave_shift=0, volume=0.18):
    """Fast 16th-note arpeggios over a list of (chord tones) per bar."""
    out = []
    for chord in chords:
        for i in range(16):
            out.append((chord[i % len(chord)], 0.25))
    return sequence(out, bpm, "square", 0.125, 14, volume)


def bassline(roots, bpm, volume=0.55):
    notes = []
    for root in roots:
        low, high = root, root[:-1] + str(int(root[-1]) + 1)
        notes += [(low, 0.5), (high, 0.5)] * 4
    return sequence(notes, bpm, "triangle", 0.5, 3, volume)


def build_music():
    bpm = 112
    melody = [("E5", 1), ("A5", .5), ("B5", .5), ("C6", 1), ("B5", .5), ("A5", .5),
              ("F5", 1.5), ("A5", .5), ("C6", 1), ("A5", 1),
              ("G5", 1), ("E5", .5), ("G5", .5), ("C6", 1.5), ("B5", .5),
              ("B5", 1), ("G5", 1), ("D5", 1), ("G5", 1),
              ("A5", .5), ("C6", .5), ("E6", 1), ("D6", .5), ("C6", .5), ("B5", 1),
              ("C6", 1), ("A5", 1), ("F5", 1), ("A5", 1),
              ("G5", .5), ("A5", .5), ("G5", .5), ("E5", .5), ("C5", 1), ("E5", 1),
              ("B4", 1), ("D5", 1), ("E5", 2)]
    chords = [("A4", "C5", "E5"), ("F4", "A4", "C5"), ("C4", "E4", "G4"), ("G4", "B4", "D5")] * 2
    menu = mix(sequence(melody, bpm, "square", 0.25, 2.5, 0.42),
               arpeggio(chords, bpm),
               bassline(["A2", "F2", "C3", "G2"] * 2, bpm),
               drums("k...h...s...h...k.k.h...s...h..h", bpm, 4) * 0.8)
    write_wav(OUT / "music" / "menu.wav", menu, 0.7)

    bpm = 150
    melody = [("E5", .5), ("E5", .5), ("G5", .5), ("E5", .5), ("B5", 1), ("A5", .5), ("G5", .5),
              ("E5", .5), ("G5", .5), ("C6", 1), ("B5", .5), ("G5", .5), ("E5", 1),
              ("F#5", .5), ("A5", .5), ("D6", 1), ("C6", .5), ("A5", .5), ("F#5", 1),
              ("D#5", 1), ("F#5", 1), ("B5", 1.5), ("A5", .5),
              ("G5", .5), ("B5", .5), ("E6", 1), ("D6", .5), ("B5", .5), ("G5", 1),
              ("A5", .5), ("G5", .5), ("E5", 1), ("G5", .5), ("A5", .5), ("C6", 1),
              ("B5", .5), ("A5", .5), ("F#5", .5), ("D5", .5), ("A5", 1), ("F#5", 1),
              ("D#5", .5), ("F#5", .5), ("A5", .5), ("B5", .5), ("D#6", 2)]
    chords = [("E4", "G4", "B4"), ("C4", "E4", "G4"), ("D4", "F#4", "A4"), ("B3", "D#4", "F#4")] * 2
    roots = ["E2", "C2", "D2", "B1"] * 2
    battle = mix(sequence(melody, bpm, "square", 0.25, 3, 0.42),
                 arpeggio(chords, bpm, volume=0.15),
                 bassline(roots, bpm, 0.6),
                 drums("k.h.s.h.k.k.s.hh", bpm, 8) * 0.9)
    write_wav(OUT / "music" / "battle.wav", battle, 0.7)
    return ["menu", "battle"]


# ---------------------------------------------------------------------------
# voices (Windows SAPI + retro processing)
# ---------------------------------------------------------------------------
# key: (text spoken, voice "david"/"zira", sapi pitch -10..10, rate -10..10, style)
VOICE_LINES = {
    "title": ("Pie Pyte!", "david", -6, -2, "announcer"),
    "choose": ("Choose your fighter!", "david", -6, -1, "announcer"),
    "fight": ("Ready? Fight!", "david", -6, 0, "announcer"),
    "ko": ("K. O.!", "david", -7, -3, "announcer"),
    "perfect": ("Perfect!", "david", -6, -2, "announcer"),
    "you_win": ("You win!", "david", -6, -2, "announcer"),
    "game_over": ("Game over.", "david", -8, -3, "announcer"),
    "p1_wins": ("Player one wins!", "david", -6, -1, "announcer"),
    "p2_wins": ("Player two wins!", "david", -6, -1, "announcer"),
    "eliminated": ("Eliminated!", "david", -6, -1, "announcer"),
    # Tekken-style name call when a fighter is selected
    "name_axiom": ("Axiom!", "david", -6, -2, "announcer"),
    "name_pyra": ("Pie-rah!", "david", -6, -2, "announcer"),
    "name_glacia": ("Glay-sha!", "david", -6, -2, "announcer"),
    "name_voltex": ("Voltex!", "david", -6, -2, "announcer"),
    "name_sylva": ("Sill-vah!", "david", -6, -2, "announcer"),
    "name_umbra": ("Umbra!", "david", -6, -2, "announcer"),
    # each fighter shouts their own skill in their own voice
    "skill_axiom": ("Ee-jiss Shield!", "david", 2, 1, "hero"),
    "skill_pyra": ("Inferno Blast!", "zira", -2, 1, "fire"),
    "skill_glacia": ("Time Freeze!", "zira", 6, 0, "ice"),
    "skill_voltex": ("Debug Protocol!", "david", 0, -1, "robot"),
    "skill_sylva": ("Thorn Snare!", "zira", 2, 1, "hero"),
    "skill_umbra": ("Soul Siphon!", "david", -10, -3, "demon"),
}

STYLES = {   # pitch factor (<1 = deeper), drive, echo, bit depth
    "announcer": (0.86, 2.4, 0.32, 8),
    "hero": (1.0, 2.0, 0.18, 8),
    "fire": (1.0, 3.0, 0.15, 7),
    "ice": (1.08, 1.6, 0.35, 8),
    "robot": (0.95, 2.2, 0.12, 6),
    "demon": (0.7, 2.8, 0.40, 7),
}


def sapi_record(text, voice_name, pitch, rate, path):
    import comtypes.client as cc
    voice = cc.CreateObject("SAPI.SpVoice")
    from comtypes.gen import SpeechLib
    tokens = voice.GetVoices()
    for i in range(tokens.Count):
        if voice_name.lower() in tokens.Item(i).GetDescription().lower():
            voice.Voice = tokens.Item(i)
            break
    stream = cc.CreateObject("SAPI.SpFileStream")
    audio_format = cc.CreateObject("SAPI.SpAudioFormat")
    audio_format.Type = SpeechLib.SAFT22kHz16BitMono
    stream.Format = audio_format
    stream.Open(str(path), SpeechLib.SSFMCreateForWrite)
    voice.AudioOutputStream = stream
    voice.Speak(f'<pitch absmiddle="{pitch}"><rate absspeed="{rate}">{text}</rate></pitch>', SpeechLib.SVSFIsXML)
    stream.Close()


def retro_voice(samples, style):
    pitch, drive, echo, bits = STYLES[style]
    voiced = np.abs(samples) > 0.01
    if voiced.any():
        idx = np.where(voiced)[0]
        samples = samples[max(0, idx[0] - 200): idx[-1] + 400]
    samples = samples / (np.max(np.abs(samples)) or 1)
    if pitch != 1.0:                                     # resample = tape-style pitch shift
        positions = np.arange(0, len(samples), pitch)
        samples = np.interp(positions, np.arange(len(samples)), samples)
    if style == "robot":                                 # ring modulation
        samples = samples * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 70 * np.arange(len(samples)) / SR)))
    if style == "fire":
        samples = samples + lowpass(noise(len(samples) / SR, 2), 0.3) * 0.06
    out = np.tanh(samples * drive) / np.tanh(drive)      # arcade-speaker saturation
    out = crush(out, bits, 2)
    tail = np.zeros(int(SR * 0.45))
    out = concat(out, tail)
    for delay, gain in ((0.11, echo), (0.22, echo * 0.5)):
        shift = int(SR * delay)
        out[shift:] += out[:-shift] * gain
    return out


def build_voices():
    built = []
    with tempfile.TemporaryDirectory() as tmp:
        for key, (text, voice_name, pitch, rate, style) in VOICE_LINES.items():
            raw_path = Path(tmp) / f"{key}.wav"
            sapi_record(text, voice_name, pitch, rate, raw_path)
            write_wav(OUT / "voice" / f"{key}.wav", retro_voice(read_wav(raw_path), style), 0.95)
            built.append(key)
    return built


if __name__ == "__main__":
    print("sfx:", ", ".join(build_sfx()))
    print("music:", ", ".join(build_music()))
    if "--no-voice" not in sys.argv:
        print("voice:", ", ".join(build_voices()))
    print("written to", OUT)
