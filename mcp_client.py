import sys
import os
import json
import subprocess

class MCPClient:
    def __init__(self):
        self.process = None
        self.msg_id = 0
        self.server_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")
        self.start_server()

    def start_server(self):
        """Starts the mcp_server.py process and executes the initialization handshake."""
        try:
            # Prevent command window flashing on Windows
            creationflags = 0
            if sys.platform == 'win32':
                creationflags = subprocess.CREATE_NO_WINDOW

            self.process = subprocess.Popen(
                [sys.executable, self.server_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                creationflags=creationflags
            )

            # Handshake
            self.send_request("initialize", {})
        except Exception as e:
            print("[MCP Client ERROR] Failed to start MCP Server:", e)
            self.process = None

    def send_request(self, method, params=None):
        """Sends a JSON-RPC request to the server and reads the response."""
        if not self.process or self.process.poll() is not None:
            # Server is not running or crashed, try to restart
            self.start_server()
            if not self.process:
                return {"error": "Server not running"}

        self.msg_id += 1
        req = {
            "jsonrpc": "2.0",
            "method": method,
            "id": self.msg_id
        }
        if params is not None:
            req["params"] = params

        try:
            # Write request line
            self.process.stdin.write(json.dumps(req) + "\n")
            self.process.stdin.flush()

            # Read single response line
            line = self.process.stdout.readline()
            if not line:
                return {"error": "Empty response from server"}
            
            return json.loads(line)
        except Exception as e:
            print(f"[MCP Client ERROR] Communication failed for method '{method}':", e)
            # Force clean up and close process
            self.close()
            return {"error": str(e)}

    def call_tool(self, name, arguments=None):
        """Calls an MCP tool by name and returns the text result."""
        params = {"name": name}
        if arguments:
            params["arguments"] = arguments
            
        res = self.send_request("tools/call", params)
        if "error" in res:
            return f"Error executing tool: {res['error'].get('message', 'Unknown error')}"
        
        try:
            content = res["result"]["content"]
            if content and isinstance(content, list):
                return content[0].get("text", "")
        except KeyError:
            pass
            
        return "No text result returned from tool."

    def close(self):
        """Terminates the server subprocess cleanly."""
        if self.process:
            try:
                self.process.stdin.close()
                self.process.terminate()
                self.process.wait(timeout=2)
            except Exception:
                pass
            self.process = None
