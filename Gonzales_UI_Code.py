# PY-PAYT - pixel game UI.
#
# Every widget name and stacked-page index used by Gonzales_Logic_Code.py and
# Gonzales_Main.py is preserved, so the game logic runs unchanged:
#   0 MainPage      -> stage (operation) select   rb*, SOLORB, PVPRB
#   1 homePage      -> SOLO battle                Le1, Submit, Heart, score, Timer ...
#   2 page          -> PVP battle                 Le1_2, Le1_3, Heart_3, Heart_4 ...
#   3 aboutPage     -> how to play                pb3
#   4 GameHistory   -> history table              tableWidget, pb5
# New pages (only used by the UI flow):
#   5 titlePage     -> title screen               pb4 (about), HistoryButton
#   6 selectPage    -> mode dropdown + character select

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QRadioButton, QScrollArea, QSizePolicy, QStackedWidget, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from Gonzales_Arena import THEMES, ArenaWidget
from Gonzales_Characters import CharacterRoster
from Gonzales_Pixel import LogoArt, OperationCatalog, Palette, PixelFont
from Gonzales_Widgets import (CharacterCard, FeedbackLabel, FitTextLabel, HeartMeter, OperationCard,
                              PixelButton, PixelPanel, PixelTitle, ScoreMeter, SkillMeter, SpriteView,
                              StatBars, StatChip, TimerDisplay, UiScaler, global_stylesheet, pixel_label)

PAGE_STAGE, PAGE_SOLO, PAGE_PVP, PAGE_ABOUT, PAGE_HISTORY, PAGE_TITLE, PAGE_SELECT = range(7)


