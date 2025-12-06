# --- File: server.py (With Permanent IP Banning) ---
import asyncio
import uuid
import time
import os
import aiosqlite
import asyncssh
import textwrap
import importlib
import sys
import ssl
import socket

from utils.atascii_mod import is_writer_closing, bbs_print, wait
from utils import log_utils
from utils.login_mod import LoginManager
from utils.mainmenu_mod import display_menu_and_get_choice
from utils.bulletin_mod import run_bulletin_menu
from utils.file_mod import run_file_menu
from utils.games_mod import run_games_menu
from utils.message_mod import MessageManager
from utils.sysop_mod import SysOpManager
from utils.config import GAME_CONFIG

SERVER_START_TIME = time.time()
DB_FILE = "bbs.sqlite"
TELNET_PORT, TELNETS_PORT, SSH_PORT, FUJINET_PORT = 1983, 992, 2222, 6502
SSH_HOST_KEY_FILE, FILE_DIR = "ssh_host_key", "BBS_FILES"
CERT_FILE, KEY_FILE = "cert.pem", "key.pem"
IPC_HOST, IPC_PORT = "127.0.0.1", 8888
LOCK_PORT = 19833

# --- MODIFIED: Configuration for Permanent IP Banning ---
BAN_FILE = "banned_ips.txt"
CONNECTION_LIMIT = 12
TIME_WINDOW_SECONDS = 60
CONNECTION_ATTEMPTS = {}
BANNED_IPS = set()

PLAYERS, CHALLENGES, ROOMS = {}, {}, {
    "arcade": {"name": "The Main Arcade", "desc": "You are in the bustling main arcade. The air hums with the sound of dozens of games, and the glow of neon reflects off the polished floor.", "exits": {"north": "games_room", "east": "mail_room"}},
    "games_room": {"name": "The Games Room", "desc": "Rows of glowing arcade cabinets line the walls, from classic single-player challenges to large multiplayer stations.", "exits": {"south": "arcade"}},
    "mail_room": {"name": "The Mail Room", "desc": "A quieter room with a large terminal for accessing the ATASCII Mail system. A bulletin board is on the west wall, and the file transfer station is to the east.", "exits": {"west": "arcade", "north": "bulletin_board", "east": "file_depot"}},
    "bulletin_board": {"name": "The Bulletin Board", "desc": "A large cork board covered in system news, announcements, and welcome messages.", "exits": {"south": "mail_room"}},
    "file_depot": {"name": "The File Depot", "desc": "A sterile room with data conduits running along the walls. This is the main station for uploading and downloading files.", "exits": {"west": "mail_room"}}
}

# --- NEW: Functions to manage the permanent ban file ---
def load_bans():
    """Reads the ban file into the BANNED_IPS set on startup."""
    if os.path.exists(BAN_FILE):
        try:
            with open(BAN_FILE, 'r') as f:
                banned_count = 0
                for line in f:
                    ip = line.strip()
                    if ip:
                        BANNED_IPS.add(ip)
                        banned_count += 1
                log_utils.log_message(f"SECURITY: Loaded {banned_count} IPs from ban file.")
        except Exception as e:
            log_utils.log_error(f"SECURITY: Could not load ban file '{BAN_FILE}': {e}")

def save_ban(ip_address):
    """Appends a newly banned IP to the ban file."""
    try:
        with open(BAN_FILE, 'a') as f:
            f.write(f"{ip_address}\n")
    except Exception as e:
        log_utils.log_error(f"SECURITY: Could not write to ban file '{BAN_FILE}': {e}")

# (No changes to other helper functions)
def reload_module_in_main_server(module_name):
    try:
        if module_name in sys.modules:
            module_obj = sys.modules[module_name]; importlib.reload(module_obj)
            response = f"Successfully reloaded module: {module_name}"; log_utils.log_message(f"RELOAD: {response}")
            return response + "\n"
        else: return f"Error: Module '{module_name}' not loaded in memory.\n"
    except Exception as e:
        log_utils.log_error(f"RELOAD: Failed to reload {module_name}: {e}"); return f"Error reloading {module_name}: {e}\n"
