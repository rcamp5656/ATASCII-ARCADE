# --- File: control_server.py (UPDATED with full IPC client logic) ---
import asyncio
import os
import sys
import time
import secrets

# --- Configuration ---
CONTROL_HOST = '127.0.0.1' 
AUTH_PORT = 5555
COMMAND_PORT = 9999
SYSOP_PASSWORD = "@Atari7900@Atari7900"
# --- NEW: IPC Configuration ---
# This must match the IPC settings in atari_bbs.py
BBS_IPC_HOST = "127.0.0.1"
BBS_IPC_PORT = 8888

VALID_TOKENS = set()

def log_message(message):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] CONTROL: {message}"
    print(log_entry)

# --- NEW: Function to send reload command to main BBS ---
async def signal_main_bbs_to_reload(module_name):
    """Connects to the main BBS IPC port and tells it to reload a module."""
    try:
        reader, writer = await asyncio.open_connection(BBS_IPC_HOST, BBS_IPC_PORT)
        command = f"RELOAD {module_name}\n"
        writer.write(command.encode())
        await writer.drain()
        response = await reader.readline()
        writer.close()
        await writer.wait_closed()
        return response.decode()
    except ConnectionRefusedError:
        log_error(f"IPC: Connection refused. Is the main atari_bbs.py server running?")
        return "IPC Error: Main BBS server is not responding.\n"
    except Exception as e:
        log_error(f"IPC: An error occurred: {e}")
        return f"IPC Error: {e}\n"

async def handle_auth_connection(reader, writer):
    # This function remains the same
    peer = writer.get_extra_info('peername')
    log_message(f"Auth attempt from {peer} on port {AUTH_PORT}")
    try:
        password = (await reader.readline()).decode().strip()
        if password == SYSOP_PASSWORD:
            token = secrets.token_hex(16)
            VALID_TOKENS.add(token)
            writer.write(f"TOKEN:{token}\n".encode()); await writer.drain()
            log_message(f"Correct password from {peer}. Issued token.")
        else:
            writer.write(b"Invalid password.\n"); await writer.drain()
            log_message(f"Invalid password attempt from {peer}.")
    finally:
        writer.close(); await writer.wait_closed()

async def handle_command_connection(reader, writer):
    # --- UPDATED: This function now uses the IPC client ---
    peer = writer.get_extra_info('peername')
    log_message(f"Command attempt from {peer} on port {COMMAND_PORT}")
    try:
        token = (await reader.readline()).decode().strip()
        if token in VALID_TOKENS:
            VALID_TOKENS.remove(token)
            writer.write(b"Authentication successful. Awaiting command...\n"); await writer.drain()
        else:
            writer.write(b"Authentication failed: Invalid or expired token.\n"); await writer.drain()
            log_message(f"Invalid token from {peer}.")
            return

        command_line = await reader.readline()
        if not command_line: return
        command_str = command_line.decode().strip()
        parts = command_str.split(); verb = parts[0].upper() if parts else ""

        if verb == "RELOAD" and len(parts) > 1:
            module_name = parts[1]
            # Signal the main BBS to do the reload and forward its response
            response = await signal_main_bbs_to_reload(module_name)
            writer.write(response.encode())
        elif verb == "UPLOAD" and len(parts) > 2:
            remote_path, file_size = parts[1], int(parts[2])
            base_dir = os.path.abspath(os.path.dirname(__file__))
            full_path = os.path.abspath(os.path.join(base_dir, remote_path.replace('/', os.sep)))
            if not full_path.startswith(base_dir): raise PermissionError("Upload path is outside project directory.")
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, 'wb') as f:
                bytes_read = 0
                while bytes_read < file_size:
                    chunk = await reader.read(min(4096, file_size - bytes_read))
                    if not chunk: break
                    f.write(chunk); bytes_read += len(chunk)
            response = f"Successfully uploaded {remote_path} ({file_size} bytes)."
            log_message(response)
            
            # If it was a python file, now signal the main BBS to reload it
            if remote_path.endswith('.py'):
                module_name = remote_path.replace('.py', '').replace(os.sep, '.')
                reload_response = await signal_main_bbs_to_reload(module_name)
                response += f"\n{reload_response.strip()}"
            
            writer.write(response.encode())
        else:
            writer.write(b"Unknown command.\n")
    finally:
        writer.close(); await writer.wait_closed()

async def main():
    # This function remains the same
    auth_server = await asyncio.start_server(handle_auth_connection, CONTROL_HOST, AUTH_PORT)
    command_server = await asyncio.start_server(handle_command_connection, CONTROL_HOST, COMMAND_PORT)
    log_message(f"Auth server listening on {auth_server.sockets[0].getsockname()}")
    log_message(f"Command server listening on {command_server.sockets[0].getsockname()}")
    async with auth_server, command_server:
        await asyncio.gather(auth_server.serve_forever(), command_server.serve_forever())

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log_message("Control server shutting down.")