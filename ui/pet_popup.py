from PySide6.QtWidgets import (QFrame, QVBoxLayout, QPushButton,
                               QCheckBox, QLabel)
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QGuiApplication
from pet.states import PetState


class PetPopup(QFrame):
    """Frameless popup panel that appears beside the pet on double-click.
    Uses Qt.Popup so it auto-closes when the user clicks anywhere else."""

    def __init__(self, pet_controller):
        super().__init__(None)
        self.pet = pet_controller

        self.setWindowFlags(
            Qt.Popup |
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setAutoFillBackground(True)

        self.setStyleSheet("""
            QFrame {
                background-color: #1e1e2e;
                border: 2px solid #7c7cff;
                border-radius: 12px;
            }
            QLabel#title {
                color: #cdd6f4;
                font-size: 12px;
                font-weight: bold;
                padding: 2px 0px 6px 0px;
            }
            QPushButton {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                padding: 7px 10px;
                font-size: 12px;
                text-align: left;
            }
            QPushButton:hover   { background-color: #45475a; border-color: #7c7cff; }
            QPushButton:pressed { background-color: #7c7cff; color: #1e1e2e; }
            QPushButton#btn_close_panel {
                background-color: #3b0000;
                border-color: #f38ba8;
                color: #f38ba8;
            }
            QPushButton#btn_close_panel:hover { background-color: #f38ba8; color: #1e1e2e; }
            QCheckBox { color: #a6adc8; font-size: 11px; padding: 2px 0px; }
            QCheckBox::indicator { width: 14px; height: 14px; }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        title = QLabel("🐱  Pet Controls")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)

        for emoji, label, slot in [
            ("🐾", "Follow Mouse", self._follow),
            ("🌀", "Wander Around", self._wander),
            ("😴", "Sleep at Corner", self._sleep),
            ("💼", "Work at Top", self._work),
        ]:
            btn = QPushButton(f"{emoji}  {label}")
            btn.clicked.connect(slot)
            lay.addWidget(btn)

        # Separator line
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #45475a;")
        lay.addWidget(line)

        self.chk = QCheckBox("Click-Through Mode")
        self.chk.setChecked(self.pet.config.CLICK_THROUGH)
        self.chk.stateChanged.connect(self._toggle_ct)
        lay.addWidget(self.chk)

        close_btn = QPushButton("✕  Close Panel")
        close_btn.setObjectName("btn_close_panel")
        close_btn.clicked.connect(self.hide)
        lay.addWidget(close_btn)

        self.adjustSize()

    # ── Show beside the pet ──────────────────────────────────────────
    def show_beside(self, pet_window):
        """Position the popup to the right of the pet, flip left if near screen edge."""
        self.adjustSize()
        pw = pet_window
        pet_global = pw.mapToGlobal(QPoint(0, 0))
        pet_right  = pet_global.x() + pw.width()
        pet_top    = pet_global.y()

        screen = QGuiApplication.screenAt(pet_global)
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        screen_rect = screen.availableGeometry()

        # Try right side first
        x = pet_right + 8
        if x + self.width() > screen_rect.right():
            # Flip to left side
            x = pet_global.x() - self.width() - 8

        # Clamp vertically
        y = pet_top
        if y + self.height() > screen_rect.bottom():
            y = screen_rect.bottom() - self.height()
        if y < screen_rect.top():
            y = screen_rect.top()

        self.move(x, y)
        self.chk.blockSignals(True)
        self.chk.setChecked(self.pet.config.CLICK_THROUGH)
        self.chk.blockSignals(False)
        self.show()
        self.raise_()
        self.activateWindow()

    # ── Slots ────────────────────────────────────────────────────────
    def _follow(self):
        self.pet.is_manually_locked = False
        self.pet.change_state(PetState.FOLLOW_CURSOR)
        self.hide()

    def _wander(self):
        self.pet.is_manually_locked = False
        self.pet.change_state(PetState.WANDER)
        self.hide()

    def _sleep(self):
        self.pet.is_manually_locked = True
        self.pet.change_state(PetState.GO_HOME)
        self.hide()

    def _work(self):
        self.pet.is_manually_locked = True
        self.pet.change_state(PetState.WORK)
        self.hide()

    def _toggle_ct(self):
        self.pet.window.set_click_through(self.chk.isChecked())
