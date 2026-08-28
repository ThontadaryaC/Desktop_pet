import sys
import os
import json
import subprocess
import ctypes
import webbrowser
import requests
import base64
import urllib.parse
from bs4 import BeautifulSoup

# Set stdout to write UTF-8 encoded text on Windows to prevent UnicodeEncodeError
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

TASKS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks_memory.json")
LAST_EXTRACTED_CONTENT = ""

def get_system_stats():
    # 1. Query CPU
    cpu_val = "Unknown"
    try:
        res = subprocess.run(
            ["powershell", "-Command", "Get-CimInstance Win32_Processor | Select-Object -ExpandProperty LoadPercentage"],
            capture_output=True, text=True, timeout=5
        )
        if res.returncode == 0 and res.stdout.strip():
            cpu_val = f"{res.stdout.strip()}%"
    except Exception as e:
        cpu_val = f"Error ({str(e)})"

    # 2. Query RAM
    ram_val = "Unknown"
    try:
        res = subprocess.run(
            ["powershell", "-Command", "Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory, TotalVisibleMemorySize"],
            capture_output=True, text=True, timeout=5
        )
        if res.returncode == 0 and res.stdout.strip():
            lines = [l.strip() for l in res.stdout.strip().split("\n") if l.strip()]
            if len(lines) >= 2:
                parts = lines[-1].split()
                if len(parts) >= 2:
                    free_kb = int(parts[0])
                    total_kb = int(parts[1])
                    used_kb = total_kb - free_kb
                    pct = round((used_kb / total_kb) * 100)
                    ram_val = f"{pct}% ({round(used_kb / 1024 / 1024, 1)} GB of {round(total_kb / 1024 / 1024, 1)} GB used)"
    except Exception as e:
        ram_val = f"Error ({str(e)})"

    # 3. Query Battery
    battery_val = "No battery found / Desktop PC"
    try:
        res = subprocess.run(
            ["powershell", "-Command", "Get-CimInstance Win32_Battery | Select-Object -ExpandProperty EstimatedChargeRemaining"],
            capture_output=True, text=True, timeout=5
        )
        if res.returncode == 0 and res.stdout.strip():
            charges = [c.strip() for c in res.stdout.strip().split("\n") if c.strip()]
            if charges:
                battery_val = ", ".join([f"{c}%" for c in charges])
    except Exception:
        pass

    return (
        f"System Statistics:\n"
        f"- CPU Load: {cpu_val}\n"
        f"- Memory (RAM) Usage: {ram_val}\n"
        f"- Battery Charge: {battery_val}"
    )

def get_active_tasks():
    if os.path.exists(TASKS_FILE):
        try:
            with open(TASKS_FILE, "r") as f:
                tasks = json.load(f)
                if not tasks:
                    return "You have no pending tasks in your memory."
                res_str = "Here are your active tasks:\n"
                for idx, t in enumerate(tasks, 1):
                    res_str += f"{idx}. {t['text']}\n"
                return res_str
        except Exception:
            pass
    return "Failed to load tasks or no tasks exist."

def change_volume(action):
    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        if action == "up":
            for _ in range(5):
                shell.SendKeys(chr(0xAF))
            return "Increased audio volume."
        elif action == "down":
            for _ in range(5):
                shell.SendKeys(chr(0xAE))
            return "Decreased audio volume."
        elif action == "mute":
            shell.SendKeys(chr(0xAD))
            return "Toggled audio mute."
        else:
            return f"Invalid action: '{action}'. Choose 'up', 'down', or 'mute'."
    except Exception as e:
        return f"Failed to modify volume: {str(e)}"

def lock_screen():
    try:
        ctypes.windll.user32.LockWorkStation()
        return "System locked successfully."
    except Exception as e:
        return f"Failed to lock screen: {str(e)}"

def web_search(query):
    try:
        import urllib.parse
        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return f"Google search opened in browser for: '{query}'"
    except Exception as e:
        return f"Failed to perform web search: {str(e)}"

def get_weather(city):
    try:
        import urllib.request
        import urllib.parse
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=3"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5.0) as response:
            weather_text = response.read().decode('utf-8').strip()
        if weather_text:
            return weather_text
        return f"Could not retrieve weather details for {city}."
    except Exception as e:
        return f"Failed to retrieve weather: {str(e)}"

