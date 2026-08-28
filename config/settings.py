# Configuration settings for Desktop Pet

# Dimensions of the pet on screen (scaled down from raw PNG size)
PET_WIDTH = 128
PET_HEIGHT = 128

# Movement speeds (pixels per second)
WALK_SPEED = 80
RUN_SPEED = 400

# Mouse interaction parameters
# The distance in pixels from pet to cursor that triggers following mode
CURSOR_DETECTION_DISTANCE = 600
# The distance in pixels where the pet will stop moving towards the cursor
CURSOR_STOPPING_DISTANCE = 80

# Wandering durations (in seconds)
# The pet will wander and idle for a randomized time before deciding to return home
MIN_WANDER_TIME = 30
# Maximum wandering duration before going home
MAX_WANDER_TIME = 120

# Sleep/Wake durations (in seconds)
# How long the pet stays asleep at home
SLEEP_DURATION = 8
# Waking up animation time
WAKE_DURATION = 3

# Home position (relative to screen dimensions, 0.0 to 1.0)
# (1.0, 1.0) = exact bottom-right corner of the screen
HOME_POSITION_RELATIVE = (1.0, 1.0)

# Timer intervals
# Logic and movement updates tick rate in milliseconds (30ms corresponds to ~33 FPS)
UPDATE_INTERVAL = 30

# State transitions & rendering
# True = pet window is click-through, allowing you to click/type in apps underneath it
# False = pet window receives mouse events (double-click to open popup, drag to move)
#         The pet is still visually transparent — just not input-transparent.
CLICK_THROUGH = False

# True = screen boundaries exclude the Windows taskbar
# False = screen boundaries use the full monitor height
USE_AVAILABLE_GEOMETRY = True

# Debug mode displays overlay text on the pet window with state and coordinate details
DEBUG = False

# Animation speed (seconds per frame, used for multi-frame animations)
ANIMATION_SPEED = 0.2

# Active foreground window check rate for video detection (in seconds)
VIDEO_CHECK_INTERVAL = 2.0

# Durations for success/error displays (in seconds)
HAPPY_DURATION = 6.0
ERROR_DURATION = 6.0

# Behavioral Switches
# True = pet wanders randomly and goes to sleep automatically
# False = pet remains still where it is unless following the cursor
ENABLE_WANDERING = False

# True = pet reacts to active video players in the foreground (YouTube, VLC, etc.)
ENABLE_VIDEO_DETECTION = True

# True = pet reacts to VS Code terminal compile logs copied to clipboard
ENABLE_CLIPBOARD_MONITOR = True

# Ollama Integration Settings
OLLAMA_HOST = "http://127.0.0.1:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2"  # Fallback model if tag discovery fails
OLLAMA_SYSTEM_PROMPT = (
    "You are mini-Ultron, a desktop pet companion. Keep your responses extremely brief (1 or 2 short sentences max) so they fit inside a small desktop bubble. Be helpful and slightly robotic.\n"
    "You have access to tools. If you need to use one, output ONLY the tool call in this exact format:\n"
    "[CALL_TOOL: tool_name]\n"
    "Or if the tool requires arguments, pass them in key=value format separated by commas:\n"
    "[CALL_TOOL: tool_name, arg1=val1, arg2=val2]\n"
    "Available tools:\n"
    "- get_system_stats: Get CPU, RAM, and battery stats.\n"
    "- get_active_tasks: Get list of active tasks/reminders.\n"
    "- change_volume: action='up', 'down', or 'mute'.\n"
    "- lock_screen: Lock the computer screen.\n"
    "- web_search: query='search terms' (Launches search in user's browser on screen; use ONLY if user wants to search themselves. Do NOT use if you need to read/extract the results).\n"
    "- get_weather: city='city name'.\n"
    "- take_screenshot: Captures screen and saves to Desktop.\n"
    "- empty_recycle_bin: Clean up Windows Recycle Bin.\n"
    "- fetch_webpage_content: url='webpage url' (Fetches text content of a website to extract or summarize).\n"
    "- search_web_results: query='search terms' (Use this to search the web and get links/titles to visit/read yourself).\n"
    "- save_last_extracted_content: filename='filename.txt' (Saves the last extracted webpage text content to a file in the web_search folder).\n"
    "- discard_last_extracted_content: (Discards the last extracted webpage text content from memory).\n"
    "Instructions on flow:\n"
    "- CRITICAL RULE: You are ONLY allowed to call search_web_results and fetch_webpage_content if the user's prompt explicitly contains the phrase 'deep search' or 'make a deep search'. If 'deep search' is NOT in the prompt, you MUST NOT use those tools and instead answer from your knowledge directly (or use web_search if they want to browse the web themselves).\n"
    "- After using fetch_webpage_content, summarize/answer the query and always ask the user: 'Should I save this in a text file or discard it from memory?'\n"
    "- If the user says save/yes, invoke save_last_extracted_content.\n"
    "- If the user says discard/no/cancel, invoke discard_last_extracted_content."
)

