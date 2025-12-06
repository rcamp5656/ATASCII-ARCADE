# --- File: utils/log_utils.py ---
import os
import time

LOG_FILE = "server.log"

def log_message(message):
    """Logs a standard message to file and console."""
    timestamp = time.strftime("[%Y-%m-%d %H:%M:%S]", time.gmtime())
    full_message = f"{timestamp} {message}\n"
    # In a production environment, consider more robust logging libraries
    try:
        with open(LOG_FILE, "a", encoding='utf-8') as f:
            f.write(full_message)
    except Exception as e:
        # Fallback to print if logging fails
        print(f"CRITICAL: Logging to {LOG_FILE} failed: {e}")
    print(full_message, end="")

def log_error(error_message):
    """Logs an error message, clearly marking it as an ERROR."""
    log_message(f"ERROR: {error_message}")