import random
import math
from enum import Enum, auto
from PySide6.QtCore import QPropertyAnimation, QEasingCurve

class PetState(Enum):
    IDLE = "idle"
    WANDER = "wander"
    FOLLOW_CURSOR = "follow_cursor"
    GO_HOME = "go_home"
    SLEEP = "sleep"
    WAKE = "wake"
    WORK = "work"
    HAPPY = "happy"
    ERROR = "error"
    EXCITED = "excited"

class State:
    def __init__(self, pet):
        self.pet = pet
        self.state_name = None

    @property
    def animation_state(self):
        return self.state_name.value if self.state_name else "idle"

    def enter(self):
        pass

    def update(self, dt):
        pass

    def exit(self):
        pass


class IdleState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.IDLE
        self.duration = 0
        self.elapsed = 0

    def enter(self):
        # Idle for 1 to 4 seconds
        self.duration = random.uniform(1.0, 4.0)
        self.elapsed = 0
        self.pet.speed = 0
        if self.pet.debug_mode:
            print(f"[State] Entered IDLE. Will wait for {self.duration:.2f}s")

    def update(self, dt):
        self.elapsed += dt
        
        # Check if cursor is nearby
        if self.pet.check_cursor_nearby():
            self.pet.change_state(PetState.FOLLOW_CURSOR)
            return

        # Check if we should transition to WANDER or GO_HOME
        if self.elapsed >= self.duration:
            if self.pet.config.ENABLE_WANDERING:
                # Check if it is time to go sleep/home
                if self.pet.wander_time_accumulator >= self.pet.wander_time_limit:
                    self.pet.change_state(PetState.GO_HOME)
                else:
                    self.pet.change_state(PetState.WANDER)
            else:
                # Reset idle timer so it stays idle in place
                self.duration = random.uniform(1.0, 4.0)
                self.elapsed = 0


class WanderState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.WANDER

    @property
    def animation_state(self):
        return "walk"

    def enter(self):
        self.pet.speed = self.pet.config.WALK_SPEED
        
        # Choose a random point on the current screen
        bounds = self.pet.get_current_screen_bounds()
        min_x, max_x, min_y, max_y = bounds
        
        target_x = random.uniform(min_x, max_x)
        target_y = random.uniform(min_y, max_y)
        
        self.pet.set_target(target_x, target_y)
        if self.pet.debug_mode:
            print(f"[State] Entered WANDER. Target: ({target_x:.1f}, {target_y:.1f})")

    def update(self, dt):
        # Accumulate wandering time
        self.pet.wander_time_accumulator += dt
        
        # Check if cursor is nearby
        if self.pet.check_cursor_nearby():
            self.pet.change_state(PetState.FOLLOW_CURSOR)
            return

        # Check if time to go home
        if self.pet.wander_time_accumulator >= self.pet.wander_time_limit:
            self.pet.change_state(PetState.GO_HOME)
            return

        # Move towards target
        reached = self.pet.move_towards_target(dt)
        if reached:
            # Idle for a bit before picking a new wander point
            self.pet.change_state(PetState.IDLE)


class FollowCursorState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.FOLLOW_CURSOR
        self.sub_state = "moving" # "moving" or "stopping"

    @property
    def animation_state(self):
        return "idle" if self.sub_state == "stopping" else "run"

    def enter(self):
        self.pet.speed = self.pet.config.RUN_SPEED
        self.sub_state = "moving"
        if self.pet.debug_mode:
            print("[State] Entered FOLLOW_CURSOR.")

    def update(self, dt):
        mx, my = self.pet.get_global_mouse_pos()
        px, py = self.pet.x + self.pet.config.PET_WIDTH / 2, self.pet.y + self.pet.config.PET_HEIGHT / 2
        
        dx = mx - px
        dy = my - py
        dist = math.hypot(dx, dy)
        
        # If cursor moves out of interest range, go back to WANDER or IDLE
        if dist > self.pet.config.CURSOR_DETECTION_DISTANCE:
            if self.pet.debug_mode:
                print(f"[State] Lost cursor interest. Dist: {dist:.1f} > {self.pet.config.CURSOR_DETECTION_DISTANCE}")
            
            if self.pet.config.ENABLE_WANDERING:
                self.pet.change_state(PetState.WANDER)
            else:
                self.pet.change_state(PetState.IDLE)
            return
            
        # If cursor is within stopping distance, stop moving and play idle animation
        if dist <= self.pet.config.CURSOR_STOPPING_DISTANCE:
            self.pet.speed = 0
            self.sub_state = "stopping"
            # Set target to current position so we don't try to crawl
            self.pet.set_target(self.pet.x, self.pet.y)
            # Determine horizontal orientation based on where cursor is relative to pet
            # So the pet keeps facing the cursor even when stopped
            self.pet.update_orientation(mx - px)
        else:
            self.pet.speed = self.pet.config.RUN_SPEED
            self.sub_state = "moving"
            # Move target to cursor
            self.pet.set_target(mx - self.pet.config.PET_WIDTH / 2, my - self.pet.config.PET_HEIGHT / 2)
            self.pet.move_towards_target(dt)


