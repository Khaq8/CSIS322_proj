import os
import sys
import time
import shutil
import subprocess
import platform
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SERVER_FILE = BASE_DIR / "server.py"
CLIENT_FILE = BASE_DIR / "client.py"
PYTHON = sys.executable

def open_windows_client():
    subprocess.Popen(
        [PYTHON, str(CLIENT_FILE)],
        cwd=str(BASE_DIR),
        creationflags=subprocess.CREATE_NEW_CONSOLE
    )

def open_linux_client():
    terminals = [
        ("x-terminal-emulator", ["-e"]),
        ("gnome-terminal", ["--"]),
        ("konsole", ["-e"]),
        ("xfce4-terminal", ["-e"])
    ]

    for terminal, arguments in terminals:
        executable = shutil.which(terminal)

        if executable:
            subprocess.Popen(
                [executable] + arguments +
                [PYTHON, str(CLIENT_FILE)],
                cwd=str(BASE_DIR)
            )
            return

    raise RuntimeError(
        "No supported terminal found. "
        "Install xterm, gnome-terminal, or another terminal emulator."
    )

def open_mac_client():
    command = f'cd "{BASE_DIR}" && "{PYTHON}" "{CLIENT_FILE}"'
    command = command.replace("\\", "\\\\").replace('"', '\\"')

    script = (
        'tell application "Terminal"\n'
        f'activate\n'
        f'do script "{command}"\n'
        'end tell'
    )

    subprocess.Popen(["osascript", "-e", script])

def start_server():
    print("[MAIN] Starting TCP server...")

    server = subprocess.Popen(
        [PYTHON, str(SERVER_FILE)],
        cwd=str(BASE_DIR)
    )
    time.sleep(1)

    if server.poll() is not None:
        raise RuntimeError("Server failed to start!")

    print("[MAIN] Server started successfully!")

    return server

def start_clients(number=3):
    system = platform.system()
    print(f"[MAIN] Operating system: {system}")
    print(f"[MAIN] Opening {number} client terminals...")

    for i in range(number):
        print(f"[MAIN] Starting Client {i + 1}...")

        if system == "Windows":
            open_windows_client()

        elif system == "Linux":
            open_linux_client()

        elif system == "Darwin":
            open_mac_client()

        else:
            raise OSError("Unsupported operating system!")

        time.sleep(0.5)

    print("[MAIN] All client terminals opened!")


def main():
    server = None
    try:
        server = start_server()
        start_clients(3)
        print("\n================================")
        print("       TCP QUIZ GAME")
        print("================================")
        print("Server is running.")
        print("Three clients have been opened.")
        print("Play the quiz in each terminal.")
        print("Press CTRL+C to stop the server.")
        print("================================")
        server.wait()

    except KeyboardInterrupt:
        print("\n[MAIN] Shutting down...")

    except Exception as error:
        print(f"[ERROR] {error}")

    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            server.wait()

        print("[MAIN] Program stopped.")


if __name__ == "__main__":
    main()
