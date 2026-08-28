# Windows Desktop Pet

An animated virtual pet that lives on your Windows desktop. It runs in a transparent, always-on-top, borderless click-through window using Python and PySide6. The pet wanders around your screen, follows the mouse cursor, and returns to its home to sleep.

---

## Features

- **Translucent Click-Through Window**: The pet displays without a rectangular background and does not block clicks or capture keyboard focus. You can interact with applications like Chrome, VS Code, and the desktop directly "through" the pet.
- **Global Mouse Tracking**: The pet tracks the Windows cursor position globally across the screen (even over other applications) and smoothly approaches it.
- **Multi-Monitor and Taskbar Awareness**: Detects screen geometries dynamically and scales boundaries to respect taskbar offsets. It can travel across multiple screens following the mouse cursor.
- **Home & Sleep Cycle**: Periodically returns home (bottom-left area of your monitor) to sleep, plays a sleeping animation, and then wakes up to resume wandering.
- **System Tray Integration**: Control the pet from the system tray menu: Pause, Resume, force Go Home, or Exit.
- **Debug Mode Overlay**: View real-time state, position coordinates, target coordinates, and speed values.

---

## File Structure

The project has been organized as follows:
```
Desk_top_pet/
│
├── main.py                 # Application entry point & tray menu setup
├── requirements.txt        # PIP dependencies (PySide6, Pillow)
├── README.md               # User manual and documentation
│
├── config/
│   └── settings.py         # Customizable configuration values
│
├── pet/
│   ├── __init__.py         # Package declaration
│   ├── pet.py              # Main DesktopPet state coordinator
│   ├── states.py           # State Machine (Idle, Wander, Follow, Sleep, Wake)
│   ├── movement.py         # Vector step calculations & screen boundary clamping
│   └── animation.py        # Sprite loader, frame cycler, and horizontal flipping
│
└── Assets/                 # Sprites folder containing PNG states
    ├── Working_time.png    # Idle state
    ├── Moving_Right_left.png # Walking/Moving state
    ├── Exitement.png       # Running/Follow cursor state
    ├── Sleeping.png        # Sleeping state
    ├── Happy_or_done.png   # Waking/Happy state
    └── Any_Error.png       # Error/Fallback state
```

---

## Installation

### Prerequisites
- Windows OS
- Python 3.8 or higher installed and added to your system `PATH`.

### Steps
1. Open PowerShell or Command Prompt.
2. Navigate to the project root directory:
   ```cmd
   cd c:\Users\cool\Desktop\Desk_top_pet
   ```
3. Install the required dependencies:
   ```cmd
   pip install -r requirements.txt
   ```
   *(Note: `PySide6` and `Pillow` are required. If they are already installed on your system, this step will finish immediately).*

---

## Running the Application

There are two ways to start the pet:

### Option 1: Double-Click the Batch File (Recommended)
Simply double-click on the `run_pet.bat` file in the project folder. This launches the pet in windowless mode (`pythonw`), so no empty command prompt window stays open on your desktop.

### Option 2: Run via Command Line
Open a command prompt in the project root folder and execute:
```cmd
python main.py
```

To close the application, right-click the pet's tray icon (usually in the taskbar bottom-right status tray area) and select **Exit**.

---

## Configuration Settings

You can customize the pet's behavior by editing the `config/settings.py` file in a text editor:

### How to Change Pet Speed
Modify the speed values (in pixels per second) in `config/settings.py`:
```python
# Movement speeds (pixels per second)
WALK_SPEED = 80        # Speed during normal wandering and return-home
RUN_SPEED = 160        # Speed when running to catch the cursor
```

### How to Change Home Position
The home position is defined as a relative percentage of the screen dimensions `(X, Y)`, where `0.0` is the top/left edge and `1.0` is the bottom/right edge.
Modify `HOME_POSITION_RELATIVE` in `config/settings.py`:
```python
# (0.05, 0.85) places home 5% from left and 85% from top of the screen (bottom-left)
HOME_POSITION_RELATIVE = (0.05, 0.85)
```
If you wanted it in the bottom-right, you could set:
```python
HOME_POSITION_RELATIVE = (0.90, 0.85)
```

### Enabling Debug mode
To display a debug overlay showing coordinates, speeds, targets, and active states directly on the pet:
```python
DEBUG = True
```

---

## Customizing Character Animations

The application supports two ways to load graphics, making it extremely easy to replace assets:

### Option 1: Simple PNG Overwrites (Single-Frame Animations)
The current assets are single-frame PNG drawings. To replace them, simply overwrite the corresponding PNG file in the `Assets/` directory with a custom transparent PNG of your choice:
- `Working_time.png` -> Idle state
- `Moving_Right_left.png` -> Walking state (pet faces right by default; it is flipped horizontally automatically when moving left)
- `Exitement.png` -> Cursor following state
- `Sleeping.png` -> Sleep state
- `Happy_or_done.png` -> Wake state

### Option 2: Folder of Multi-Frame Animations (Spritesheets)
To create multi-frame loop animations for a state, create a subdirectory matching the state's name inside the `Assets/` folder, and place individual frames inside it as sequential PNGs:
1. Create a subfolder: e.g. `Assets/walk/`
2. Add sequence PNGs: `Assets/walk/frame_01.png`, `Assets/walk/frame_02.png`, `Assets/walk/frame_03.png`, etc.
3. The animation controller will automatically detect the subfolder, load all frames in alphabetical order, and play them in a loop during that state.
4. Supported state subfolder names are:
   - `idle`
   - `walk`
   - `run`
   - `sleep`
   - `wake`
   - `error`

---

## Troubleshooting & Known Limitations

- **Pet is Click-Through**: If you want to click directly on the pet to interact with it, change `CLICK_THROUGH = False` in `config/settings.py`. When enabled (default), mouse clicks pass straight through the pet.
- **Taskbar overlapping**: By default, boundary logic avoids the taskbar. If you want the pet to walk behind/over the taskbar, set `USE_AVAILABLE_GEOMETRY = False` in `config/settings.py`.
- **Primary Screen Boundary**: On some multi-monitor configurations, virtual screens might have non-standard layouts. If the pet starts off-screen or goes out of bounds, toggle Pause and select **Go Home** to reset it.