class GoHomeState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.GO_HOME

    @property
    def animation_state(self):
        return "walk"

    def enter(self):
        self.pet.speed = self.pet.config.WALK_SPEED
        hx, hy = self.pet.get_home_position()
        self.pet.set_target(hx, hy)
        if self.pet.debug_mode:
            print(f"[State] Entered GO_HOME. Target Home: ({hx:.1f}, {hy:.1f})")

    def update(self, dt):
        # Only follow cursor if this was NOT a manual sleep command
        if not self.pet.is_manually_locked and self.pet.check_cursor_nearby():
            self.pet.change_state(PetState.FOLLOW_CURSOR)
            return

        # Move towards home
        reached = self.pet.move_towards_target(dt)
        if reached:
            self.pet.change_state(PetState.SLEEP)


class SleepState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.SLEEP
        self.duration = 0
        self.elapsed = 0
        self.anim_phase = 0 # 0: sleep in pod, 1: transition to empty pod, 2: fading, 3: hidden
        self.current_anim = None
        self._current_animation_state = "sleep"

    @property
    def animation_state(self):
        return self._current_animation_state

    def enter(self):
        self.duration = self.pet.config.SLEEP_DURATION
        self.elapsed = 0
        self.pet.speed = 0
        self.pet.set_target(self.pet.x, self.pet.y)
        self._current_animation_state = "sleep"
        self.anim_phase = 0
        self.current_anim = None
        
        # Stop any active animation on windowOpacity and make sure it is fully opaque
        self.pet.window.setWindowOpacity(1.0)
        
        if self.pet.debug_mode:
            print(f"[State] Entered SLEEP. Sleeping for {self.duration}s")
            
        # Ensure window is visible
        if not self.pet.window.isVisible() and not getattr(self.pet, 'hide_after_reaching_home', False):
            self.pet.window.show()

    def update(self, dt):
        self.elapsed += dt
        
        if getattr(self.pet, 'hide_after_reaching_home', False):
            if self.anim_phase == 0:
                # Robot sleeps inside pod for 1.5 seconds
                if self.elapsed >= 1.5:
                    self.anim_phase = 1
                    self._current_animation_state = "sleeping_pod_empty"
                    self.elapsed = 0
                    if self.pet.debug_mode:
                        print("[SleepState] Hide animation: Transitioned to empty pod.")
            elif self.anim_phase == 1:
                # Show empty pod for 0.5 seconds before starting fade out
                if self.elapsed >= 0.5:
                    self.anim_phase = 2
                    self.elapsed = 0
                    if self.pet.debug_mode:
                        print("[SleepState] Hide animation: Starting fade out.")
                    
                    # Start fade out using QPropertyAnimation
                    self.current_anim = QPropertyAnimation(self.pet.window, b"windowOpacity")
                    self.current_anim.setDuration(1000) # 1 second fade
                    self.current_anim.setStartValue(1.0)
                    self.current_anim.setEndValue(0.0)
                    self.current_anim.setEasingCurve(QEasingCurve.InOutQuad)
                    self.current_anim.finished.connect(self.on_fade_finished)
                    self.current_anim.start()
            elif self.anim_phase == 2:
                # Waiting for fade animation to finish
                pass
            elif self.anim_phase == 3:
                # Already hidden. Do nothing.
                pass
        else:
            # If manually locked, sleep forever until user changes it
            if self.elapsed >= self.duration and not self.pet.is_manually_locked:
                self.pet.change_state(PetState.WAKE)

    def on_fade_finished(self):
        self.anim_phase = 3
        self.pet.window.hide()
        # Restore opacity to 1.0 so that when it wakes up / shows, it's visible
        self.pet.window.setWindowOpacity(1.0)
        if hasattr(self.pet, 'speech_bubble') and self.pet.speech_bubble:
            self.pet.speech_bubble.hide()
        if self.pet.debug_mode:
            print("[SleepState] Hide animation complete. Window hidden.")
            
    def exit(self):
        if self.current_anim:
            self.current_anim.stop()
            self.current_anim = None
        # Ensure window is fully opaque on exit
        self.pet.window.setWindowOpacity(1.0)