def _vbox(parent=None, margins=(0, 0, 0, 0), spacing=8):
    layout = QVBoxLayout(parent) if parent is not None else QVBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def _hbox(parent=None, margins=(0, 0, 0, 0), spacing=8):
    layout = QHBoxLayout(parent) if parent is not None else QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.resize(1280, 800)
        MainWindow.setMinimumSize(960, 640)
        MainWindow.setStyleSheet(global_stylesheet())
        self.scaler = UiScaler(MainWindow)

        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")
        root = _vbox(self.centralwidget)
        self.stackedWidget = QStackedWidget(self.centralwidget)
        self.stackedWidget.setObjectName("stackedWidget")
        root.addWidget(self.stackedWidget)

        self._build_stage_page()      # 0
        self._build_solo_page()       # 1
        self._build_pvp_page()        # 2
        self._build_about_page()      # 3
        self._build_history_page()    # 4
        self._build_title_page()      # 5
        self._build_select_page()     # 6

        MainWindow.setCentralWidget(self.centralwidget)
        self.retranslateUi(MainWindow)
        self.stackedWidget.setCurrentIndex(PAGE_TITLE)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    # ------------------------------------------------------------------
    # shared pieces
    # ------------------------------------------------------------------
    def _page(self, name):
        page = QWidget()
        page.setObjectName(name)
        self.stackedWidget.addWidget(page)
        return page

    def _header(self, text, color=Palette.GOLD):
        return self.scaler.register(pixel_label(text, 30, color, Qt.AlignCenter), 30, 40)

    def _line_display(self, name, px=20, color=Palette.TEXT, align=Qt.AlignCenter):
        label = pixel_label("", px, color, align)
        label.setObjectName(name)
        label.setWordWrap(True)
        return label

    # ------------------------------------------------------------------
    # 0 - stage / operation select
    # ------------------------------------------------------------------
    def _build_stage_page(self):
        self.MainPage = self._page("MainPage")
        layout = _vbox(self.MainPage, (24, 18, 24, 18), 12)

        self.lb1_2 = self._header("CHOOSE YOUR BATTLE STAGE")
        self.lb1_2.setObjectName("lb1_2")
        layout.addWidget(self.lb1_2)

        matchup = PixelPanel()
        mrow = _hbox(matchup, (16, 10, 16, 10), 12)
        self.stageP1Sprite = SpriteView(pedestal=False)
        self.stageP1Sprite.setFixedSize(96, 90)
        self.stageP2Sprite = SpriteView(flipped=True, pedestal=False)
        self.stageP2Sprite.setFixedSize(96, 90)
        self.stageP1Name = pixel_label("P1", 20, Palette.P1, Qt.AlignLeft | Qt.AlignVCenter)
        self.stageP2Name = pixel_label("CPU", 20, Palette.P2, Qt.AlignRight | Qt.AlignVCenter)
        self.lb2_2 = pixel_label("VS", 30, Palette.GOLD, Qt.AlignCenter)
        self.lb2_2.setObjectName("lb2_2")
        self.stageModeLabel = pixel_label("", 10, Palette.MUTED, Qt.AlignCenter)
        center = _vbox(spacing=2)
        center.addWidget(self.lb2_2)
        center.addWidget(self.stageModeLabel)
        mrow.addWidget(self.stageP1Sprite)
        mrow.addWidget(self.stageP1Name, 2)
        mrow.addLayout(center, 1)
        mrow.addWidget(self.stageP2Name, 2)
        mrow.addWidget(self.stageP2Sprite)
        layout.addWidget(matchup)

        # The 12 operation radio buttons share one parent so they stay mutually exclusive.
        self.groupBox_2 = QWidget()
        self.groupBox_2.setObjectName("groupBox_2")
        grid = QGridLayout(self.groupBox_2)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        for index, style in enumerate(OperationCatalog.STYLES):
            card = OperationCard(style.widget_name, self.groupBox_2)
            setattr(self, style.widget_name, card)
            grid.addWidget(card, index // 4, index % 4)
        layout.addWidget(self.groupBox_2, 1)

        self.label_6 = pixel_label("PICK A STAGE TO START THE FIGHT!", 20, Palette.MUTED, Qt.AlignCenter)
        layout.addWidget(self.label_6)

        footer = _hbox(spacing=10)
        self.stageBackButton = PixelButton("◄ FIGHTERS", "neutral")
        self.stageMenuButton = PixelButton("MENU", "neutral")
        self.stageHistoryButton = PixelButton("HISTORY", "neutral")
        self.stageAboutButton = PixelButton("HOW TO PLAY", "neutral")
        self.stageSoundButton = PixelButton("SOUND: ON", "neutral")
        footer.addWidget(self.stageBackButton)
        footer.addWidget(self.stageMenuButton)
        footer.addStretch(1)
        footer.addWidget(self.stageSoundButton)
        footer.addWidget(self.stageHistoryButton)
        footer.addWidget(self.stageAboutButton)
        layout.addLayout(footer)

    # ------------------------------------------------------------------
    # 1 - solo battle
    # ------------------------------------------------------------------
    def _build_solo_page(self):
        self.homePage = self._page("homePage")
        layout = _vbox(self.homePage, (16, 12, 16, 12), 10)

        hud = PixelPanel()
        hud_row = _hbox(hud, (16, 10, 16, 10), 14)
        left = _vbox(spacing=4)
        self.lb7 = pixel_label("PLAYER", 20, Palette.P1)
        self.lb7.setObjectName("lb7")
        self.Heart = HeartMeter(Palette.RED)
        self.Heart.setObjectName("Heart")
        self.score = ScoreMeter(Palette.GOLD)
        self.score.setObjectName("score")
        self.soloSkillMeter = SkillMeter()
        left.addWidget(self.lb7)
        left.addWidget(self.Heart)
        left.addWidget(self.score)
        left.addWidget(self.soloSkillMeter)

        mid = _vbox(spacing=4)
        self.time = pixel_label("TIME", 10, Palette.MUTED, Qt.AlignCenter)
        self.time.setObjectName("time")
        self.Timer = TimerDisplay()
        self.Timer.setObjectName("Timer")
        self.lineEdit_3 = self._line_display("lineEdit_3", 20, Palette.GOLD)
        mid.addWidget(self.time)
        mid.addWidget(self.Timer, 0, Qt.AlignHCenter)
        mid.addWidget(self.lineEdit_3)

        right = _vbox(spacing=4)
        self.soloEnemyName = pixel_label("CPU", 20, Palette.P2, Qt.AlignRight | Qt.AlignVCenter)
        self.soloEnemyHealth = ScoreMeter(Palette.P2, mirrored=True)
        chips = _hbox(spacing=6)
        self.Streak = StatChip("STREAK", Palette.GOLD)
        self.Streak.setObjectName("Streak")
        self.mistakes = StatChip("MISS", Palette.RED)
        self.mistakes.setObjectName("mistakes")
        chips.addWidget(self.Streak)
        chips.addWidget(self.mistakes)
        right.addWidget(self.soloEnemyName)
        right.addWidget(self.soloEnemyHealth)
        right.addLayout(chips)
        right.addStretch(1)

        hud_row.addLayout(left, 3)
        hud_row.addLayout(mid, 2)
        hud_row.addLayout(right, 3)
        layout.addWidget(hud)

        self.soloArena = ArenaWidget()
        layout.addWidget(self.soloArena, 5)

        quiz = PixelPanel(edge=Palette.P1_DARK)
        qbox = _vbox(quiz, (20, 12, 20, 12), 6)
        self.lineEdit_2 = self._line_display("lineEdit_2", 20, Palette.GOLD)
        self.lineEdit = FitTextLabel(40)
        self.lineEdit.setObjectName("lineEdit")
        answer_row = _hbox(spacing=10)
        self.Le1 = QLineEdit()
        self.Le1.setObjectName("Le1")
        self.Le1.setPlaceholderText("YOUR ANSWER")
        self.Le1.setAlignment(Qt.AlignCenter)
        self.Submit = PixelButton("ATTACK!", "gold", min_height=52)
        self.Submit.setObjectName("Submit")
        answer_row.addWidget(self.Le1, 3)
        answer_row.addWidget(self.Submit, 1)
        self.lineEdit_4 = FeedbackLabel()
        self.lineEdit_4.setObjectName("lineEdit_4")
        qbox.addWidget(self.lineEdit_2)
        qbox.addWidget(self.lineEdit, 1)
        qbox.addLayout(answer_row)
        qbox.addWidget(self.lineEdit_4)
        layout.addWidget(quiz, 4)

        footer = _hbox(spacing=10)
        self.Retry = PixelButton("REMATCH", "green")
        self.Retry.setObjectName("Retry")
        self.pb2 = PixelButton("CHANGE STAGE", "neutral")
        self.pb2.setObjectName("pb2")
        self.soloQuitButton = PixelButton("QUIT", "danger")
        self.lb8 = pixel_label("PRESS ENTER TO ATTACK", 10, Palette.MUTED, Qt.AlignCenter)
        self.lb8.setObjectName("lb8")
        footer.addWidget(self.Retry)
        footer.addWidget(self.pb2)
        footer.addWidget(self.lb8, 1)
        footer.addWidget(self.soloQuitButton)
        layout.addLayout(footer)

    # ------------------------------------------------------------------
    # 2 - PVP battle
    # ------------------------------------------------------------------
    def _player_hud(self, side):
        """Builds one player's HUD block. side = 3 (player 1) or 4 (player 2): matches logic names."""
        mirrored = side == 4
        color = Palette.P2 if mirrored else Palette.P1
        align = (Qt.AlignRight if mirrored else Qt.AlignLeft) | Qt.AlignVCenter
        box = _vbox(spacing=4)
        name = pixel_label("PLAYER", 20, color, align)
        heart = HeartMeter(Palette.RED, mirrored=mirrored)
        score = ScoreMeter(color, mirrored=mirrored)
        skill = SkillMeter(mirrored=mirrored)
        chips = _hbox(spacing=6)
        streak = StatChip("STREAK", Palette.GOLD)
        misses = StatChip("MISS", Palette.RED)
        chips.addWidget(streak)
        chips.addWidget(misses)
        for widget in (name, heart, score, skill):
            box.addWidget(widget)
        box.addLayout(chips)
        heart.setObjectName(f"Heart_{side}")
        score.setObjectName(f"score_{side}")
        streak.setObjectName(f"Streak_{side}")
        misses.setObjectName(f"mistakes_{side}")
        setattr(self, f"Heart_{side}", heart)
        setattr(self, f"score_{side}", score)
        setattr(self, f"Streak_{side}", streak)
        setattr(self, f"mistakes_{side}", misses)
        return box, name, skill

    def _answer_panel(self, color, find_name, question_name, input_name, submit_name, feedback_name, variant):
        panel = PixelPanel(edge=color)
        box = _vbox(panel, (16, 10, 16, 10), 6)
        find = self._line_display(find_name, 20, Palette.GOLD)
        question = FitTextLabel(30)
        question.setObjectName(question_name)
        row = _hbox(spacing=8)
        entry = QLineEdit()
        entry.setObjectName(input_name)
        entry.setPlaceholderText("CLICK TO ANSWER")
        entry.setAlignment(Qt.AlignCenter)
        submit = PixelButton("ATTACK!", variant, min_height=50)
        submit.setObjectName(submit_name)
        row.addWidget(entry, 3)
        row.addWidget(submit, 2)
        feedback = FeedbackLabel()
        feedback.setObjectName(feedback_name)
        box.addWidget(find)
        box.addWidget(question, 1)
        box.addLayout(row)
        box.addWidget(feedback)
        for name, widget in ((find_name, find), (question_name, question), (input_name, entry),
                             (submit_name, submit), (feedback_name, feedback)):
            setattr(self, name, widget)
        return panel

    def _build_pvp_page(self):
        self.page = self._page("page")
        layout = _vbox(self.page, (16, 12, 16, 12), 10)

        hud = PixelPanel()
        hud_row = _hbox(hud, (16, 10, 16, 10), 14)
        p1_box, self.player1, self.p1SkillMeter = self._player_hud(3)
        p2_box, self.player1_2, self.p2SkillMeter = self._player_hud(4)
        self.player1.setObjectName("player1")
        self.player1_2.setObjectName("player1_2")

        mid = _vbox(spacing=4)
        self.lineEdit_5 = self._line_display("lineEdit_5", 20, Palette.GOLD)
        timers = _hbox(spacing=6)
        self.Timer_3 = TimerDisplay()
        self.Timer_3.setObjectName("Timer_3")
        self.Timer_4 = TimerDisplay()
        self.Timer_4.setObjectName("Timer_4")
        self.label_37 = pixel_label("VS", 30, Palette.GOLD, Qt.AlignCenter)
        timers.addWidget(self.Timer_3)
        timers.addWidget(self.label_37)
        timers.addWidget(self.Timer_4)
        mid.addWidget(self.lineEdit_5)
        mid.addLayout(timers)
        mid.addStretch(1)

        hud_row.addLayout(p1_box, 3)
        hud_row.addLayout(mid, 2)
        hud_row.addLayout(p2_box, 3)
        layout.addWidget(hud)

        self.pvpArena = ArenaWidget()
        layout.addWidget(self.pvpArena, 5)

        # The legacy Animation class draws onto these two labels; they stay hidden because the
        # pixel arena above now shows the fighters.
        self.character1 = QLabel(self.page)
        self.character1.setObjectName("character1")
        self.character1.hide()
        self.character2 = QLabel(self.page)
        self.character2.setObjectName("character2")
        self.character2.hide()

        panels = _hbox(spacing=12)
        panels.addWidget(self._answer_panel(Palette.P1, "lineEdit_9", "lineEdit_7", "Le1_2",
                                            "Submit_2", "lineEdit_11", "p1"), 1)
        panels.addWidget(self._answer_panel(Palette.P2, "lineEdit_10", "lineEdit_8", "Le1_3",
                                            "Submit_3", "lineEdit_12", "p2"), 1)
        layout.addLayout(panels, 4)

        footer = _hbox(spacing=10)
        self.Retry_2 = PixelButton("REMATCH", "green")
        self.Retry_2.setObjectName("Retry_2")
        self.pb2_2 = PixelButton("CHANGE STAGE", "neutral")
        self.pb2_2.setObjectName("pb2_2")
        self.pvpQuitButton = PixelButton("QUIT", "danger")
        self.label_41 = pixel_label("CLICK YOUR BOX TO START YOUR CLOCK • ENTER = ATTACK",
                                    10, Palette.MUTED, Qt.AlignCenter)
        self.label_41.setWordWrap(True)
        self.label_41.setMinimumWidth(80)
        footer.addWidget(self.Retry_2)
        footer.addWidget(self.pb2_2)
        footer.addWidget(self.label_41, 1)
        footer.addWidget(self.pvpQuitButton)
        layout.addLayout(footer)

    # ------------------------------------------------------------------
    # 3 - about / how to play
    # ------------------------------------------------------------------
    def _build_about_page(self):
        self.aboutPage = self._page("aboutPage")
        layout = _vbox(self.aboutPage, (24, 18, 24, 18), 12)
        self.lb11 = self._header("HOW TO PLAY")
        self.lb11.setObjectName("lb11")
        layout.addWidget(self.lb11)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        content = _vbox(body, (4, 4, 4, 4), 12)
        scroll.setWidget(body)
        scroll.viewport().setStyleSheet("background: transparent;")

        def section(title, lines, color=Palette.GOLD):
            panel = PixelPanel()
            box = _vbox(panel, (20, 14, 20, 14), 6)
            box.addWidget(pixel_label(title, 20, color))
            for line in lines:
                label = pixel_label(line, 20, Palette.TEXT)
                label.setWordWrap(True)
                box.addWidget(label)
            content.addWidget(panel)
            return panel

        section("THE GAME", [
            "Solve math problems to attack. Every right answer is a hit,",
            "every wrong answer or time-out lets your rival strike back.",
            "Reach 10 points to win - lose all your hearts and you are out.",
        ])
        section("GAME FLOW", [
            "1. START  ►  2. pick a MODE from the dropdown",
            "3. each player picks a FIGHTER  ►  4. pick a math STAGE",
            "5. type your answer and press ENTER (or ATTACK!)",
            "SOUND: use the SOUND button or press CTRL+M to mute / unmute.",
        ])
        section("MODES", [
            "SOLO: 3 hearts vs the CPU. Win with a perfect run!",
            "PVP: P1 and P2 share the keyboard. Click your answer box",
            "to start YOUR clock. P1 earns a COMBO (+3) every 5 in a row,",
            "P2 earns REDEMPTION (+2 hearts) every 4 in a row.",
        ])
        roster_lines = [f"{p.name} ({p.title}) - {p.skill.name}: {p.skill.description}"
                        f"  [{p.skill.charge_needed} hits]" for p in CharacterRoster.all()]
        section("FIGHTER SKILLS", ["Every hit you land charges your skill bar."] + roster_lines, Palette.P1)
        content.addStretch(1)
        layout.addWidget(scroll, 1)

        self.pb3 = PixelButton("◄ BACK", "gold")
        self.pb3.setObjectName("pb3")
        layout.addWidget(self.pb3, 0, Qt.AlignLeft)

    # ------------------------------------------------------------------
    # 4 - history
    # ------------------------------------------------------------------
    def _build_history_page(self):
        self.GameHistory = self._page("GameHistory")
        layout = _vbox(self.GameHistory, (24, 18, 24, 18), 12)
        self.lb11_2 = self._header("BATTLE HISTORY")
        self.lb11_2.setObjectName("lb11_2")
        layout.addWidget(self.lb11_2)

        self.tableWidget = QTableWidget(0, 7)
        self.tableWidget.setObjectName("tableWidget")
        self.tableWidget.setAlternatingRowColors(True)
        self.tableWidget.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tableWidget.setSelectionBehavior(QTableWidget.SelectRows)
        self.tableWidget.verticalHeader().setVisible(False)
        self.tableWidget.verticalHeader().setDefaultSectionSize(40)
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for column in range(7):
            self.tableWidget.setHorizontalHeaderItem(column, QTableWidgetItem())
        self.tableWidget.setColumnHidden(1, True)   # never filled by the logic
        self.tableWidget.setColumnHidden(2, True)
        layout.addWidget(self.tableWidget, 1)

        self.label_16 = pixel_label("SOLO RUNS ARE RECORDED HERE.", 10, Palette.MUTED, Qt.AlignCenter)
        layout.addWidget(self.label_16)
        self.pb5 = PixelButton("◄ BACK", "gold")
        self.pb5.setObjectName("pb5")
        layout.addWidget(self.pb5, 0, Qt.AlignLeft)

    # ------------------------------------------------------------------
    # 5 - title screen
    # ------------------------------------------------------------------
    def _build_title_page(self):
        self.titlePage = self._page("titlePage")
        outer = _vbox(self.titlePage)
        self.titleArena = ArenaWidget(demo=True, theme="DUSK CASTLE")
        outer.addWidget(self.titleArena)

        layout = _vbox(self.titleArena, (40, 30, 40, 30), 14)
        layout.addStretch(1)
        self.titleLogo = PixelTitle(LogoArt.GAME_NAME, "► PRESS START ◄")
        layout.addWidget(self.titleLogo, 3)
        self.titleTagline = pixel_label("THE MASTERING MATH PROBLEM", 20, Palette.TEXT, Qt.AlignCenter)
        self.scaler.register(self.titleTagline, 20, 30)
        layout.addWidget(self.titleTagline)
        layout.addSpacing(10)

        menu = _vbox(spacing=10)
        self.startButton = PixelButton("START", "gold", min_height=58)
        self.pb4 = PixelButton("HOW TO PLAY", "neutral")
        self.pb4.setObjectName("pb4")
        self.HistoryButton = PixelButton("HISTORY", "neutral")
        self.HistoryButton.setObjectName("HistoryButton")
        self.soundButton = PixelButton("SOUND: ON", "neutral")
        self.quitButton = PixelButton("QUIT", "danger")
        for button in (self.startButton, self.pb4, self.HistoryButton, self.soundButton, self.quitButton):
            button.setMinimumWidth(280)
            menu.addWidget(button)
        layout.addLayout(menu)
        layout.setAlignment(menu, Qt.AlignHCenter)
        layout.addStretch(2)
        self.label_4 = pixel_label("PY-PAYT © 2023 GONZALES • OOP + SOLID EDITION", 10, Palette.TEXT, Qt.AlignCenter)
        layout.addWidget(self.label_4)

    # ------------------------------------------------------------------
    # 6 - mode + character select
    # ------------------------------------------------------------------
    def _fighter_panel(self, prefix, color, flipped):
        panel = PixelPanel(edge=color)
        box = _vbox(panel, (16, 12, 16, 12), 6)
        tag = pixel_label("PLAYER 1" if prefix == "p1" else "PLAYER 2", 20, color, Qt.AlignCenter)
        preview = SpriteView(flipped=flipped)
        preview.setMinimumHeight(150)
        name = pixel_label("", 30, Palette.TEXT, Qt.AlignCenter)
        self.scaler.register(name, 30, 40)
        title = pixel_label("", 10, Palette.MUTED, Qt.AlignCenter)
        arrows = _hbox(spacing=8)
        prev_button = PixelButton("◄", "neutral")
        next_button = PixelButton("►", "neutral")
        hint = pixel_label("A / D" if prefix == "p1" else "← / →", 10, Palette.MUTED, Qt.AlignCenter)
        arrows.addWidget(prev_button)
        arrows.addWidget(hint, 1)
        arrows.addWidget(next_button)
        skill_name = pixel_label("", 20, color, Qt.AlignCenter)
        skill_desc = pixel_label("", 10, Palette.TEXT, Qt.AlignCenter)
        skill_desc.setWordWrap(True)
        stats = StatBars()
        for widget, stretch in ((tag, 0), (preview, 3), (name, 0), (title, 0)):
            box.addWidget(widget, stretch)
        box.addLayout(arrows)
        box.addWidget(skill_name)
        box.addWidget(skill_desc)
        box.addWidget(stats)
        for suffix, widget in (("Panel", panel), ("Tag", tag), ("Preview", preview), ("Name", name),
                               ("Title", title), ("Prev", prev_button), ("Next", next_button),
                               ("SkillName", skill_name), ("SkillDesc", skill_desc), ("Stats", stats)):
            setattr(self, f"{prefix}{suffix}", widget)
        return panel

    def _build_select_page(self):
        self.selectPage = self._page("selectPage")
        layout = _vbox(self.selectPage, (24, 16, 24, 16), 12)
        layout.addWidget(self._header("CHOOSE YOUR FIGHTER"))

        options = _hbox(spacing=12)
        self.GAMEMODE = pixel_label("MODE", 20, Palette.MUTED, Qt.AlignRight | Qt.AlignVCenter)
        self.GAMEMODE.setObjectName("GAMEMODE")
        self.modeDropdown = QComboBox()
        self.modeDropdown.setObjectName("modeDropdown")
        self.modeDropdown.addItems(["SOLO  - 1 PLAYER VS CPU", "PVP   - PLAYER 1 VS PLAYER 2"])
        self.modeDropdown.setCursor(Qt.PointingHandCursor)
        self.arenaLabel = pixel_label("ARENA", 20, Palette.MUTED, Qt.AlignRight | Qt.AlignVCenter)
        self.arenaDropdown = QComboBox()
        self.arenaDropdown.setObjectName("arenaDropdown")
        self.arenaDropdown.addItems(list(THEMES))
        self.arenaDropdown.setCursor(Qt.PointingHandCursor)
        options.addStretch(1)
        options.addWidget(self.GAMEMODE)
        options.addWidget(self.modeDropdown, 3)
        options.addSpacing(16)
        options.addWidget(self.arenaLabel)
        options.addWidget(self.arenaDropdown, 2)
        options.addStretch(1)
        layout.addLayout(options)

        # Hidden radio buttons the logic reads (ui.SOLORB / ui.PVPRB). The dropdown drives them.
        self.modeRadioHolder = QWidget(self.selectPage)
        holder = _hbox(self.modeRadioHolder)
        self.SOLORB = QRadioButton("SOLO", self.modeRadioHolder)
        self.SOLORB.setObjectName("SOLORB")
        self.PVPRB = QRadioButton("PVP", self.modeRadioHolder)
        self.PVPRB.setObjectName("PVPRB")
        holder.addWidget(self.SOLORB)
        holder.addWidget(self.PVPRB)
        self.modeRadioHolder.hide()

        row = _hbox(spacing=14)
        row.addWidget(self._fighter_panel("p1", Palette.P1, False), 3)
        roster = QWidget()
        grid = QGridLayout(roster)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        self.characterCards = []
        for index, profile in enumerate(CharacterRoster.all()):
            card = CharacterCard(profile)
            self.characterCards.append(card)
            grid.addWidget(card, index // 3, index % 3)
        center = _vbox(spacing=8)
        self.selectHint = pixel_label("", 20, Palette.GOLD, Qt.AlignCenter)
        center.addWidget(self.selectHint)
        center.addWidget(roster, 1)
        row.addLayout(center, 5)
        row.addWidget(self._fighter_panel("p2", Palette.P2, True), 3)
        layout.addLayout(row, 1)

        footer = _hbox(spacing=10)
        self.selectBackButton = PixelButton("◄ MENU", "neutral")
        self.selectContinueButton = PixelButton("CONTINUE ►", "gold", min_height=52)
        self.selectContinueButton.setMinimumWidth(260)
        footer.addWidget(self.selectBackButton)
        footer.addStretch(1)
        footer.addWidget(self.selectContinueButton)
        layout.addLayout(footer)

    # ------------------------------------------------------------------
    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "Py-Payt - The Mastering Math Problem"))
        self.Heart.setText(_translate("MainWindow", "3"))
        self.score.setText(_translate("MainWindow", "0/10"))
        self.Streak.setText(_translate("MainWindow", "0"))
        self.mistakes.setText(_translate("MainWindow", "0"))
        self.Timer.setText(_translate("MainWindow", "0"))
        self.lineEdit.setText(_translate("MainWindow", ""))
        self.lineEdit_2.setText(_translate("MainWindow", "GET READY!"))
        self.lineEdit_3.setText(_translate("MainWindow", ""))
        for side in (3, 4):
            getattr(self, f"Timer_{side}").setText("0")
            getattr(self, f"score_{side}").setText("0/10")
            getattr(self, f"mistakes_{side}").setText("0")
            getattr(self, f"Heart_{side}").setText("3")
            getattr(self, f"Streak_{side}").setText("0")
        self.player1.setText(_translate("MainWindow", "PLAYER 1"))
        self.player1_2.setText(_translate("MainWindow", "PLAYER 2"))
        self.lineEdit_9.setText(_translate("MainWindow", "GET READY!"))
        self.lineEdit_10.setText(_translate("MainWindow", "GET READY!"))
        horizontal = ["DATE", "GAME TYPE", "WINNER", "OPERATION", "SCORE", "MISTAKES", "HEARTS"]
        for column, text in enumerate(horizontal):
            self.tableWidget.horizontalHeaderItem(column).setText(_translate("MainWindow", text))


if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())