async def handle_ipc_command(reader, writer):
    command = (await reader.readline()).decode().strip(); log_utils.log_message(f"IPC: Received command: {command}")
    parts = command.split(); verb = parts[0].upper() if parts else ""
    if verb == "RELOAD" and len(parts) > 1: writer.write(reload_module_in_main_server(parts[1]).encode())
    else: writer.write(b"Unknown IPC command.\n")
    await writer.drain(); writer.close(); await writer.wait_closed()
class AtariSSHServer(asyncssh.SSHServer):
    def connection_made(self, conn): asyncio.create_task(handle_client(conn, conn))
    def connection_lost(self, exc): pass
class Player:
    def __init__(self, uid, reader, writer, addr):
        self.uid, self.reader, self.writer, self.addr = uid, reader, writer, addr
        self.name, self.access_level, self.session_speed = f"User-{uid[:4]}", 1, 'fast'
        self.status, self.room_id = "idle", "arcade"
async def find_player_by_name(name):
    for p in PLAYERS.values():
        if p.name.lower() == name.lower(): return p
    return None
async def broadcast_to_server(message, exclude_uid=None):
    for p in list(PLAYERS.values()):
        if p.uid != exclude_uid and p.status == 'idle': await bbs_print(p.writer, message, p.session_speed)
async def disconnect_player(player):
    if player and not is_writer_closing(player.writer):
        try: player.writer.close(); await player.writer.wait_closed()
        except Exception: pass
async def launch_game(game_key, participants):
    game_config, game_module = GAME_CONFIG[game_key], GAME_CONFIG[game_key]["module"]
    log_utils.log_message(f"GAME: Launching '{game_key}' for {', '.join([p.name for p in participants])}")
    for p in participants: p.status = 'in_game'
    start_message = f"\n[GAME] Now starting '{game_config['name']}'! Good luck."
    for p in participants: await bbs_print(p.writer, start_message, p.session_speed)
    try:
        if len(participants) == 1:
            game_instance = game_module.GameState(None, None, participants)
        else:
            participant_writers = {p.uid: p.writer for p in participants}
            participant_readers = {p.uid: p.reader for p in participants}
            game_instance = game_module.GameState(participant_writers, participant_readers)
        await game_instance.run_game()
        game_over_msg = getattr(game_instance, 'game_over_message', 'The game has concluded.')
        end_message = f"\n[GAME] '{game_config['name']}' has ended.\n[RESULT] {game_over_msg}\nReturning to the Arcade..."
        for p in participants:
            if not is_writer_closing(p.writer):
                await bbs_print(p.writer, end_message, p.session_speed); await wait(2)
    except Exception as e:
        log_utils.log_error(f"GAME: Critical error during '{game_key}' session: {e}")
        error_message = f"\n[GAME] A critical error occurred. Returning to the Arcade."
        for p in participants:
             if not is_writer_closing(p.writer): await bbs_print(p.writer, error_message, p.session_speed)
    finally:
        for p in participants: p.status = 'idle'
        log_utils.log_message(f"GAME: Session for '{game_key}' has ended.")
async def setup_database():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, handle TEXT UNIQUE, password BLOB, access_level INTEGER DEFAULT 1, cypher_level INTEGER DEFAULT 1, temp_password INTEGER DEFAULT 0)')
        await db.execute('CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY, filename TEXT UNIQUE, description TEXT, uploader_handle TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, filesize INTEGER)')
        await db.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, sender TEXT, recipient TEXT, subject TEXT, body TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, is_read INTEGER DEFAULT 0)')
        await db.commit()
    log_utils.log_message("SYSTEM: Database setup complete.")
def setup_ssh_key():
    if not os.path.exists(SSH_HOST_KEY_FILE):
        log_utils.log_message(f"SECURITY: SSH host key not found. Generating new key...")
        key = asyncssh.generate_private_key('ssh-rsa'); key.write_private_key(SSH_HOST_KEY_FILE)
        log_utils.log_message(f"SECURITY: New SSH host key generated.")
    else: log_utils.log_message(f"SECURITY: Existing SSH host key found.")
login_manager = LoginManager(DB_FILE, PLAYERS)
message_manager = MessageManager(DB_FILE, PLAYERS, find_player_by_name)
server_functions = {'broadcast': broadcast_to_server, 'find_player': find_player_by_name, 'disconnect': disconnect_player}
sysop_manager = SysOpManager(PLAYERS, SERVER_START_TIME, server_functions, DB_FILE)
def log_user_command(player, command_str):
    log_message = f"COMMAND: {player.name} in {ROOMS[player.room_id]['name']} executed: '{command_str}'"
    log_utils.log_message(log_message)