def take_screenshot():
    try:
        from PIL import ImageGrab
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        screenshot_path = os.path.join(desktop, "screenshot.png")
        img = ImageGrab.grab()
        img.save(screenshot_path)
        return "Screenshot captured and saved to Desktop as 'screenshot.png'."
    except Exception as e:
        return f"Failed to take screenshot: {str(e)}"

def empty_recycle_bin():
    try:
        # Flags: 7 = SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
        return "Recycle bin emptied successfully."
    except Exception as e:
        return f"Failed to empty Recycle Bin: {str(e)}"

def fetch_webpage_content(url):
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, 'html.parser')

        # Remove elements that are typically not useful content
        for element in soup(["script", "style", "header", "footer", "nav", "aside", "noscript"]):
            element.decompose()

        # Get text
        text = soup.get_text(separator=' ')

        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = '\n'.join(chunk for chunk in chunks if chunk)

        # Truncate content to avoid exceeding context window
        max_chars = 4000
        if len(text) > max_chars:
            text = text[:max_chars] + "\n... (content truncated)"

        if not text.strip():
            return "No readable text content found on the webpage."

        global LAST_EXTRACTED_CONTENT
        LAST_EXTRACTED_CONTENT = text

        return f"Content of {url}:\n\n{text}"
    except Exception as e:
        return f"Failed to fetch webpage content: {str(e)}"

def decode_bing_url(url):
    try:
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        if 'u' in qs:
            val = qs['u'][0]
            if val.startswith('a1'):
                val = val[2:]
            val = val.replace('-', '+').replace('_', '/')
            missing_padding = len(val) % 4
            if missing_padding:
                val += '=' * (4 - missing_padding)
            decoded = base64.b64decode(val).decode('utf-8', errors='ignore')
            return decoded
    except Exception:
        pass
    return url

def search_web_results(query):
    try:
        url = f"https://www.bing.com/search?q={urllib.parse.quote(query)}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, 'html.parser')
        results = []
        for li in soup.find_all('li', class_='b_algo'):
            h2 = li.find('h2')
            if h2:
                a = h2.find('a', href=True)
                if a:
                    title = a.get_text(strip=True)
                    href = a['href']
                    cleaned_url = decode_bing_url(href)
                    results.append({"title": title, "url": cleaned_url})
                    if len(results) >= 5:
                        break

        if not results:
            return f"No search results found for: '{query}'"

        res_str = f"Search results for '{query}':\n"
        for i, r in enumerate(results, 1):
            res_str += f"{i}. {r['title']} - {r['url']}\n"
        return res_str
    except Exception as e:
        return f"Failed to perform web search: {str(e)}"

def save_last_extracted_content(filename):
    global LAST_EXTRACTED_CONTENT
    if not LAST_EXTRACTED_CONTENT.strip():
        return "No extracted content found in memory to save. Please search and visit a website first."
    
    # Sanitize filename
    if not filename:
        filename = "extracted_web_data.txt"
    filename = filename.strip()
    filename = os.path.basename(filename)
    if not filename.lower().endswith(".txt"):
        filename += ".txt"
        
    try:
        project_root = os.path.dirname(os.path.abspath(__file__))
        
        # Create both folders to handle spelling variations
        dir_search = os.path.join(project_root, "web_search")
        dir_serch = os.path.join(project_root, "web_serch")
        
        os.makedirs(dir_search, exist_ok=True)
        os.makedirs(dir_serch, exist_ok=True)
        
        path_search = os.path.join(dir_search, filename)
        path_serch = os.path.join(dir_serch, filename)
        
        with open(path_search, "w", encoding="utf-8") as f:
            f.write(LAST_EXTRACTED_CONTENT)
            
        with open(path_serch, "w", encoding="utf-8") as f:
            f.write(LAST_EXTRACTED_CONTENT)
            
        return f"Successfully saved the extracted data to web_search/{filename}."
    except Exception as e:
        return f"Failed to save extracted content: {str(e)}"

def discard_last_extracted_content():
    global LAST_EXTRACTED_CONTENT
    LAST_EXTRACTED_CONTENT = ""
    return "Extracted content has been discarded from memory."