class WakeState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.WAKE
        self.duration = 0
        self.elapsed = 0

    def enter(self):
        self.duration = self.pet.config.WAKE_DURATION
        self.elapsed = 0
        self.pet.speed = 0
        self.pet.set_target(self.pet.x, self.pet.y)
        if self.pet.debug_mode:
            print(f"[State] Entered WAKE. Waking up for {self.duration}s")

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.duration:
            # Finished sleeping cycle. Reset wandering accumulator and wander limit
            self.pet.reset_wander_cycle()
            self.pet.change_state(PetState.WANDER)


class WorkState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.WORK
        self.sub_state = "moving"

    @property
    def animation_state(self):
        return "walk" if self.sub_state == "moving" else "idle"

    def enter(self):
        self.pet.speed = self.pet.config.WALK_SPEED
        self.sub_state = "moving"
        
        # Calculate top-center coordinates of the current screen
        screen = self.pet.get_current_screen()
        geom = screen.availableGeometry() if self.pet.config.USE_AVAILABLE_GEOMETRY else screen.geometry()
        
        tx = geom.x() + geom.width() / 2 - self.pet.config.PET_WIDTH / 2
        ty = geom.y() + geom.height() * 0.05 # 5% from top
        
        self.pet.set_target(tx, ty)
        if self.pet.debug_mode:
            print(f"[State] Entered WORK. Target: ({tx:.1f}, {ty:.1f})")

    def update(self, dt):
        if self.sub_state == "moving":
            reached = self.pet.move_towards_target(dt)
            if reached:
                self.sub_state = "idle"
                self.pet.speed = 0
                self.pet.set_target(self.pet.x, self.pet.y)
                if self.pet.debug_mode:
                    print("[State] WORK destination reached. Sitting top-center.")


class HappyState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.HAPPY
        self.duration = 0
        self.elapsed = 0
        self.previous_state = PetState.WANDER

    @property
    def animation_state(self):
        return "happy"

    def enter(self):
        self.duration = self.pet.config.HAPPY_DURATION
        self.elapsed = 0
        self.pet.speed = 0
        self.pet.set_target(self.pet.x, self.pet.y)
        
        # Save previous state to return to
        if hasattr(self.pet, 'previous_state_enum') and self.pet.previous_state_enum:
            if self.pet.previous_state_enum not in [PetState.HAPPY, PetState.ERROR]:
                self.previous_state = self.pet.previous_state_enum
                
        if self.pet.debug_mode:
            print(f"[State] Entered HAPPY. Celebrating for {self.duration}s. Will return to {self.previous_state}")

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.duration:
            self.pet.change_state(self.previous_state)


class ErrorState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.ERROR
        self.duration = 0
        self.elapsed = 0
        self.previous_state = PetState.WANDER

    @property
    def animation_state(self):
        return "error"

    def enter(self):
        self.duration = self.pet.config.ERROR_DURATION
        self.elapsed = 0
        self.pet.speed = 0
        self.pet.set_target(self.pet.x, self.pet.y)
        
        if hasattr(self.pet, 'previous_state_enum') and self.pet.previous_state_enum:
            if self.pet.previous_state_enum not in [PetState.HAPPY, PetState.ERROR]:
                self.previous_state = self.pet.previous_state_enum
                
        if self.pet.debug_mode:
            print(f"[State] Entered ERROR. Feeling sad/stuck for {self.duration}s. Will return to {self.previous_state}")

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.duration:
            self.pet.change_state(self.previous_state)


class ExcitedState(State):
    def __init__(self, pet):
        super().__init__(pet)
        self.state_name = PetState.EXCITED

    @property
    def animation_state(self):
        return "excited"

    def enter(self):
        # Stand completely still — pet watches the video in place wherever it is
        self.pet.speed = 0
        self.pet.set_target(self.pet.x, self.pet.y)
        if self.pet.debug_mode:
            print("[State] Entered EXCITED. Watching video in place!")

    def update(self, dt):
        # Stay still — the video detector in pet.py will exit this state automatically
        pass