async def handle_client(reader, writer):
    addr = writer.get_extra_info('peername')
    ip_address = addr[0]

    # --- MODIFIED: IP Banning logic now saves to file ---
    if ip_address in BANNED_IPS:
        log_utils.log_message(f"SECURITY: BANNED IP at {ip_address} connection rejected.")
        writer.close(); await writer.wait_closed()
        return

    current_time = time.time()
    if ip_address not in CONNECTION_ATTEMPTS:
        CONNECTION_ATTEMPTS[ip_address] = []
    
    CONNECTION_ATTEMPTS[ip_address].append(current_time)
    
    CONNECTION_ATTEMPTS[ip_address] = [t for t in CONNECTION_ATTEMPTS[ip_address] if current_time - t < TIME_WINDOW_SECONDS]

    if len(CONNECTION_ATTEMPTS[ip_address]) > CONNECTION_LIMIT:
        BANNED_IPS.add(ip_address)
        save_ban(ip_address) # Save the new ban to the file
        log_utils.log_message(f"SECURITY: IP {ip_address} has been PERMANENTLY BANNED for excessive connections.")
        del CONNECTION_ATTEMPTS[ip_address]
        writer.close(); await writer.wait_closed()
        return
    # --- End of Security Logic ---

    uid = str(uuid.uuid4())
    log_utils.log_message(f"CONNECTION: New connection from {ip_address}")
    player = Player(uid, reader, writer, addr)
    try:
        logged_in, user_record = await login_manager.handle_login_and_registration(player)
        if not logged_in: return
        player.name, player.access_level = user_record['handle'], user_record['access_level']
        PLAYERS[uid] = player
        log_utils.log_message(f"USER: {player.name} logged in from {addr[0]}.")
        await broadcast_to_server(f"\n[SERVER] --> {player.name} has entered the Arcade!", exclude_uid=uid)
        current_room = ROOMS[player.room_id]
        await bbs_print(player.writer, f"\n--- {current_room['name']} ---", player.session_speed)
        await bbs_print(player.writer, current_room['desc'], player.session_speed)
        while True:
            if is_writer_closing(player.writer): break
            if player.status != 'idle': await asyncio.sleep(1); continue
            current_room = ROOMS[player.room_id]; exits = ", ".join(current_room['exits'].keys())
            await bbs_print(player.writer, f"\nExits: [{exits}]", player.session_speed)
            command_str = await display_menu_and_get_choice(player)
            if not command_str: continue
            log_user_command(player, command_str)
            parts = command_str.lower().split(); verb = parts[0] if parts else ""
            if verb in ['g', 'go'] and len(parts) > 1:
                direction_map = {'n': 'north', 's': 'south', 'e': 'east', 'w': 'west'}
                direction = direction_map.get(parts[1], parts[1])
                if direction in current_room['exits']:
                    player.room_id = current_room['exits'][direction]; new_room = ROOMS[player.room_id]
                    await bbs_print(player.writer, f"\nYou go {direction}...", player.session_speed)
                    await bbs_print(player.writer, f"\n--- {new_room['name']} ---", player.session_speed)
                    await bbs_print(player.writer, new_room['desc'], player.session_speed)
                else: await bbs_print(player.writer, "You can't go that way.", player.session_speed)
                continue
            elif verb in ['q', 'quit', 'goodbye']: await bbs_print(player.writer, "Thanks for calling!", player.session_speed); break
            elif verb in ['o', 'games']:
                server_context = {
                    'launch_game': launch_game,
                    'find_player': find_player_by_name,
                    'CHALLENGES': CHALLENGES
                }
                await run_games_menu(player, server_context)
            elif verb in ['b', 'bulletins']: await run_bulletin_menu(player)
            elif verb in ['f', 'files']: await run_file_menu(player)
            elif verb in ['m', 'messages']: await message_manager.run_message_menu(player)
            elif verb in ['w', 'who']:
                await bbs_print(player.writer, "\n--- Who's Online ---", player.session_speed)
                for p in PLAYERS.values(): await bbs_print(player.writer, f"- {p.name} ({p.status} in '{ROOMS[p.room_id]['name']}')", player.session_speed)
            elif verb == '.sysop' and player.access_level >= 100: await sysop_manager.run_menu(player)
            elif verb == 'challenge':
                if len(parts) < 2: 
                    await bbs_print(player.writer, "Usage: challenge <game_key> OR challenge <player> to <game_key>", player.session_speed)
                    continue
                if 'to' not in parts:
                    game_key = parts[1]
                    if game_key in GAME_CONFIG:
                        asyncio.create_task(launch_game(game_key, [player]))
                    else:
                        await bbs_print(player.writer, f"Unknown game: {game_key}", player.session_speed)
                    continue
                to_idx = parts.index('to')
                game_key = parts[to_idx + 1]
                player_names = set(parts[1:to_idx])
                if game_key not in GAME_CONFIG: 
                    await bbs_print(player.writer, f"Unknown game: {game_key}", player.session_speed)
                    continue
                game_info = GAME_CONFIG[game_key]
                needed = game_info['players_needed']
                if len(player_names) != needed - 1: 
                    await bbs_print(player.writer, f"This game requires {needed-1} other players.", player.session_speed)
                    continue
                challenged_players = set()
                for name in player_names:
                    p_obj = await find_player_by_name(name)
                    if not p_obj or p_obj == player or p_obj.status != 'idle': 
                        await bbs_print(player.writer, f"Cannot challenge '{name}'.", player.session_speed)
                        challenged_players.clear()
                        break
                    challenged_players.add(p_obj)
                if len(challenged_players) == needed - 1:
                    challenge_id = str(uuid.uuid4())[:6]
                    CHALLENGES[challenge_id] = {"game_key": game_key, "challenger": player, "challenged": {p.uid for p in challenged_players}, "accepted": set()}
                    challenge_msg = f"\n[CHALLENGE] {player.name} has challenged you to '{game_info['name']}'!\n[CHALLENGE] Type 'accept {challenge_id}' to join."
                    for p in challenged_players: await bbs_print(p.writer, challenge_msg, p.session_speed)
                    await bbs_print(player.writer, f"Challenge issued (ID: {challenge_id})...", player.session_speed)
            elif verb == 'accept' and len(parts) > 1:
                challenge_id = parts[1]
                if challenge_id not in CHALLENGES: await bbs_print(player.writer, "Invalid challenge ID.", player.session_speed); continue
                challenge = CHALLENGES[challenge_id]
                if player.uid not in challenge['challenged'] or player.uid in challenge['accepted']: await bbs_print(player.writer, "You cannot accept this challenge.", player.session_speed); continue
                challenge['accepted'].add(player.uid)
                all_involved = [challenge['challenger']] + [PLAYERS[uid] for uid in challenge['challenged'] if uid in PLAYERS]
                accept_msg = f"\n[CHALLENGE] {player.name} has accepted! ({len(challenge['accepted'])}/{len(challenge['challenged'])})"
                for p in all_involved: await bbs_print(p.writer, accept_msg, p.session_speed)
                if challenge['accepted'] == challenge['challenged']:
                    participants = [challenge['challenger']] + [PLAYERS[uid] for uid in challenge['accepted']]
                    asyncio.create_task(launch_game(challenge['game_key'], participants))
                    del CHALLENGES[challenge_id]
            else: await bbs_print(player.writer, "Unknown command.", player.session_speed)
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError, asyncssh.misc.ConnectionLost) as e:
        log_utils.log_message(f"Connection for {player.name} dropped: {type(e).__name__}")
    except Exception as e: log_utils.log_error(f"FATAL ERROR in client handler for {player.name}: {e}")
    finally:
        if uid in PLAYERS:
            del PLAYERS[uid]
            await broadcast_to_server(f"\n[SERVER] --> {player.name} has left the Arcade.", exclude_uid=uid)
            log_utils.log_message(f"USER: {player.name} disconnected.")
        if not is_writer_closing(writer):
            try: writer.close(); await writer.wait_closed()
            except Exception: pass

