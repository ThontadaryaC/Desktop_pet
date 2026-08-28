import sys
import re
import os
import time
import json
import threading
import subprocess
import webbrowser
from datetime import datetime
from PySide6.QtCore import QTimer, Qt, QObject, Signal
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QPixmap, QColor

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import settings
from ui.pet_window import PetWindow
from ui.pet_popup import PetPopup
from ui.speech_bubble import SpeechBubble
from pet.pet import DesktopPet
from pet.states import PetState
from mcp_client import MCPClient

TASKS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks_memory.json")

# ─── JSON Tasks Memory ────────────────────────────────────────────────
def load_tasks():
    if os.path.exists(TASKS_FILE):
        try:
            with open(TASKS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_tasks(tasks):
    try:
        with open(TASKS_FILE, "w") as f:
            json.dump(tasks, f, indent=2)
    except Exception as e:
        print("[Tasks Memory ERROR] Failed to save tasks:", e)

def add_task(task_text):
    tasks = load_tasks()
    tasks.append({"text": task_text, "timestamp": time.time()})
    save_tasks(tasks)

def clear_tasks():
    save_tasks([])

# ─── Thread-Safe Robotic Text-To-Speech ──────────────────────────────
def robot_speak(text):
    """Speaks the text using Windows SAPI voice in a background thread to prevent freezing the GUI."""
    def run():
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            s = win32com.client.Dispatch("SAPI.SpVoice")
            s.Rate = 2  # slightly faster rate for computerized/robotic styling
            s.Speak(text)
        except Exception as e:
            print("[Speech ERROR] SAPI speak failed:", e)
        finally:
            pythoncom.CoUninitialize()
            
    t = threading.Thread(target=run, daemon=True)
    t.start()

# Thread-safe voice bridge to send commands from background thread to Qt GUI thread
class VoiceBridge(QObject):
    command_received = Signal(str)
    ollama_response_received = Signal(str)

def query_ollama(prompt, bridge, mcp_client):
    """Queries the local Ollama instance in a background thread and handles MCP tool calls iteratively."""
    def run():
        import json
        import urllib.request
        import urllib.error
        
        # 1. Discover models by querying /api/tags
        model = settings.OLLAMA_DEFAULT_MODEL
        tags_url = f"{settings.OLLAMA_HOST}/api/tags"
        try:
            req = urllib.request.Request(tags_url)
            with urllib.request.urlopen(req, timeout=3.0) as response:
                tags_data = json.loads(response.read().decode("utf-8"))
                models_list = tags_data.get("models", [])
                if models_list:
                    model = models_list[0].get("name", model)
        except Exception as e:
            print("[Ollama] Failed to query tags, using default:", e)

        # Initialize messages list
        messages = [
            {"role": "system", "content": settings.OLLAMA_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        chat_url = f"{settings.OLLAMA_HOST}/api/chat"
        max_tool_loops = 3
        loop_count = 0
        
        while loop_count < max_tool_loops:
            loop_count += 1
            payload = {
                "model": model,
                "messages": messages,
                "stream": False
            }
            
            try:
                req_data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    chat_url,
                    data=req_data,
                    headers={"Content-Type": "application/json"}
                )
                with urllib.request.urlopen(req, timeout=60.0) as response:
                    res_data = json.loads(response.read().decode("utf-8"))
                    reply = res_data.get("message", {}).get("content", "").strip()
                    
                    if not reply:
                        bridge.ollama_response_received.emit("I got an empty response from Ollama.")
                        return
                    
                    # Robust tool call parsing using regex to catch different formats from Ollama
                    tool_names = [
                        "get_system_stats", "get_active_tasks", "change_volume", "lock_screen",
                        "web_search", "get_weather", "take_screenshot", "empty_recycle_bin",
                        "fetch_webpage_content", "search_web_results",
                        "save_last_extracted_content", "discard_last_extracted_content"
                    ]
                    pattern = r"\[(?:CALL_TOOL:\s*)?({})\b([^\]]*)\]".format("|".join(tool_names))
                    match = re.search(pattern, reply, re.IGNORECASE)
                    
                    if match:
                        try:
                            matched_name = match.group(1).lower()
                            raw_args = match.group(2).strip()
                            if raw_args.startswith(":") or raw_args.startswith(","):
                                raw_args = raw_args[1:].strip()
                            
                            arguments = {}
                            if raw_args:
                                tool_params = {
                                    "change_volume": "action",
                                    "web_search": "query",
                                    "get_weather": "city",
                                    "fetch_webpage_content": "url",
                                    "search_web_results": "query",
                                    "save_last_extracted_content": "filename"
                                }
                                param_name = tool_params.get(matched_name)
                                if param_name:
                                    if "=" in raw_args:
                                        _, v = raw_args.split("=", 1)
                                        arguments[param_name] = v.strip().strip("'\"")
                                    else:
                                        arguments[param_name] = raw_args.strip().strip("'\"")
                            
                            # Execute the tool via MCPClient (enforcing runtime guardrail for deep search)
                            if matched_name in ["search_web_results", "fetch_webpage_content"] and "deep search" not in prompt.lower():
                                tool_result = "Tool access denied. Programmatic web search and content scraping is strictly restricted. You can only call search_web_results or fetch_webpage_content when the user's prompt explicitly requests a 'deep search' or 'make a deep search'. Inform the user they must specify 'deep search' in their query."
                            elif mcp_client:
                                tool_result = mcp_client.call_tool(matched_name, arguments)
                            else:
                                tool_result = "MCP Client not available."
                            
                            # Append conversation turns
                            messages.append({"role": "assistant", "content": match.group(0)})
                            messages.append({"role": "user", "content": f"[TOOL_RESULT: {tool_result}]"})
                            
                            # Loop back to Ollama with the result
                            continue
                        except Exception as e:
                            print("[Ollama Tool Parse ERROR]:", e)
                            bridge.ollama_response_received.emit("I had trouble parsing the tool instructions.")
                            return
                    
                    # No tool call, return the final reply
                    bridge.ollama_response_received.emit(reply)
                    return
                    
            except urllib.error.URLError as e:
                print("[Ollama Connection ERROR]:", e)
                bridge.ollama_response_received.emit("Ollama is offline. Please launch the Ollama service to chat.")
                return
            except Exception as e:
                print("[Ollama ERROR]:", e)
                bridge.ollama_response_received.emit("An error occurred while talking to Ollama.")
                return
                
        bridge.ollama_response_received.emit("Too many tool call loops requested.")

    t = threading.Thread(target=run, daemon=True)
    t.start()

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # Initialize MCP Client
    app.mcp_client = MCPClient()

    # ── Pet window & controller ────────────────────────────────────────
    window = PetWindow(settings)
    pet    = DesktopPet(window, settings)

    # ── Popup panel (attached beside the pet on double-click) ─────────
    app.popup = PetPopup(pet)

    def open_popup():
        app.popup.show_beside(window)

    # Double-click the floating pet → open popup beside it
    window.double_click_callback = open_popup

    # ── Speech Bubble setup ───────────────────────────────────────────
    app.speech_bubble = SpeechBubble()
    pet.speech_bubble = app.speech_bubble

    # ── Show pet ──────────────────────────────────────────────────────
    window.show()

    # ── Voice Command Handler ─────────────────────────────────────────
    def handle_voice_command(cmd):
        cmd_clean = cmd.lower().strip()
        print(f"[Voice Command] Received: '{cmd_clean}'")
        
        # Check if pet is currently in sleep mode
        if pet.current_state and pet.current_state.state_name == PetState.SLEEP:
            is_wakeup = ("wakeup" in cmd_clean or "wake up" in cmd_clean or cmd_clean == "wake")
            if not is_wakeup:
                print(f"[Voice Command] Ignored: '{cmd_clean}' (Pet is in sleep mode)")
                return
                
        # 1. Identity Query: "what is your name" / "what is name"
        if "what is your name" in cmd_clean or "what is name" in cmd_clean or cmd_clean == "name":
            app.speech_bubble.show_message("🤖 IDENTIFICATION:\nMY NAME IS MINI-ULTRON.", window)
            robot_speak("My name is mini-Ultron.")
            
        # 2. Creator Query: "who made you" / "who created you" / "who is your creator"
        elif "who made you" in cmd_clean or "who created you" in cmd_clean or "who is your creator" in cmd_clean:
            creator_img = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "creator.jpg")
            app.speech_bubble.show_message("🤖 CREATOR IDENTIFIED:\nTHONTADARYA C", window, duration_ms=5000, image_path=creator_img)
            robot_speak("Thontadarya C")
            
        # 3. Hide from screen: "go to sleep and hide" / "sleep and hide" / "hide"
        elif ("sleep and hide" in cmd_clean or 
            "sleep & hide" in cmd_clean or 
            "go to sleep and hide" in cmd_clean or 
            cmd_clean == "hide" or 
            "hide from screen" in cmd_clean or 
            "go to sleep & hide" in cmd_clean):
            
            pet.hide_after_reaching_home = True
            pet.is_manually_locked = True
            pet.change_state(PetState.GO_HOME)
            app.speech_bubble.show_message("🤖 ROBOTIC INTERFACE:\nHIDING IN CORNER...", window)
            robot_speak("Hiding in corner.")
            
        # 2. Go to sleep: "go to sleep" / "sleep"
        elif "go to sleep" in cmd_clean or cmd_clean == "sleep":
            pet.hide_after_reaching_home = False
            pet.is_manually_locked = True
            pet.change_state(PetState.GO_HOME)
            app.speech_bubble.show_message("🤖 ROBOTIC INTERFACE:\nSLEEP MODE ACTIVATED", window)
            robot_speak("Sleep mode activated.")
            
        # 3. Work mode: "work mode activate" / "work mode" / "work"
        elif "work mode activate" in cmd_clean or "work mode" in cmd_clean or cmd_clean == "work":
            pet.hide_after_reaching_home = False
            pet.is_manually_locked = True
            pet.change_state(PetState.WORK)
            app.speech_bubble.show_message("🤖 ROBOTIC INTERFACE:\nWORK MODE ACTIVATED", window)
            robot_speak("Work mode activated.")
            
        # 4. Wakeup: "wakeup" / "wake up" / "wake"
        elif "wakeup" in cmd_clean or "wake up" in cmd_clean or cmd_clean == "wake":
            # If hidden, restore pet window
            if not window.isVisible():
                window.show()
                
            pet.hide_after_reaching_home = False
            pet.is_manually_locked = False
            pet.change_state(PetState.WAKE)
            
            # Determine robotic greeting based on time of day
            hour = datetime.now().hour
            if 5 <= hour < 12:
                greeting = "GOOD MORNING, MASTER."
            elif 12 <= hour < 17:
                greeting = "GOOD AFTERNOON, MASTER."
            else:
                greeting = "GOOD EVENING, MASTER."
                
            msg = f"🤖 SYSTEM ONLINE:\n{greeting}"
            app.speech_bubble.show_message(msg, window)
            robot_speak(f"System online. {greeting}")

        # 4b. Exit / Terminate Program: "close", "exit", "close pet", "exit program", "stop executing"
        elif cmd_clean in ["close", "exit", "close pet", "exit program", "stop executing"]:
            app.speech_bubble.show_message("🤖 ROBOTIC INTERFACE:\nTERMINATING PROCESS...", window)
            robot_speak("Terminating process. Goodbye.")
            QTimer.singleShot(1500, on_exit)

        # 5. Tell Time / Clock
        elif "time" in cmd_clean or "what time is it" in cmd_clean:
            current_time = datetime.now().strftime("%I:%M %p")
            msg = f"🤖 ROBOTIC INTERFACE:\nTHE TIME IS {current_time}"
            app.speech_bubble.show_message(msg, window)
            robot_speak(f"The time is {current_time}")

        # 6. Tell Date / Month / Week / Day
        elif ("date" in cmd_clean or 
              "day" in cmd_clean or 
              "week" in cmd_clean or 
              "month" in cmd_clean or 
              "what is today" in cmd_clean):
            current_date = datetime.now().strftime("%A, %B %d, %Y")
            msg = f"🤖 ROBOTIC INTERFACE:\nTODAY IS {current_date}"
            app.speech_bubble.show_message(msg, window)
            robot_speak(f"Today is {current_date}")

        # 7. Open WhatsApp
        elif "open whatsapp" in cmd_clean:
            app.speech_bubble.show_message("🤖 LAUNCHING:\nWHATSAPP", window)
            robot_speak("Opening WhatsApp")
            try:
                # Launch modern Store app protocol
                subprocess.Popen(["cmd.exe", "/c", "start whatsapp://"])
            except Exception:
                webbrowser.open("https://web.whatsapp.com/")

        # 7b. Close WhatsApp
        elif "close whatsapp" in cmd_clean:
            app.speech_bubble.show_message("🤖 CLOSING:\nWHATSAPP", window)
            robot_speak("Closing WhatsApp")
            try:
                subprocess.Popen(["taskkill", "/f", "/im", "WhatsApp.exe"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception as e:
                print("[Close ERROR] WhatsApp failed:", e)

        # 8. Open Notepad
        elif "open notepad" in cmd_clean:
            app.speech_bubble.show_message("🤖 LAUNCHING:\nNOTEPAD", window)
            robot_speak("Opening Notepad")
            try:
                subprocess.Popen(["notepad.exe"])
            except Exception as e:
                print("[Launch ERROR] Notepad failed:", e)

        # 8b. Close Notepad
        elif "close notepad" in cmd_clean:
            app.speech_bubble.show_message("🤖 CLOSING:\nNOTEPAD", window)
            robot_speak("Closing Notepad")
            try:
                subprocess.Popen(["taskkill", "/f", "/im", "notepad.exe"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception as e:
                print("[Close ERROR] Notepad failed:", e)

        # 9. Open Chrome
        elif "open chrome" in cmd_clean or "open browser" in cmd_clean:
            app.speech_bubble.show_message("🤖 LAUNCHING:\nCHROME BROWSER", window)
            robot_speak("Opening Chrome")
            try:
                subprocess.Popen(["cmd.exe", "/c", "start chrome"])
            except Exception:
                webbrowser.open("https://google.com")

        # 9b. Close Chrome Browser
        elif "close chrome" in cmd_clean or "close browser" in cmd_clean:
            app.speech_bubble.show_message("🤖 CLOSING:\nCHROME BROWSER", window)
            robot_speak("Closing Chrome")
            try:
                subprocess.Popen(["taskkill", "/f", "/im", "chrome.exe"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception as e:
                print("[Close ERROR] Chrome failed:", e)

        # 9c. Open Instagram
        elif "open instagram" in cmd_clean:
            app.speech_bubble.show_message("🤖 LAUNCHING:\nINSTAGRAM", window)
            robot_speak("Opening Instagram")
            try:
                subprocess.Popen(["cmd.exe", "/c", "start instagram://"])
            except Exception:
                webbrowser.open("https://instagram.com")

        # 9d. Close Instagram
        elif "close instagram" in cmd_clean:
            app.speech_bubble.show_message("🤖 CLOSING:\nINSTAGRAM", window)
            robot_speak("Closing Instagram")
            try:
                subprocess.Popen(["taskkill", "/f", "/im", "Instagram.exe"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception as e:
                print("[Close ERROR] Instagram failed:", e)

        # 10. Open Antigravity (opens Antigravity's webpage interface)
        elif "open antigravity" in cmd_clean:
            app.speech_bubble.show_message("🤖 LAUNCHING:\nANTIGRAVITY", window)
            robot_speak("Opening Antigravity homepage")
            webbrowser.open("https://antigravity.google/")

        # 11. Add Task: "add task [text]" or "remember task [text]"
        elif (cmd_clean.startswith("add task ") or 
              cmd_clean.startswith("note task ") or 
              cmd_clean.startswith("remember task ") or
              cmd_clean.startswith("remember ")):
            
            task_text = ""
            if cmd_clean.startswith("add task "):
                task_text = cmd[9:]
            elif cmd_clean.startswith("note task "):
                task_text = cmd[10:]
            elif cmd_clean.startswith("remember task "):
                task_text = cmd[14:]
            elif cmd_clean.startswith("remember "):
                task_text = cmd[9:]
                
            task_text = task_text.strip()
            if task_text:
                add_task(task_text)
                msg = f"🤖 MEMORY UPDATED:\nADDED TASK:\n{task_text}"
                app.speech_bubble.show_message(msg, window)
                robot_speak(f"Task added: {task_text}")
            else:
                msg = "🤖 ROBOTIC INTERFACE:\nTASK TEXT NOT SPECIFIED"
                app.speech_bubble.show_message(msg, window)
                robot_speak("I did not catch the task details. Please say again.")

        # 12. Show Tasks: "what are my tasks" or "show tasks"
        elif ("what are my tasks" in cmd_clean or 
              "show tasks" in cmd_clean or 
              "read my tasks" in cmd_clean or 
              "tell my tasks" in cmd_clean or 
              cmd_clean == "tasks"):
            
            tasks = load_tasks()
            if not tasks:
                msg = "🤖 MEMORY STATUS:\nNO PENDING TASKS."
                app.speech_bubble.show_message(msg, window)
                robot_speak("You have no pending tasks in my memory.")
            else:
                res_str = ""
                speak_str = "You have the following tasks: "
                for idx, t in enumerate(tasks, 1):
                    res_str += f"{idx}. {t['text']}\n"
                    speak_str += f"Number {idx}: {t['text']}. "
                msg = f"🤖 PENDING TASKS:\n{res_str}"
                app.speech_bubble.show_message(msg, window)
                robot_speak(speak_str)

        # 13. Clear Tasks: "clear tasks"
        elif "clear tasks" in cmd_clean or "empty tasks" in cmd_clean or "delete tasks" in cmd_clean:
            clear_tasks()
            msg = "🤖 MEMORY UPDATED:\nTASKS CLEARED."
            app.speech_bubble.show_message(msg, window)
            robot_speak("All daily tasks cleared from memory.")

        # 14. Unrecognized command fallback to Ollama
        else:
            if cmd_clean:
                app.speech_bubble.show_message("🤖 THINKING...", window)
                query_ollama(cmd, app.voice_bridge, app.mcp_client)

    # Instantiate voice bridge and connect to handler
    app.voice_bridge = VoiceBridge()
    app.voice_bridge.command_received.connect(handle_voice_command)

    def handle_ollama_response(response):
        app.speech_bubble.show_message(f"🤖 MINI-ULTRON:\n{response}", window)
        robot_speak(response)

    app.voice_bridge.ollama_response_received.connect(handle_ollama_response)

    # ── Background SpeechRecognition Thread ───────────────────────────
    def start_voice_listening():
        import speech_recognition as sr
        
        def run_listener():
            r = sr.Recognizer()
            r.dynamic_energy_threshold = True
            r.pause_threshold = 0.8
            
            try:
                mic = sr.Microphone()
                with mic as source:
                    # Quick calibration
                    r.adjust_for_ambient_noise(source, duration=1.0)
                
                def callback(recognizer, audio):
                    try:
                        text = recognizer.recognize_google(audio).lower()
                        app.voice_bridge.command_received.emit(text)
                    except sr.UnknownValueError:
                        pass # Ignore ambient sounds
                    except sr.RequestError as e:
                        print(f"[Voice ERROR] API request failed: {e}")
                        
                # Start background listener loop
                app.stop_voice_listener = r.listen_in_background(mic, callback)
                print("[Voice Listener] Active and listening for voice commands...")
            except Exception as ex:
                print(f"[Voice ERROR] Initialization failed: {ex}")
                
        t = threading.Thread(target=run_listener, daemon=True)
        t.start()

    start_voice_listening()

    # ── System Tray ───────────────────────────────────────────────────
    assets_dir = os.path.abspath("Assets")
    tray_icon_img = None
    if os.path.isdir(assets_dir):
        for fname in os.listdir(assets_dir):
            if fname.lower() == "working_time.png":
                tray_icon_img = QIcon(os.path.join(assets_dir, fname))
                break
    if tray_icon_img is None:
        px = QPixmap(32, 32)
        px.fill(QColor(233, 30, 99))
        tray_icon_img = QIcon(px)

    app.tray = QSystemTrayIcon(tray_icon_img, app)
    tray = app.tray
    tray.setToolTip("Desktop Pet — voice controls active")

    menu = QMenu()
    menu.addAction("Open Controls").triggered.connect(open_popup)
    menu.addSeparator()
    def tray_sleep_at_corner():
        if not window.isVisible():
            window.show()
        pet.is_manually_locked = True
        pet.hide_after_reaching_home = False
        pet.change_state(PetState.GO_HOME)

    def tray_work_at_top_center():
        if not window.isVisible():
            window.show()
        pet.is_manually_locked = True
        pet.hide_after_reaching_home = False
        pet.change_state(PetState.WORK)

    menu.addAction("Sleep at Corner").triggered.connect(tray_sleep_at_corner)
    menu.addAction("Work at Top-Center").triggered.connect(tray_work_at_top_center)
    menu.addSeparator()
    
    pause_act  = menu.addAction("Pause Pet")
    resume_act = menu.addAction("Resume Pet")
    resume_act.setEnabled(False)

    def on_pause():
        pet.is_paused = True
        pause_act.setEnabled(False)
        resume_act.setEnabled(True)

    def on_resume():
        pet.is_paused = False
        pause_act.setEnabled(True)
        resume_act.setEnabled(False)
        pet.last_update_time = time.time()

    pause_act.triggered.connect(on_pause)
    resume_act.triggered.connect(on_resume)
    
    menu.addSeparator()
    
    def on_exit():
        timer.stop()
        if hasattr(app, 'stop_voice_listener') and app.stop_voice_listener:
            app.stop_voice_listener(wait_for_stop=False)
        if hasattr(app, 'mcp_client') and app.mcp_client:
            app.mcp_client.close()
        app.speech_bubble.close()
        app.popup.close()
        tray.hide()
        window.close()
        app.quit()
        sys.exit(0)

    menu.addAction("Exit").triggered.connect(on_exit)

    app.tray_menu = menu
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: open_popup())
    tray.show()

    # ── Update loop ───────────────────────────────────────────────────
    timer = QTimer()
    timer.setInterval(settings.UPDATE_INTERVAL)
    timer.timeout.connect(pet.update)
    timer.start()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
