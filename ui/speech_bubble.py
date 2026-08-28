from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QPixmap

class SpeechBubble(QFrame):
    """Frameless, styled robotic tooltip bubble that pops up above the pet,
    capable of displaying both text messages and images (e.g. Creator's photo)."""
    
    def __init__(self, parent=None):
        super().__init__(None) # Independent top-level widget so it can float freely
        self.setWindowFlags(
            Qt.Window |
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.WindowDoesNotAcceptFocus |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        
        # Stylesheet applied to the main container Frame
        self.setStyleSheet("""
            QFrame#BubbleFrame {
                background-color: rgba(10, 20, 45, 235);
                border: 2px solid #00ffff;
                border-radius: 12px;
            }
            QLabel {
                border: none;
                background-color: transparent;
                color: #00ffff;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11px;
                font-weight: bold;
                line-height: 120%;
            }
        """)
        self.setObjectName("BubbleFrame")
        
        # UI Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        
        # Text label
        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)
        
        # Image label
        self.image_label = QLabel(self)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setVisible(False)
        layout.addWidget(self.image_label)
        
        # Auto-hide timer
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide)
        
    def show_message(self, text, pet_window, duration_ms=4000, image_path=None):
        """Displays the robotic text message (and optional image) positioned above the pet's window."""
        self.label.setText(text)
        
        # Load and scale image if path provided
        if image_path and os.path.exists(image_path):
            pix = QPixmap(image_path)
            if not pix.isNull():
                # Scale to fit bubble neatly (e.g., max width/height of 120px)
                scaled_pix = pix.scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.image_label.setPixmap(scaled_pix)
                self.image_label.setVisible(True)
            else:
                self.image_label.setVisible(False)
        else:
            self.image_label.setVisible(False)
            
        self.adjustSize()
        
        # Calculate global coordinates above the pet window
        pet_global = pet_window.mapToGlobal(QPoint(0, 0))
        bx = pet_global.x() + (pet_window.width() - self.width()) // 2
        by = pet_global.y() - self.height() - 6
        
        # Prevent bubble from going off the screen top
        by = max(10, by)
        
        self.move(bx, by)
        self.show()
        self.raise_()
        self.hide_timer.start(duration_ms)

# Import os inside show_message to ensure it's loaded
import os
