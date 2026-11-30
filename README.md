<p align="center">
  <img src="public/assets/PyPayt_Wordmark.png" alt="Py-Payt logo" width="480">
</p>

<p align="center"><b>The Mastering Math Problem: a retro pixel fighting game where math is your weapon.</b></p>

Py-Payt is a PyQt5 desktop game. Solve math problems to land hits, fight a CPU rival or a friend,
and unleash your fighter's unique skill. It began in 2023 as my first Python program, built to
learn the fundamentals of **OOP** and the **SOLID** principles. It has since been rebuilt with a
pixel-art UI, characters, an arena and chiptune sound, while keeping the original game logic.

## Screenshots

| Title screen | Fighter select |
| :---: | :---: |
| ![Title screen](public/screenshots/01_title.png) | ![Fighter select](public/screenshots/02_fighter_select.png) |
| **Stage select** | **PVP battle: Axiom fires AEGIS SHIELD** |
| ![Stage select](public/screenshots/03_stage_select.png) | ![PVP battle](public/screenshots/04_pvp_battle.png) |
| **Solo battle: Glacia fires TIME FREEZE** | **How to play** |
| ![Solo battle](public/screenshots/05_solo_battle.png) | ![How to play](public/screenshots/06_how_to_play.png) |

## Features

- **Game flow:** title → mode dropdown (Solo / PVP) → fighter select → math stage → battle.
- **Two modes:** Solo against a CPU rival, or local PVP where Player 1 and Player 2 each pick a fighter.
- **12 math stages:** addition, subtraction, multiplication, division, square root, algebra,
  calculus, statistics, factorial, physics, geometry and logarithm. Each has a pixel icon and a time limit.
- **6 pixel fighters**, each with its own attack effect and skill.
- **3 arenas:** Dusk Castle, Frost Peak and Lava Forge, with animated torches, fireflies, snow or embers.
- **Retro sound:** chiptune menu and battle music, arcade SFX, button clicks, an announcer
  that calls each fighter's name when you pick them, and each fighter shouting their own skill.
- **Responsive:** every screen scales from 960×640 up to full screen.

## Fighters

Every hit you land charges your skill bar. When it is full, the skill fires automatically.

| Fighter | Class | Skill | Effect | Charge |
| --- | --- | --- | --- | :---: |
| **Axiom** | The Iron Proof | Aegis Shield | Restore 1 heart | 3 hits |
| **Pyra** | Cinder Sage | Inferno Blast | Burn 1 heart from the rival (never the last one) | 4 hits |
| **Glacia** | Frost Ninja | Time Freeze | +10 seconds on your clock | 3 hits |
| **Voltex** | Storm Mech | Debug Protocol | Erase 1 mistake | 4 hits |
| **Sylva** | Grove Ranger | Thorn Snare | −8 seconds on the rival's clock | 3 hits |
| **Umbra** | Shade Reaper | Soul Siphon | Steal 1 heart | 5 hits |

In Solo, skills that target a rival give you a bonus instead (for example, extra seconds).

## How to run

Requires **Python 3.10+** and **PyQt5** (the QtMultimedia part of PyQt5 is used for sound).

```bash
pip install PyQt5
python Gonzales_Main.py
```

## Controls

| Action | Input |
| --- | --- |
| Submit an answer | `Enter` or the **ATTACK!** button |
| Start your clock in PVP | Click your own answer box |
| Change fighter (select screen) | P1: `A` / `D`, P2: `←` / `→`, or the ◄ ► buttons |
| Mute / unmute | `Ctrl+M` or the **SOUND** button |

## Project structure

| File | Responsibility |
| --- | --- |
| `Gonzales_Logic_Code.py` | Original game logic: questions, scoring, timers, game states (2023) |
| `Gonzales_Main.py` | Entry point: creates the window and the solo / player 1 / player 2 game managers |
| `Gonzales_UI_Code.py` | Pixel UI layout; keeps every widget name the logic uses |
| `Gonzales_GameFlow.py` | Screen flow, mode bridge, skill system and battle sound cues |
| `Gonzales_Characters.py` | Fighter sprites, profiles and the `Skill` classes |
| `Gonzales_Arena.py` | Animated pixel arena and `ArenaAnimation` |
| `Gonzales_Widgets.py` | Pixel buttons, operation cards, HUD meters and the stylesheet |
| `Gonzales_Pixel.py` | Palette, pixel font loader, pixel-grid drawing, operation icons, logo |
| `Gonzales_Sound.py` | `SoundBoard` abstraction for music, SFX and voices |
| `tools/` | Scripts that regenerate the font, logo and sounds |
| `public/` | Fonts, sounds, sprites, logo and screenshots |

## OOP and SOLID

The project demonstrates the four pillars of OOP:

- **Encapsulation:** `Timer` guards its countdown with a validated property, and
  `QuestionFormat` keeps its question and answer private.
- **Abstraction:** `QuestionBase`, `Status`, `GameUpdate`, `GameChecking`, `GameRetry`,
  `Skill` and `SoundBoard` define *what* must happen, not how.
- **Inheritance:** `SoloStatus` / `PlayerOneStatus` / `PlayerTwoStatus`, one question class
  per operation, and one skill class per fighter.
- **Polymorphism:** `QuestionCreator` calls `_create_question()` on whichever operation is
  chosen, and `SkillSystem` calls `activate()` on whichever fighter is playing.

It also applies the five SOLID principles:

- **Single Responsibility:** each class has one job (`History` records games,
  `ModeBridge` connects the dropdown, `RoundAnnouncer` announces results).
- **Open/Closed:** add a fighter to `CharacterRoster.ROSTER`, or an operation to
  `QuestionType.creators`, and the rest of the game picks it up without changes.
- **Liskov Substitution:** `ArenaAnimation` replaces the original `Animation` through the same
  methods, and `SilentSoundBoard` can stand in for `QtSoundBoard`.
- **Interface Segregation:** small, focused abstract classes (status, update, check, retry)
  instead of one large interface.
- **Dependency Inversion:** `QuestionCreator` depends on the `QuestionType` factory, and the
  screens depend on the `SoundBoard` abstraction rather than a concrete player.

## Regenerating assets

Everything in `public/fonts`, `public/sounds` and the logo files is generated by code; nothing is downloaded.

```bash
python tools/build_pixel_font.py   # pixel font (needs fonttools)
python tools/build_logo.py         # logo, .ico and wordmark
python tools/build_sounds.py       # SFX, music and voices (needs numpy; voices use Windows SAPI)
```

<details>
<summary>The original 2023 version</summary>

![Original version 1](public/assets/py1.png)
![Original version 2](public/assets/py2.png)
![Original version 3](public/assets/py3.png)

</details>
