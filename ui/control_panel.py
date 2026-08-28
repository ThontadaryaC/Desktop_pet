from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
                               QPushButton, QCheckBox, QLabel, QGroupBox)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from pet.states import PetState


class ControlPanelWindow(QWidget):
    def __init__(self, pet_controller):
        super().__init__(None)   # No parent — independent top-level window
        self.pet = pet_controller
        self.setWindowTitle("Desktop Pet — Control Panel")

        # Always-on-top normal window (with title bar that has the X button)
        self.setWindowFlags(
            Qt.Window |
            Qt.WindowCloseButtonHint |
            Qt.WindowMinimizeButtonHint |
            Qt.WindowStaysOnTopHint
        )

        # Force fully opaque solid background
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setAttribute(Qt.WA_NoSystemBackground, False)
        self.setAutoFillBackground(True)
        self.setStyleSheet("""
            QWidget        { background-color: #2b2b2b; color: #ffffff; font-size: 13px; }
            QGroupBox      { border: 1px solid #555; border-radius: 6px; margin-top: 10px;
                             font-weight: bold; color: #aaaaff; padding: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
            QPushButton    { background-color: #3c3f41; border: 1px solid #666;
                             border-radius: 5px; padding: 6px 10px; color: #ffffff; }
            QPushButton:hover   { background-color: #4e5254; }
            QPushButton:pressed { background-color: #6897bb; }
            QPushButton#btn_close { background-color: #8b0000; border: 1px solid #cc0000; }
            QPushButton#btn_close:hover { background-color: #cc0000; }
            QCheckBox      { color: #cccccc; }
            QLabel#header  { color: #aaaaaa; font-size: 11px; }
        """)

        self.resize(320, 360)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(12, 12, 12, 12)

        # Header label
        hdr = QLabel("Control your desktop pet companion:")
        hdr.setObjectName("header")
        root.addWidget(hdr)

        # ── Commands group ─────────────────────────────────────────────
        grp_cmd = QGroupBox("Commands")
        cmd_lay = QVBoxLayout(grp_cmd)
        cmd_lay.setSpacing(6)

        for label, slot in [
            ("🐾  Follow Mouse Cursor", self.cmd_follow),
            ("🌀  Wander Around",        self.cmd_wander),
            ("😴  Sleep at Corner",       self.cmd_sleep),
            ("💼  Work at Top-Center",   self.cmd_work),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(slot)
            cmd_lay.addWidget(btn)

        root.addWidget(grp_cmd)

        # ── Settings group ─────────────────────────────────────────────
        grp_set = QGroupBox("Settings")
        set_lay = QVBoxLayout(grp_set)

        self.chk_click_through = QCheckBox("Enable Click-Through Mode")
        self.chk_click_through.setToolTip(
            "ON  → mouse clicks pass through the pet (normal use).\n"
            "OFF → you can drag the pet with left-click."
        )
        self.chk_click_through.setChecked(self.pet.config.CLICK_THROUGH)
        self.chk_click_through.stateChanged.connect(self.toggle_click_through)
        set_lay.addWidget(self.chk_click_through)

        root.addWidget(grp_set)

        # ── Close / Exit button ────────────────────────────────────────
        close_btn = QPushButton("✕  Close Panel")
        close_btn.setObjectName("btn_close")
        close_btn.setToolTip("Close this control panel (pet keeps running)")
        close_btn.clicked.connect(self.hide)   # hide, not quit — pet keeps running
        root.addWidget(close_btn)

    # ------------------------------------------------------------------
    # Command slots
    def cmd_follow(self):
        self.pet.is_manually_locked = False
        self.pet.change_state(PetState.FOLLOW_CURSOR)

    def cmd_wander(self):
        self.pet.is_manually_locked = False
        self.pet.change_state(PetState.WANDER)

    def cmd_sleep(self):
        self.pet.is_manually_locked = True
        self.pet.change_state(PetState.GO_HOME)

    def cmd_work(self):
        self.pet.is_manually_locked = True
        self.pet.change_state(PetState.WORK)

    def toggle_click_through(self):
        self.pet.window.set_click_through(self.chk_click_through.isChecked())

    def sync_checkbox(self):
        self.chk_click_through.blockSignals(True)
        self.chk_click_through.setChecked(self.pet.config.CLICK_THROUGH)
        self.chk_click_through.blockSignals(False)
