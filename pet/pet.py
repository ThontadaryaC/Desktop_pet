import os
import time
import random
import math
import ctypes
from PySide6.QtCore import QPoint
from PySide6.QtGui import QGuiApplication, QCursor

from config import settings
from pet.movement import calculate_step, get_screen_bounds, clamp_to_bounds
from pet.animation import AnimationController
from pet.states import PetState, IdleState, WanderState, FollowCursorState, GoHomeState, SleepState, WakeState, WorkState, HappyState, ErrorState, ExcitedState

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

def get_windows_cursor_pos():
    """Windows-specific method to get global cursor position using ctypes user32 dll."""
    pt = POINT()
    try:
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return pt.x, pt.y
    except Exception:
        pass
    return None

def get_active_window_title():
    """Returns the title of the current foreground window on Windows using ctypes user32 dll."""
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        if length > 0:
            buff = ctypes.create_unicode_buffer(length + 1)
            if ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1):
                return buff.value
    except Exception:
        pass
    return ""

class DesktopPet:
    def __init__(self, window, config=settings):
        self.window = window
        self.config = config
        self.debug_mode = config.DEBUG
        
        # Position and target tracking in global desktop coordinates (floats)
        self.x = 0.0
        self.y = 0.0
        self.target_x = 0.0
        self.target_y = 0.0
        
        # Movement speeds and current speed
        self.speed = 0.0
        self.flip_horizontal = False
        
        # State machine tracking
        self.states = {}
        self.current_state = None
        self.previous_state_enum = None
        
        # Lock state flag to keep pet in Sleep or Work modes persistently
        self.is_manually_locked = False
        self.hide_after_reaching_home = False
        
        # State tracking before entering media excited state
        self.state_before_video = PetState.WANDER
        self.video_check_timer = 0.0
        
        # Time accumulator for wandering cycle (until going to sleep at home)
        self.wander_time_accumulator = 0.0
        self.wander_time_limit = random.uniform(self.config.MIN_WANDER_TIME, self.config.MAX_WANDER_TIME)
        
        # Paused flag for tray menu controls
        self.is_paused = False
        
        # Time delta calculations
        self.last_update_time = time.time()
        
        # Initialize animation controller
        assets_path = os.path.abspath("Assets")
        self.animation_controller = AnimationController(assets_path, self.config.PET_WIDTH, self.config.PET_HEIGHT)
        
        # Expose a back-reference on the window for event tracking (dragging)
        self.window.pet_coordinator = self
        
        # Connect to clipboard changes for VS Code output monitoring
        self.clipboard = QGuiApplication.clipboard()
        self.clipboard.dataChanged.connect(self.on_clipboard_changed)
        
        # Setup states
        self.setup_states()
        
        # Initialize pet position
        self.init_position()
        
        # Enter initial state
        self.is_manually_locked = True
        self.change_state(PetState.SLEEP)
        
    def setup_states(self):
        self.states = {
            PetState.IDLE: IdleState(self),
            PetState.WANDER: WanderState(self),
            PetState.FOLLOW_CURSOR: FollowCursorState(self),
            PetState.GO_HOME: GoHomeState(self),
            PetState.SLEEP: SleepState(self),
            PetState.WAKE: WakeState(self),
            PetState.WORK: WorkState(self),
            PetState.HAPPY: HappyState(self),
            PetState.ERROR: ErrorState(self),
            PetState.EXCITED: ExcitedState(self)
        }
        
    def init_position(self):
        """Place the pet at its home position initially, respecting screen boundaries."""
        screen = QGuiApplication.primaryScreen()
        bounds = get_screen_bounds(screen, self.config.PET_WIDTH, self.config.PET_HEIGHT, self.config.USE_AVAILABLE_GEOMETRY)
        
        hx, hy = self.get_home_position_for_screen(screen)
        
        # Clamp to bounds
        self.x, self.y = clamp_to_bounds(hx, hy, bounds)
        self.target_x, self.target_y = self.x, self.y
        self.window.move(int(self.x), int(self.y))
        
    def change_state(self, new_state_enum):
        """Switches the active behavior state of the pet state machine."""
        if self.current_state:
            # Keep track of previous state, avoiding transient reaction states
            if self.current_state.state_name not in [PetState.HAPPY, PetState.ERROR]:
                self.previous_state_enum = self.current_state.state_name
            self.current_state.exit()
            
        self.current_state = self.states[new_state_enum]
        
        if self.debug_mode:
            print(f"[State Transition] {type(self.current_state).__name__}")
            
        self.current_state.enter()
        
    def reset_wander_cycle(self):
        """Resets the accumulators and random limit for the wander cycle."""
        self.wander_time_accumulator = 0.0
        self.wander_time_limit = random.uniform(self.config.MIN_WANDER_TIME, self.config.MAX_WANDER_TIME)
        if self.debug_mode:
            print(f"[Cycle Reset] New wander limit: {self.wander_time_limit:.2f}s")
            
    def get_global_mouse_pos(self):
        """Obtain global mouse position in logical coordinates matching Qt screen geometries."""
        # Using QCursor.pos() automatically accounts for Windows DPI scaling,
        # ensuring the mouse coordinates align perfectly with our window coordinates.
        qpos = QCursor.pos()
        return qpos.x(), qpos.y()
        
    def get_current_screen(self):
        """Returns the screen the pet is currently on based on its center point."""
        center = QPoint(int(self.x + self.config.PET_WIDTH / 2), int(self.y + self.config.PET_HEIGHT / 2))
        for screen in QGuiApplication.screens():
            if screen.geometry().contains(center):
                return screen
        return QGuiApplication.primaryScreen()
        
    def get_current_screen_bounds(self):
        """Returns bounds tuple (min_x, max_x, min_y, max_y) for current pet screen."""
        screen = self.get_current_screen()
        return get_screen_bounds(screen, self.config.PET_WIDTH, self.config.PET_HEIGHT, self.config.USE_AVAILABLE_GEOMETRY)
        
    def get_home_position_for_screen(self, screen):
        """Calculates home position coordinates on a given screen based on relative configurations."""
        if self.config.USE_AVAILABLE_GEOMETRY:
            geom = screen.availableGeometry()
        else:
            geom = screen.geometry()
            
        rx, ry = self.config.HOME_POSITION_RELATIVE
        hx = geom.x() + geom.width()  * rx
        hy = geom.y() + geom.height() * ry

        # Offset so pet sits fully INSIDE the screen (top-left of pet window)
        hx -= self.config.PET_WIDTH  * rx   # rx=0 → left edge flush; rx=1 → right edge flush
        hy -= self.config.PET_HEIGHT * ry   # ry=0 → top flush; ry=1 → bottom flush

        # Safety clamp — never go off-screen
        hx = max(geom.x(), min(hx, geom.x() + geom.width()  - self.config.PET_WIDTH))
        hy = max(geom.y(), min(hy, geom.y() + geom.height() - self.config.PET_HEIGHT))

        return hx, hy
        
    def get_home_position(self):
        """Returns the home position for the current screen."""
        screen = self.get_current_screen()
        return self.get_home_position_for_screen(screen)
        
    def check_cursor_nearby(self):
        """Returns True if the cursor is within the interest distance on any screen."""
        mx, my = self.get_global_mouse_pos()
        px = self.x + self.config.PET_WIDTH / 2
        py = self.y + self.config.PET_HEIGHT / 2
        
        dist = math.hypot(mx - px, my - py)
        return dist <= self.config.CURSOR_DETECTION_DISTANCE
        
    def set_target(self, tx, ty):
        """Sets the current target position, clamped to current screen boundaries."""
        bounds = self.get_current_screen_bounds()
        self.target_x, self.target_y = clamp_to_bounds(tx, ty, bounds)
        
    def update_orientation(self, dx):
        """Sets horizontal flip orientation based on direction of movement."""
        if dx < -1:
            self.flip_horizontal = True  # Walking left (flip sprite)
        elif dx > 1:
            self.flip_horizontal = False # Walking right (normal sprite)
            
    def move_towards_target(self, dt):
        """Moves the pet coordinates one step towards the target. Returns True if reached."""
        if self.speed <= 0:
            return True
            
        next_x, next_y, reached = calculate_step(
            self.x, self.y,
            self.target_x, self.target_y,
            self.speed, dt
        )
        
        # Update orientation based on movement vector
        self.update_orientation(next_x - self.x)
        
        # Clamp to bounds to ensure it never moves out of screen
        bounds = self.get_current_screen_bounds()
        self.x, self.y = clamp_to_bounds(next_x, next_y, bounds)
        
        # Move window on desktop
        self.window.move(int(self.x), int(self.y))
        
        return reached
        
    def update(self):
        """Main logical tick function. Calculates time delta and updates state & animation."""
        now = time.time()
        dt = now - self.last_update_time
        self.last_update_time = now
        
        # Limit dt to prevent massive jumps during system lags (max 100ms per tick)
        dt = min(dt, 0.1)
        
        if self.is_paused:
            # When paused, reset last update time and return
            self.last_update_time = now
            return
            
        # Run active foreground window scanner to detect video playback
        self.check_foreground_window(dt)
            
        # 1. Update State Logic
        if self.current_state:
            # If in FOLLOW_CURSOR mode and multi-monitor setup is active,
            # switch active monitor to the monitor containing the cursor
            if self.current_state.state_name == PetState.FOLLOW_CURSOR:
                mx, my = self.get_global_mouse_pos()
                cursor_point = QPoint(mx, my)
                for screen in QGuiApplication.screens():
                    if screen.geometry().contains(cursor_point) and screen != self.get_current_screen():
                        # Cursor moved to a different monitor! Let's follow it there.
                        if self.debug_mode:
                            print(f"[Monitor Cross] Pet crossing over to screen: {screen.name()}")
                        break
                        
            self.current_state.update(dt)
            
        # 2. Update Animation frame
        anim_state = self.current_state.animation_state if self.current_state else "idle"
        self.animation_controller.update(anim_state, dt, self.config.ANIMATION_SPEED)
        
        # 3. Update Window Rendering
        current_pixmap = self.animation_controller.get_current_pixmap(anim_state, self.flip_horizontal)
        self.window.set_pixmap(current_pixmap)
        
        # 4. Update Debug statistics if enabled
        if self.debug_mode:
            mx, my = self.get_global_mouse_pos()
            screen = self.get_current_screen()
            geom = screen.geometry()
            self.window.update_debug_text(
                state=type(self.current_state).__name__,
                x=self.x, y=self.y,
                tx=self.target_x, ty=self.target_y,
                mx=mx, my=my,
                screen_geom=f"{geom.width()}x{geom.height()}+{geom.x()}+{geom.y()}",
                speed=self.speed
            )

    def check_foreground_window(self, dt):
        """Checks the active foreground window title for video playback at config intervals."""
        self.video_check_timer -= dt
        if self.video_check_timer <= 0:
            self.video_check_timer = self.config.VIDEO_CHECK_INTERVAL
            
            # Query foreground window title on Windows
            title = get_active_window_title().lower()
            
            # Keywords representing standard video watch channels or media files
            video_keywords = ["youtube", "netflix", "prime video", "vlc media player", "movies & tv", ".mp4", ".mkv", ".avi"]
            
            is_watching_video = False
            for kw in video_keywords:
                if kw in title:
                    is_watching_video = True
                    break
                    
            if is_watching_video:
                # If we detect a video window and the pet is not already excited or manually locked
                if self.current_state.state_name != PetState.EXCITED and not self.is_manually_locked:
                    self.state_before_video = self.current_state.state_name
                    if self.debug_mode:
                        print(f"[Video Detector] Video window detected: '{title}'. Entering EXCITED.")
                    self.change_state(PetState.EXCITED)
            else:
                # If they stop watching the video, return to the previous state
                if self.current_state.state_name == PetState.EXCITED:
                    if self.debug_mode:
                        print("[Video Detector] Video window lost focus. Returning to previous state.")
                    self.change_state(self.state_before_video if self.state_before_video else PetState.WANDER)

    def on_clipboard_changed(self):
        """Event fired when clipboard changes. Monitors copied VS Code terminal outputs."""
        # Only react if the foreground window is Visual Studio Code
        title = get_active_window_title()
        if "visual studio code" not in title.lower():
            return
            
        clipboard = QGuiApplication.clipboard()
        text = clipboard.text().strip()
        
        if not text:
            return
            
        # Check for error patterns in traceback logs
        error_keywords = [
            "traceback (most recent call last)",
            "syntaxerror:",
            "nameerror:",
            "typeerror:",
            "indexerror:",
            "keyerror:",
            "attributeerror:",
            "exception:",
            "failed with exit code",
            "compilation failed"
        ]
        
        # Check for success patterns
        success_keywords = [
            "process finished with exit code 0",
            "passed",
            "ok",
            "success",
            "compilation successful"
        ]
        
        lower_text = text.lower()
        
        # 1. Check for error first
        is_error = False
        for kw in error_keywords:
            if kw in lower_text:
                is_error = True
                break
                
        if is_error:
            if self.debug_mode:
                print(f"[VS Code Monitor] Error detected in clipboard. Transitioning to ERROR.")
            self.change_state(PetState.ERROR)
            return
            
        # 2. Check for success
        is_success = False
        for kw in success_keywords:
            if kw in lower_text:
                is_success = True
                break
                
        if is_success:
            if self.debug_mode:
                print(f"[VS Code Monitor] Success detected in clipboard. Transitioning to HAPPY.")
            self.change_state(PetState.HAPPY)
