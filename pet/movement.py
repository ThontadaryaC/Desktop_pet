import math

def calculate_step(current_x, current_y, target_x, target_y, speed, dt):
    """
    Calculate the next position moving towards target_x, target_y at speed.
    dt is the time delta in seconds.
    Returns (next_x, next_y, reached_target)
    """
    dx = target_x - current_x
    dy = target_y - current_y
    dist = math.hypot(dx, dy)
    
    # Calculate how far we can move in this tick
    step = speed * dt
    
    if dist <= step or dist < 0.1:
        # We can reach or exceed the target in this frame
        return target_x, target_y, True
    
    # Move a step towards the target
    next_x = current_x + (dx / dist) * step
    next_y = current_y + (dy / dist) * step
    return next_x, next_y, False

def get_screen_bounds(screen, pet_width, pet_height, use_available=True):
    """
    Obtain screen boundaries (min_x, max_x, min_y, max_y) for a QScreen.
    Accounting for the pet's width and height so the pet stays fully on screen.
    """
    if use_available:
        geom = screen.availableGeometry()
    else:
        geom = screen.geometry()
        
    min_x = geom.x()
    max_x = geom.x() + geom.width() - pet_width
    
    min_y = geom.y()
    max_y = geom.y() + geom.height() - pet_height
    
    # Ensure min <= max even if pet size is larger than screen size (safety check)
    if max_x < min_x:
        max_x = min_x
    if max_y < min_y:
        max_y = min_y
        
    return min_x, max_x, min_y, max_y

def clamp_to_bounds(x, y, bounds):
    """
    Clamps coordinate x, y within the given bounds (min_x, max_x, min_y, max_y)
    """
    min_x, max_x, min_y, max_y = bounds
    clamped_x = max(min_x, min(x, max_x))
    clamped_y = max(min_y, min(y, max_y))
    return clamped_x, clamped_y
