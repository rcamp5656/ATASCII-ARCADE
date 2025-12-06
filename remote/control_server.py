# --- File: control_server.py (Two-Port Authentication) ---
import asyncio
import importlib
import os
import sys
import time
import secrets

# --- Configuration ---
CONTROL_HOST = '0.0.0.0'
COMMAND_PORT = 9999
AUTH_PORT = 5555 # The new dedicated password port
SYSOP_PASSWORD = "@Atari7900@Atari0097" # Set your main password here

# A temporary store for single-use tokens. In a larger application, this might be a database.
VALID_TOKENS = set()

def log_message(message):
    """Simple logger for the control server."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] CONTROL: {message}"
    print(log_entry)

def reload_module(module_name):
    """Safely reloads a given module."""
    try:
        if module_name in sys.modules:
            module_obj = sys.modules[module_name]
            importlib.reload(module_obj)
            response = f"Successfully reloaded module: {module_name}"
            log_message(response)
            return response + "\n"
        else:
            return f"Error: Module '{module_name}' not found in memory.\n"
    except Exception as e:
        log_message(f"ERROR - Failed to reload {module_name}: {e}")
        return f"Error reloading {module_name}: {e}\n"

async def handle_auth_connection(reader, writer):
    """Handles connections on the password port (5555)."""
    peer = writer.get_extra_info('peername')
    log_message(f"Auth attempt from {peer} on port {AUTH_PORT}")
    
    try:
        password = (await reader.readline()).decode().strip()
        if password == SYSOP_PASSWORD:
            token = secrets.token_hex(16)
            VALID_TOKENS.add(token)
            writer.write(f"TOKEN:{token}\n".encode())
            await writer.drain()
            log_message(f"Correct password from {peer}. Issued token.")
        else:
            writer.write(b"Invalid password.\n")
            await writer.drain()
            log_message(f"Invalid password attempt from {peer}.")
    finally:
        writer.close()
        await writer.wait_closed()

async def handle_command_connection(reader, writer):
    """Handles connections on the command port (9999)."""
    peer = writer.get_extra_info('peername')
    log_message(f"Command attempt from {peer} on port {COMMAND_PORT}")
    
    try:
        token = (await reader.readline()).decode().strip()
        if token in VALID_TOKENS:
            VALID_TOKENS.remove(token) # Tokens are single-use
            writer.write(b"Authentication successful. Awaiting command...\n")
            await writer.drain()
        else:
            writer.write(b"Authentication failed: Invalid or expired token.\n")
            await writer.drain()
            log_message(f"Invalid token from {peer}.")
            return

        command_line = await reader.readline()
        if not command_line: return

        # (The rest of the UPLOAD/RELOAD logic is the same as before)
        command_str = command_line.decode().strip()
        parts = command_str.split()
        verb = parts[0].upper() if parts else ""

        if verb == "RELOAD" and len(parts) > 1:
            module_name = parts[1]
            response = reload_module(module_name)
            writer.write(response.encode())

        elif verb == "UPLOAD" and len(parts) > 2:
            remote_path = parts[1]
            try:
                file_size = int(parts[2])
                base_dir = os.path.abspath(os.path.dirname(__file__))
                full_path = os.path.abspath(os.path.join(base_dir, remote_path.replace('/', os.sep)))

                if not full_path.startswith(base_dir):
                    raise PermissionError("Upload path is outside the project directory.")

                os.makedirs(os.path.dirname(full_path), exist_ok=True)

                with open(full_path, 'wb') as f:
                    bytes_read = 0
                    while bytes_read < file_size:
                        chunk = await reader.read(min(4096, file_size - bytes_read))
                        if not chunk: break
                        f.write(chunk)
                        bytes_read += len(chunk)
                
                response = f"Successfully uploaded {remote_path} ({file_size} bytes)."
                log_message(response)

                if remote_path.endswith('.py'):
                    module_name = remote_path.replace('.py', '').replace(os.sep, '.')
                    reload_response = reload_module(module_name)
                    response += f"\n{reload_response.strip()}"

                writer.write(response.encode())

            except Exception as e:
                log_message(f"ERROR - Upload failed: {e}")
                writer.write(f"Error during upload: {e}\n".encode())
        else:
            writer.write(b"Unknown command.\n")

    except Exception as e:
        log_message(f"ERROR in command connection: {e}")
    finally:
        writer.close()
        await writer.wait_closed()

async def main():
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