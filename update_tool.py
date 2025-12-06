# --- File: update_tool.py (Complete & Final) ---
import asyncio
import argparse
import os

# --- Configuration ---
SERVER_HOST = '99.251.100.100'
COMMAND_PORT = 9999
AUTH_PORT = 5555
SYSOP_PASSWORD = "@Atari7900@Atari7900" # Make sure this matches the server

async def get_session_token():
    """Connects to the auth port to get a single-use token."""
    try:
        reader, writer = await asyncio.open_connection(SERVER_HOST, AUTH_PORT)
        writer.write(SYSOP_PASSWORD.encode() + b'\n')
        await writer.drain()

        response = await reader.readline()
        response_str = response.decode().strip()
        
        writer.close()
        await writer.wait_closed()

        if response_str.startswith("TOKEN:"):
            return response_str.split(':', 1)[1]
        else:
            print(f"Authentication failed: {response_str}")
            return None
    except ConnectionRefusedError:
        print(f"Error: Connection refused on port {AUTH_PORT}. Is control_server.py running?")
        return None
    except Exception as e:
        print(f"Error getting token: {e}")
        return None

async def send_command_with_token(token, command_str):
    """Connects to the command port with a token to execute a command."""
    try:
        reader, writer = await asyncio.open_connection(SERVER_HOST, COMMAND_PORT)
        
        writer.write(token.encode() + b'\n')
        await writer.drain()
        
        auth_response = await reader.readline()
        print(f"Server: {auth_response.decode().strip()}")
        if "failed" in auth_response.decode().lower():
            writer.close(); await writer.wait_closed(); return

        if command_str.startswith("UPLOAD"):
            parts = command_str.split(' ', 2)
            remote_path = parts[1]
            local_path = parts[2]
            
            if not os.path.exists(local_path):
                print(f"Error: Local file not found at '{local_path}'"); return

            file_size = os.path.getsize(local_path)
            header = f"UPLOAD {remote_path} {file_size}\n"
            
            writer.write(header.encode())
            await writer.drain()

            with open(local_path, 'rb') as f:
                writer.write(f.read())
            await writer.drain()
        else:
            writer.write(command_str.encode() + b'\n')
            await writer.drain()

        response = await reader.read(4096)
        print(f'Final Server Response:\n{response.decode().strip()}')

        writer.close()
        await writer.wait_closed()
        
    except ConnectionRefusedError:
        print(f"Error: Connection refused on port {COMMAND_PORT}.")
    except Exception as e:
        print(f"An error occurred during command execution: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Secure remote update tool for the ATASCII Arcade BBS.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    reload_parser = subparsers.add_parser("reload", help="Reload a module on the server (e.g., utils.login_mod)")
    reload_parser.add_argument("module_name", help="The full name of the module to reload.")

    upload_parser = subparsers.add_parser("upload", help="Upload a file to the server (e.g., upload local.py utils/remote.py)")
    upload_parser.add_argument("local_path", help="The local path of the file to upload.")
    upload_parser.add_argument("remote_path", help="The destination path on the server.")

    args = parser.parse_args()

    token = asyncio.run(get_session_token())
    if token:
        if args.command == "reload":
            asyncio.run(send_command_with_token(token, f"RELOAD {args.module_name}"))
        elif args.command == "upload":
            asyncio.run(send_command_with_token(token, f"UPLOAD {args.remote_path} {args.local_path}"))