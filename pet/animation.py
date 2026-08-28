import os
from PySide6.QtGui import QPixmap, QTransform, QPainter, QColor
from PySide6.QtCore import Qt

class AnimationController:
    def __init__(self, assets_dir, pet_width, pet_height):
        self.assets_dir = assets_dir
        self.pet_width = pet_width
        self.pet_height = pet_height
        self.frames = {}          # Cache for normal frames: state -> list of QPixmap
        self.flipped_frames = {}  # Cache for flipped frames: state -> list of QPixmap
        self.current_frame_idx = 0
        self.frame_timer = 0.0
        
        self.load_animations()
        
    def load_animations(self):
        """
        Loads animations. Looks for directories assets_dir/state/ containing png frames.
        If directories don't exist, falls back to raw filenames in assets_dir root.
        If files are completely missing, draws simple procedural colored circles.
        """
        fallback_mapping = {
            'idle': ['Working_time.png', 'Happy_or_done.png'],
            'walk': ['Moving_Right_left.png'],
            'run': ['Exitement.png'],
            'sleep': ['Sleeping_in_the_sleeping_pod.png'],
            'sleeping_pod_empty': ['Empty sleeping pod.png'],
            'wake': ['Happy_or_done.png'],
            'error': ['Any_Error.png'],
            'happy': ['Happy_or_done.png'],
            'excited': ['Exitement.png']
        }
        
        for state, default_files in fallback_mapping.items():
            state_frames = []
            
            # 1. Try loading from assets_dir/state/ subdirectory if it exists
            # This makes it easy to replace with multi-frame PNG sprite animations later
            state_dir = os.path.join(self.assets_dir, state)
            if os.path.isdir(state_dir):
                files = sorted([f for f in os.listdir(state_dir) if f.lower().endswith('.png')])
                for f in files:
                    pixmap = self._load_and_scale(os.path.join(state_dir, f))
                    if pixmap:
                        state_frames.append(pixmap)
            
            # 2. Fall back to root assets_dir files if folder is empty or non-existent
            if not state_frames:
                for filename in default_files:
                    path = os.path.join(self.assets_dir, filename)
                    # Support both lowercase/uppercase check
                    if not os.path.exists(path):
                        # Try case insensitive search in assets directory
                        if os.path.isdir(self.assets_dir):
                            for actual_file in os.listdir(self.assets_dir):
                                if actual_file.lower() == filename.lower():
                                    path = os.path.join(self.assets_dir, actual_file)
                                    break
                    
                    if os.path.exists(path):
                        pixmap = self._load_and_scale(path)
                        if pixmap:
                            state_frames.append(pixmap)
            
            # 3. Fall back to procedural drawings if absolutely no images were loaded
            if not state_frames:
                print(f"[Warning] Could not load image for state '{state}'. Generating placeholder.")
                state_frames.append(self._create_placeholder(state))
                
            self.frames[state] = state_frames
            
            # Pre-cache horizontally flipped versions of all frames for left-to-right movement flipping
            flipped = []
            for pixmap in state_frames:
                transform = QTransform().scale(-1, 1)
                flipped_pixmap = pixmap.transformed(transform, Qt.SmoothTransformation)
                flipped.append(flipped_pixmap)
            self.flipped_frames[state] = flipped

    def _load_and_scale(self, filepath):
        """Loads a QPixmap from disk and scales it smoothly to the pet's size."""
        pixmap = QPixmap(filepath)
        if pixmap.isNull():
            return None
        return pixmap.scaled(self.pet_width, self.pet_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def _create_placeholder(self, state):
        """Generates a procedural colorful circle representing the pet state."""
        pixmap = QPixmap(self.pet_width, self.pet_height)
        pixmap.fill(QColor(0, 0, 0, 0)) # Completely transparent background
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        
        colors = {
            'idle': QColor(76, 175, 80),      # Green
            'walk': QColor(33, 150, 243),     # Blue
            'run': QColor(255, 152, 0),       # Orange
            'sleep': QColor(158, 158, 158),   # Gray
            'sleeping_pod_empty': QColor(100, 100, 100), # Dark gray
            'wake': QColor(255, 235, 59),     # Yellow
            'error': QColor(244, 67, 54)      # Red
        }
        color = colors.get(state, QColor(255, 255, 255))
        
        # Draw a cute circle
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        margin = 10
        painter.drawEllipse(margin, margin, self.pet_width - 2 * margin, self.pet_height - 2 * margin)
        
        # Add basic eye shapes to show direction
        painter.setBrush(QColor(255, 255, 255)) # White of eyes
        painter.drawEllipse(int(self.pet_width * 0.55), int(self.pet_height * 0.35), 15, 15)
        painter.drawEllipse(int(self.pet_width * 0.75), int(self.pet_height * 0.35), 15, 15)
        painter.setBrush(QColor(0, 0, 0)) # Pupil
        painter.drawEllipse(int(self.pet_width * 0.62), int(self.pet_height * 0.40), 6, 6)
        painter.drawEllipse(int(self.pet_width * 0.82), int(self.pet_height * 0.40), 6, 6)
        
        painter.end()
        return pixmap

    def update(self, state, dt, animation_speed=0.1):
        """Updates frame timer and cycles the frame index for multi-frame animations."""
        if state not in self.frames:
            state = 'idle'
            
        frames_list = self.frames[state]
        if len(frames_list) <= 1:
            self.current_frame_idx = 0
            return
            
        self.frame_timer += dt
        if self.frame_timer >= animation_speed:
            self.frame_timer = 0.0
            self.current_frame_idx = (self.current_frame_idx + 1) % len(frames_list)

    def get_current_pixmap(self, state, flip_horizontal=False):
        """Returns the current QPixmap frame based on state and direction."""
        if state not in self.frames:
            state = 'idle'
            
        frames_source = self.flipped_frames[state] if flip_horizontal else self.frames[state]
        
        if not frames_source:
            # Emergency fallback to drawing a placeholder
            return self._create_placeholder(state)
            
        # Ensure index is in bounds
        idx = self.current_frame_idx % len(frames_source)
        return frames_source[idx]
