# --- File: utils/login_mod.py (Corrected __init__) ---
import aiosqlite
import bcrypt
import random
import string
from . import atascii_mod as utils
from . import log_utils

# --- New: prompt_for_password function from the main file, as it was not defined in this module ---
async def prompt_for_password(reader, writer, prompt):
    if not writer or utils.is_writer_closing(writer):
        return ""
    try:
        # ATASCII character for black square is decimal 128
        ATASCII_BLACK_SQUARE = 128
        
        prompt_bytes = bytearray(utils.CHAR_TO_ATASCII.get(c, ord(c)) for c in prompt)
        writer.write(prompt_bytes); await writer.drain()
        input_bytes = bytearray()
        while True:
            char_byte = await reader.read(1)
            if not char_byte: return ""
            char_code = char_byte[0]
            if char_code == utils.ATASCII_EOL or char_code == utils.CARRIAGE_RETURN: break
            elif char_code in (utils.BACKSPACE, 8, 127):
                if input_bytes:
                    input_bytes.pop()
                    writer.write(bytes([utils.BACKSPACE, ord(' '), utils.BACKSPACE])); await writer.drain()
            else:
                input_bytes.append(char_code)
                # Print a black square for each character
                writer.write(bytes([ATASCII_BLACK_SQUARE])); await writer.drain()
        writer.write(bytes([utils.ATASCII_EOL])); await writer.drain()
        return input_bytes.decode('ascii', 'replace').strip()
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        return ""

class LoginManager:
    # The __init__ function now correctly accepts the 'players_ref' argument.
    def __init__(self, db_file, players_ref):
        self.db_file = db_file
        self.players = players_ref

    async def handle_login_and_registration(self, player):
        # --- CORRECTED: Removed 'justify' from bbs_print() calls ---
        await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
        await self._ensure_db_setup()
        await utils.bbs_print(player.writer, "Welcome to the ATASCII Arcade!", player.session_speed)
        while True:
            handle = await utils.prompt_for_input(player.reader, player.writer, "Enter your handle (or 'new'): ", player.session_speed)
            if not handle: return False, None
            if handle.lower() == 'new':
                await self._register_new_user(player)
                await utils.bbs_print(player.writer, "\nPlease reconnect to log in with your temporary password.", player.session_speed)
                return False, None
            user_record = await self._get_user_record(handle)
            if user_record:
                password = await prompt_for_password(player.reader, player.writer, "Password: ")
                if self._check_password(password, user_record['password']):
                    is_duplicate = False
                    logging_in_user_access_level = user_record['access_level']
                    for p in self.players.values():
                        if p.name.lower() == handle.lower():
                            await utils.bbs_print(player.writer, "\nThat user is already logged in.", player.session_speed)
                            is_duplicate = True
                            break
                        if logging_in_user_access_level < 100 and p.addr[0] == player.addr[0]:
                            await utils.bbs_print(player.writer, "\nThere is already a session from your IP address.", player.session_speed)
                            is_duplicate = True
                            break
                    if is_duplicate:
                        await utils.wait(2)
                        continue
                    if user_record['temp_password'] == 1: await self._force_password_change(player, handle)
                    return True, await self._get_user_record(handle)
                else:
                    await utils.bbs_print(player.writer, "Incorrect password.", player.session_speed)
            else:
                await utils.bbs_print(player.writer, "User not found.", player.session_speed)

    async def _get_user_record(self, handle):
        async with aiosqlite.connect(self.db_file) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM users WHERE handle=?", (handle,)) as cursor: return await cursor.fetchone()

    def _check_password(self, password, stored_hash):
        try: return bcrypt.checkpw(password.encode('utf-8'), stored_hash)
        except (ValueError, TypeError): return False

    async def _ensure_db_setup(self):
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, handle TEXT UNIQUE, password BLOB, access_level INTEGER DEFAULT 1, cypher_level INTEGER DEFAULT 1, temp_password INTEGER DEFAULT 0)')
            async with db.execute("SELECT handle FROM users WHERE handle='admin'") as cursor:
                if not await cursor.fetchone():
                    hashed_pw = bcrypt.hashpw(b"atari", bcrypt.gensalt())
                    await db.execute("INSERT INTO users (handle, password, access_level, temp_password) VALUES (?, ?, ?, 0)", ('admin', hashed_pw, 100))
            await db.commit()

    async def _register_new_user(self, player):
        handle = await utils.prompt_for_input(player.reader, player.writer, "Choose a handle (3-15 chars, no spaces): ", player.session_speed)
        if not (3 <= len(handle) <= 15) or ' ' in handle:
            await utils.bbs_print(player.writer, "Handle is invalid.", player.session_speed); return
        if await self._get_user_record(handle):
            await utils.bbs_print(player.writer, "That handle is already taken.", player.session_speed); return
        temp_pass = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        hashed_pw = bcrypt.hashpw(temp_pass.encode('utf-8'), bcrypt.gensalt())
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("INSERT INTO users (handle, password, temp_password) VALUES (?, ?, 1)", (handle, hashed_pw)); await db.commit()
        await utils.bbs_print(player.writer, f"Registration successful! Your temporary password is: {temp_pass}", player.session_speed)
        log_utils.log_message(f"SYSTEM: New user '{handle}' registered.")
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

    async def _force_password_change(self, player, handle):
        await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(player.writer, "--- Password Change Required ---", player.session_speed)
        while True:
            new_pw = await prompt_for_password(player.reader, player.writer, "Enter new password: ")
            if len(new_pw) < 4:
                await utils.bbs_print(player.writer, "Password must be at least 4 characters.", player.session_speed); continue
            confirm_pw = await prompt_for_password(player.reader, player.writer, "Confirm new password: ")
            if new_pw != confirm_pw:
                await utils.bbs_print(player.writer, "Passwords do not match.", player.session_speed); continue
            hashed_pw = bcrypt.hashpw(new_pw.encode('utf-8'), bcrypt.gensalt())
            async with aiosqlite.connect(self.db_file) as db:
                await db.execute("UPDATE users SET password = ?, temp_password = 0 WHERE handle = ?", (hashed_pw, handle)); await db.commit()
            await utils.bbs_print(player.writer, "Password changed successfully!", player.session_speed)
            await utils.wait(2)
            break