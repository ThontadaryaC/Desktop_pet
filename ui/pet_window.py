import ctypes
from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PySide6.QtGui import QPixmap

from config import settings

class PetState:
    pass

class PetWindow(QWidget):
    def __init__(self, config=settings):
        super().__init__()
        self.config = config
        self.pet_coordinator = None
        self.drag_position = None
        self.double_click_callback = None   # Set by main.py to open Control Panel
        
        # Configure translucent background and no-focus activation attributes
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        
        # Simple stacked-like layout to hold the sprite and debug label
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        
        # Main label containing the scaled pet pixmap
        self.label = QLabel(self)
        self.label.setScaledContents(True)
        self.layout.addWidget(self.label)
        
        # Label to overlay debug info if configured
        self.debug_label = QLabel(self)
        self.debug_label.setStyleSheet(
            "color: #00FF00; "
            "background-color: rgba(0, 0, 0, 180); "
            "font-family: Consolas, monospace; "
            "font-size: 9px; "
            "border: 1px solid #00FF00; "
            "padding: 2px;"
        )
        # Position debug label manually so it overlays without shifting the sprite label
        self.debug_label.setParent(self)
        self.debug_label.setVisible(False)
        
        # Resize window to configurable pet dimensions
        self.resize(self.config.PET_WIDTH, self.config.PET_HEIGHT)
        
        # Setup Qt window flags
        self.setup_flags()
        
    def setup_flags(self):
        """Configure standard Qt window flags for frameless, always-on-top, non-taskbar tool window."""
        # Note: we do NOT add Qt.WindowTransparentForInput here.
        # Click-through is handled exclusively via WS_EX_TRANSPARENT at the OS level
        # (in apply_click_through). This way Qt mouse events (double-click etc.)
        # can still be received by this window.
        flags = (
            Qt.Window |
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.WindowDoesNotAcceptFocus
        )
        self.setWindowFlags(flags)
        
    def showEvent(self, event):
        """Fires when the window is shown. Applies OS-level click-through on Windows."""
        super().showEvent(event)
        if self.config.CLICK_THROUGH:
            self.apply_click_through()
            
    def apply_click_through(self):
        """Applies Windows-specific WS_EX_TRANSPARENT style to make the window click-through, or removes it."""
        try:
            hwnd = int(self.winId())
            GWL_EXSTYLE = -20
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_LAYERED = 0x00080000
            
            user32 = ctypes.windll.user32
            current_styles = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            
            if self.config.CLICK_THROUGH:
                new_styles = current_styles | WS_EX_TRANSPARENT | WS_EX_LAYERED
            else:
                new_styles = (current_styles & ~WS_EX_TRANSPARENT) | WS_EX_LAYERED
                
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_styles)
        except Exception as e:
            print(f"[Warning] Failed to apply OS-level click-through style: {e}")
            
    def set_pixmap(self, pixmap):
        """Updates the visible pet sprite."""
        self.label.setPixmap(pixmap)
        
    def resizeEvent(self, event):
        """Reposition the manual overlay debug label when window is resized."""
        super().resizeEvent(event)
        # Position debug label at the top of the pet window
        self.debug_label.setGeometry(0, 0, self.width(), min(self.height(), 70))
        
    def update_debug_text(self, state, x, y, tx, ty, mx, my, screen_geom, speed):
        """Updates and displays debugging overlay on the pet window."""
        if not self.config.DEBUG:
            if self.debug_label.isVisible():
                self.debug_label.setVisible(False)
            return
            
        if not self.debug_label.isVisible():
            self.debug_label.setVisible(True)
            self.debug_label.raise_()
            
        debug_info = (
            f"STATE: {state}\n"
            f"POS: {int(x)}, {int(y)}\n"
            f"TGT: {int(tx)}, {int(ty)}\n"
            f"MSE: {mx}, {my}\n"
            f"SCR: {screen_geom}\n"
            f"SPD: {int(speed)} px/s"
        )
        self.debug_label.setText(debug_info)

    def set_click_through(self, enabled):
        """Dynamically toggles click-through window flags and OS-level transparency styling."""
        self.config.CLICK_THROUGH = enabled
        self.setup_flags()
        self.show()
        self.apply_click_through()

    def mousePressEvent(self, event):
        """Captures initial mouse drag offset relative to window top-left corner."""
        if not self.config.CLICK_THROUGH and event.button() == Qt.LeftButton:
            try:
                global_pos = event.globalPosition().toPoint()
            except AttributeError:
                global_pos = event.globalPos()
            self.drag_position = global_pos - self.frameGeometry().topLeft()
            event.accept()

    def mouseDoubleClickEvent(self, event):
        """Double-clicking the floating pet opens the Control Panel."""
        if event.button() == Qt.LeftButton and self.double_click_callback:
            self.double_click_callback()
            event.accept()

    def mouseMoveEvent(self, event):
        """Drags the window around the desktop when click-through is disabled."""
        if not self.config.CLICK_THROUGH and event.buttons() == Qt.LeftButton and self.drag_position is not None:
            try:
                global_pos = event.globalPosition().toPoint()
            except AttributeError:
                global_pos = event.globalPos()
            new_pos = global_pos - self.drag_position
            self.move(new_pos)
            
            # Update coordinate tracker in pet controller
            if self.pet_coordinator:
                self.pet_coordinator.x = float(new_pos.x())
                self.pet_coordinator.y = float(new_pos.y())
            event.accept()

    def contextMenuEvent(self, event):
        """Displays application context menu if the user right-clicks on the pet window."""
        if not self.config.CLICK_THROUGH:
            if hasattr(self, 'context_menu') and self.context_menu:
                try:
                    global_pos = event.globalPosition().toPoint()
                except AttributeError:
                    global_pos = event.globalPos()
                self.context_menu.exec(global_pos)
                event.accept()