def main():
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            
            request = json.loads(line)
            method = request.get("method")
            req_id = request.get("id")
            
            # MCP Protocol Handshake & Tool Invocation
            if method == "initialize":
                response = {
                    "jsonrpc": "2.0",
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "serverInfo": {
                            "name": "lightweight-system-stats-mcp",
                            "version": "1.0.0"
                        }
                    },
                    "id": req_id
                }
            elif method == "tools/list":
                response = {
                    "jsonrpc": "2.0",
                    "result": {
                        "tools": [
                          {
                            "name": "get_system_stats",
                            "description": "Returns current CPU load, RAM usage, and battery/power status.",
                            "inputSchema": { "type": "object", "properties": {} }
                          },
                          {
                            "name": "get_active_tasks",
                            "description": "Returns the list of pending tasks saved in the pet's memory.",
                            "inputSchema": { "type": "object", "properties": {} }
                          },
                          {
                            "name": "change_volume",
                            "description": "Adjusts Windows audio volume up, down, or mutes it.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "action": { "type": "string", "enum": ["up", "down", "mute"] }
                              },
                              "required": ["action"]
                            }
                          },
                          {
                            "name": "lock_screen",
                            "description": "Locks the Windows system screen immediately.",
                            "inputSchema": { "type": "object", "properties": {} }
                          },
                          {
                            "name": "web_search",
                            "description": "Launches a web search query in the user's default browser.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "query": { "type": "string" }
                              },
                              "required": ["query"]
                            }
                          },
                          {
                            "name": "get_weather",
                            "description": "Fetches current weather information for a specified city.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "city": { "type": "string" }
                              },
                              "required": ["city"]
                            }
                          },
                          {
                            "name": "take_screenshot",
                            "description": "Takes a screenshot of the main screen and saves it as screenshot.png on the user's Desktop.",
                            "inputSchema": { "type": "object", "properties": {} }
                          },
                          {
                            "name": "empty_recycle_bin",
                            "description": "Cleans and empties the Windows Recycle Bin without confirmation.",
                            "inputSchema": { "type": "object", "properties": {} }
                          },
                          {
                            "name": "fetch_webpage_content",
                            "description": "Fetches and returns the readable text content of a specified URL/webpage to extract information or summarize.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "url": { "type": "string" }
                              },
                              "required": ["url"]
                            }
                          },
                          {
                            "name": "search_web_results",
                            "description": "Searches the web for a query and returns the top titles and URLs of search results. Use this when the user asks for a search, updates, or to find relevant links.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "query": { "type": "string" }
                              },
                              "required": ["query"]
                            }
                          },
                          {
                            "name": "save_last_extracted_content",
                            "description": "Saves the last extracted/scraped webpage text content to a file in the web_search (and web_serch) folder.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {
                                "filename": { "type": "string", "description": "Name of the text file to write, e.g. 'python_courses.txt'" }
                              },
                              "required": []
                            }
                          },
                          {
                            "name": "discard_last_extracted_content",
                            "description": "Discards the last extracted/scraped webpage text content from memory.",
                            "inputSchema": {
                              "type": "object",
                              "properties": {}
                            }
                          }
                        ]
                    },
                    "id": req_id
                }
            elif method == "tools/call":
                params = request.get("params", {})
                name = params.get("name")
                arguments = params.get("arguments", {})
                
                result_text = ""
                if name == "get_system_stats":
                    result_text = get_system_stats()
                elif name == "get_active_tasks":
                    result_text = get_active_tasks()
                elif name == "change_volume":
                    result_text = change_volume(arguments.get("action", ""))
                elif name == "lock_screen":
                    result_text = lock_screen()
                elif name == "web_search":
                    result_text = web_search(arguments.get("query", ""))
                elif name == "get_weather":
                    result_text = get_weather(arguments.get("city", ""))
                elif name == "take_screenshot":
                    result_text = take_screenshot()
                elif name == "empty_recycle_bin":
                    result_text = empty_recycle_bin()
                elif name == "fetch_webpage_content":
                    result_text = fetch_webpage_content(arguments.get("url", ""))
                elif name == "search_web_results":
                    result_text = search_web_results(arguments.get("query", ""))
                elif name == "save_last_extracted_content":
                    result_text = save_last_extracted_content(arguments.get("filename", ""))
                elif name == "discard_last_extracted_content":
                    result_text = discard_last_extracted_content()
                else:
                    result_text = f"Error: Tool '{name}' not found."
                
                response = {
                    "jsonrpc": "2.0",
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result_text
                            }
                        ]
                    },
                    "id": req_id
                }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32601,
                        "message": f"Method '{method}' not found."
                    },
                    "id": req_id
                }
            
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
            
        except Exception as e:
            # Prevent server crash on bad input
            err_res = {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": f"Internal server error: {str(e)}"
                },
                "id": None
            }
            sys.stdout.write(json.dumps(err_res) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