# --- MODIFIED: main() now loads the ban file on startup ---
async def main():
    if not os.path.exists(FILE_DIR): os.makedirs(FILE_DIR)
    load_bans() # Load permanent bans from file
    setup_ssh_key(); await setup_database()
    log_utils.log_message("--- ATASCII Arcade Server Starting ---")

    servers = []
    ssh_servers = []
    servers.append(await asyncio.start_server(handle_client, '0.0.0.0', TELNET_PORT))
    log_utils.log_message(f"Telnet serving on ('0.0.0.0', {TELNET_PORT})")
    servers.append(await asyncio.start_server(handle_client, '0.0.0.0', FUJINET_PORT))
    log_utils.log_message(f"FujiNet serving on ('0.0.0.0', {FUJINET_PORT})")
    servers.append(await asyncio.start_server(handle_ipc_command, IPC_HOST, IPC_PORT))
    log_utils.log_message(f"IPC serving on ('{IPC_HOST}', {IPC_PORT})")
    ssh_servers.append(await asyncssh.create_server(AtariSSHServer, '', SSH_PORT, server_host_keys=[SSH_HOST_KEY_FILE]))
    log_utils.log_message(f"SSH serving on ('0.0.0.0', {SSH_PORT})")
    ssh_servers.append(await asyncssh.create_server(AtariSSHServer, '', 5555, server_host_keys=[SSH_HOST_KEY_FILE]))
    log_utils.log_message(f"SSH serving on ('0.0.0.0', 5555)")
    ssh_servers.append(await asyncssh.create_server(AtariSSHServer, '', 9999, server_host_keys=[SSH_HOST_KEY_FILE]))
    log_utils.log_message(f"SSH serving on ('0.0.0.0', 9999)")
    if os.path.exists(CERT_FILE) and os.path.exists(KEY_FILE):
        try:
            ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            ssl_context.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)
            telnets_server = await asyncio.start_server(handle_client, '0.0.0.0', TELNETS_PORT, ssl=ssl_context)
            servers.append(telnets_server)
            log_utils.log_message(f"TelnetS serving on ('0.0.0.0', {TELNETS_PORT})")
        except Exception as e:
            log_utils.log_error(f"SECURITY: Failed to start TelnetS server: {e}")
    else:
        log_utils.log_message(f"SECURITY: {CERT_FILE} or {KEY_FILE} not found. TelnetS server not started.")
    try:
        server_tasks = [s.serve_forever() for s in servers]
        ssh_tasks = [s.wait_closed() for s in ssh_servers]
        await asyncio.gather(*server_tasks, *ssh_tasks)
    except asyncio.CancelledError:
        log_utils.log_message("Servers shutting down.")
    finally:
        for server in servers:
            if hasattr(server, 'close'):
                server.close()
        await asyncio.gather(*[s.wait_closed() for s in servers if hasattr(s, 'wait_closed')])
        await asyncio.gather(*[s.wait_closed() for s in ssh_servers])
