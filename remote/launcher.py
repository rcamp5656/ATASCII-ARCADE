# --- File: launcher.py ---
import subprocess
import sys
import os

# A list of all server scripts to launch
scripts_to_launch = ['atari_bbs.py', 'control_server.py']

print("--- ATASCII Arcade Multi-Server Launcher ---")

try:
    for script in scripts_to_launch:
        if os.path.exists(script):
            # On Windows, this creates a new, independent console window for each server
            subprocess.Popen([sys.executable, script], creationflags=subprocess.CREATE_NEW_CONSOLE)
            print(f"Successfully started {script} in a new window.")
        else:
            print(f"Warning: '{script}' not found. Skipping.")
    
    print("\nAll servers launched. You can close this launcher window now.")

except Exception as e:
    print(f"An error occurred while launching servers: {e}")
finally:
    input("Press Enter to exit the launcher...")