server_task = None
async def start_server():
    global server_task
    if server_task and not server_task.done():
        print("Server is already running.")
        return
    log_utils.log_message("SERVER CONTROL: Start command issued.")
    print("Starting ATASCII Arcade servers...")
    server_task = asyncio.create_task(main())
async def stop_server():
    global server_task
    if not server_task or server_task.done():
        print("Server is not running.")
        return
    log_utils.log_message("SERVER CONTROL: Stop command issued.")
    print("Stopping ATASCII Arcade servers...")
    server_task.cancel()
    try:
        await server_task
    except asyncio.CancelledError:
        pass
    server_task = None
    print("Servers stopped.")
async def cli():
    try:
        lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lock_socket.bind(('127.0.0.1', LOCK_PORT))
    except OSError:
        print("=" * 60)
        print("!!! WARNING: SERVER IS ALREADY RUNNING !!!")
        print("=" * 60)
        print("\nAnother instance of the server appears to be running.")
        print("Please use the 'stop' command in the other window or")
        print("ensure the old process has been terminated.\n")
        return
    print("--- ATASCII Arcade Server Management Console ---")
    print("Available commands: start, stop, exit")
    while True:
        try:
            command = await asyncio.to_thread(input, "bbs> ")
            command = command.strip().lower()
            if command == "start": await start_server()
            elif command == "stop": await stop_server()
            elif command in ["exit", "quit"]:
                await stop_server()
                print("Exiting management console.")
                break
            else: print(f"Unknown command: '{command}'. Available commands: start, stop, exit")
        except (EOFError, KeyboardInterrupt):
            await stop_server()
            print("\nExiting management console.")
            break
if __name__ == "__main__":
    try:
        asyncio.run(cli())
    except KeyboardInterrupt:
        log_utils.log_message("Management console manually shut down.")