# --- File: utils/sysop_mod.py (With Formatted Password Reset) ---
import time
import aiosqlite
import random
import string
import bcrypt
import os
from . import atascii_mod as utils
from . import log_utils

DB_FILE = "bbs.sqlite"
FILE_DIR = "BBS_FILES"

class SysOpManager:
    """Handles the advanced in-game administrative menu for SysOps."""
    def __init__(self, players_ref, start_time_ref, server_funcs_ref, db_file_ref):
        self.players = players_ref
        self.start_time = start_time_ref
        self.server_functions = server_funcs_ref
        self.db_file = db_file_ref
    
    # --- Main Menu ---
    async def run_menu(self, player):
        """Main menu loop for the SysOp toolkit."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- SYSOP MAIN MENU ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "1. System Status & Online Users", player.session_speed)
            await utils.bbs_print(w, "2. Broadcast & Kick", player.session_speed)
            await utils.bbs_print(w, "3. User Management (Editor)", player.session_speed)
            await utils.bbs_print(w, "4. Message Base Management (Editor)", player.session_speed)
            await utils.bbs_print(w, "5. File Base Management (Editor)", player.session_speed)
            await utils.bbs_print(w, "6. ATASCII Text Editor", player.session_speed)
            await utils.bbs_print(w, "Q. Quit to Main Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp] > ", player.session_speed)).lower()
            
            if choice == '1': await self.show_system_status(player)
            elif choice == '2': await self.run_broadcast_kick_menu(player)
            elif choice == '3': await self.run_user_manager(player)
            elif choice == '4': await self.run_message_manager(player)
            elif choice == '5': await self.run_file_manager(player)
            elif choice == '6': await self.run_text_editor(player)
            elif choice == 'q': break

    # --- System Status & User Lists ---
    async def show_system_status(self, player):
        """Displays the server's uptime and lists current online users."""
        await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
        uptime = int(time.time() - self.start_time)
        h, rem = divmod(uptime, 3600); m, s = divmod(rem, 60)
        await utils.bbs_print(player.writer, f"\n--- System Status ---", player.session_speed)
        await utils.bbs_print(player.writer, f"Uptime: {h}h {m}m {s}s | Online: {len(self.players)} users", player.session_speed)
        
        await utils.bbs_print(player.writer, "\n--- Online Users ---", player.session_speed)
        if not self.players:
            await utils.bbs_print(player.writer, "No users are currently online.", player.session_speed)
        else:
            for p in self.players.values():
                await utils.bbs_print(player.writer, f"- {p.name} (IP: {p.addr[0]}, Lvl: {p.access_level}, Status: {p.status})", player.session_speed)
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

    # --- Broadcast & Kick ---
    async def run_broadcast_kick_menu(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- Broadcast & Kick ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "(B)roadcast Message to All", player.session_speed)
            await utils.bbs_print(w, "(K)ick User Offline", player.session_speed)
            await utils.bbs_print(w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/BK] > ", player.session_speed)).lower()
            if choice == 'b':
                msg = await utils.prompt_for_input(r, w, "Broadcast > ", player.session_speed)
                if msg: await self.server_functions['broadcast'](f"\n[!] SYSOP BROADCAST: {msg} [!]", exclude_uid=player.uid)
            elif choice == 'k':
                name_to_kick = await utils.prompt_for_input(r, w, "Kick handle > ", player.session_speed)
                target = await self.server_functions['find_player'](name_to_kick)
                if not target: await utils.bbs_print(w, "User not found online.", player.session_speed)
                elif target == player: await utils.bbs_print(w, "You can't kick yourself.", player.session_speed)
                elif target.access_level >= player.access_level: await utils.bbs_print(w, "Access denied.", player.session_speed)
                else:
                    await utils.bbs_print(target.writer, "\nYou have been kicked from the system by a SysOp.", target.session_speed)
                    await self.server_functions['disconnect'](target)
                    await utils.bbs_print(w, f"User '{name_to_kick}' kicked.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'q': break

    # --- User Management ---
    async def run_user_manager(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- User Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "(L)ist All Users", player.session_speed)
            await utils.bbs_print(w, "(E)dit Access Level", player.session_speed)
            await utils.bbs_print(w, "(R)eset Password", player.session_speed)
            await utils.bbs_print(w, "(D)elete User", player.session_speed)
            await utils.bbs_print(w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Users] > ", player.session_speed)).lower()
            if choice == 'l':
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT id, handle, access_level FROM users ORDER BY id") as c: users = await c.fetchall()
                await utils.bbs_print(w, "ID | Handle          | Level", player.session_speed)
                for u in users: await utils.bbs_print(w, f"{u[0]:<2} | {u[1]:<15} | {u[2]}", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'e':
                handle = await utils.prompt_for_input(r, w, "Handle to edit: ", player.session_speed)
                level_str = await utils.prompt_for_input(r, w, "New access level: ", player.session_speed)
                try:
                    new_level = int(level_str)
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("UPDATE users SET access_level=? WHERE handle=?", (new_level, handle)); await db.commit()
                    await utils.bbs_print(w, "Access level updated.", player.session_speed)
                except ValueError: await utils.bbs_print(w, "Invalid level.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'r':
                handle = await utils.prompt_for_input(r, w, "Handle to reset password for: ", player.session_speed)
                temp_pass = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
                hashed_pw = bcrypt.hashpw(temp_pass.encode('utf-8'), bcrypt.gensalt())
                async with aiosqlite.connect(self.db_file) as db:
                    await db.execute("UPDATE users SET password=?, temp_password=1 WHERE handle=?", (hashed_pw, handle)); await db.commit()
                
                # --- MODIFIED: The password is now printed on its own line for easy copy/paste ---
                await utils.bbs_print(w, f"\nPassword for '{handle}' has been reset.", player.session_speed)
                await utils.bbs_print(w, "The new temporary password is:", player.session_speed)
                await utils.bbs_print(w, f"{temp_pass}", player.session_speed)
                
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'd':
                handle = await utils.prompt_for_input(r, w, "Handle to DELETE: ", player.session_speed)
                confirm = await utils.prompt_for_input(r, w, f"Type '{handle}' again to confirm deletion: ", player.session_speed)
                if handle and handle == confirm:
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("DELETE FROM users WHERE handle=?", (handle,)); await db.commit()
                    await utils.bbs_print(w, "User deleted.", player.session_speed)
                else: await utils.bbs_print(w, "Confirmation failed.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'q': break
            
    # --- Message Management ---
    async def run_message_manager(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- Message Base Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "(L)ist Recent Messages", player.session_speed)
            await utils.bbs_print(w, "(R)ead Message by ID", player.session_speed)
            await utils.bbs_print(w, "(S)earch Messages", player.session_speed)
            await utils.bbs_print(w, "(D)elete Message by ID", player.session_speed)
            await utils.bbs_print(w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Msgs] > ", player.session_speed)).lower()
            if choice == 'l':
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT id, sender, recipient, subject FROM messages ORDER BY timestamp DESC LIMIT 20") as c: msgs = await c.fetchall()
                for msg in msgs: await utils.bbs_print(w, f"ID {msg[0]}: {msg[1]} -> {msg[2]} | {msg[3]}", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'r':
                msg_id = await utils.prompt_for_input(r, w, "Message ID to read: ", player.session_speed)
                async with aiosqlite.connect(self.db_file) as db:
                    db.row_factory = aiosqlite.Row
                    async with db.execute("SELECT * FROM messages WHERE id=?", (msg_id,)) as c: full_msg = await c.fetchone()
                if full_msg:
                    await utils.bbs_print(w, f"From: {full_msg['sender']} To: {full_msg['recipient']}", player.session_speed)
                    await utils.bbs_print(w, f"Subj: {full_msg['subject']}\n{'='*20}", player.session_speed)
                    for line in full_msg['body'].splitlines(): await utils.bbs_print(w, line, player.session_speed)
                else: await utils.bbs_print(w, "Message not found.", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 's':
                term = await utils.prompt_for_input(r, w, "Search term: ", player.session_speed)
                async with aiosqlite.connect(self.db_file) as db:
                    query = "SELECT id, sender, recipient, subject FROM messages WHERE sender LIKE ? OR recipient LIKE ? OR subject LIKE ? OR body LIKE ?"
                    params = (f"%{term}%", f"%{term}%", f"%{term}%", f"%{term}%")
                    async with db.execute(query, params) as c: results = await c.fetchall()
                await utils.bbs_print(w, f"Found {len(results)} results:", player.session_speed)
                for msg in results: await utils.bbs_print(w, f"ID {msg[0]}: {msg[1]} -> {msg[2]} | {msg[3]}", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'd':
                msg_id = await utils.prompt_for_input(r, w, "Message ID to DELETE: ", player.session_speed)
                confirm = await utils.prompt_for_input(r, w, "Type 'delete' to confirm: ", player.session_speed)
                if confirm.lower() == 'delete':
                    async with aiosqlite.connect(self.db_file) as db:
                        await db.execute("DELETE FROM messages WHERE id=?", (msg_id,)); await db.commit()
                    await utils.bbs_print(w, "Message deleted.", player.session_speed)
                else: await utils.bbs_print(w, "Deletion cancelled.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'q': break
    
    # --- File Management ---
    async def run_file_manager(self, player):
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- File Base Management ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "(L)ist All Files", player.session_speed)
            await utils.bbs_print(w, "(E)dit Description", player.session_speed)
            await utils.bbs_print(w, "(R)ename File", player.session_speed)
            await utils.bbs_print(w, "(D)elete File", player.session_speed)
            await utils.bbs_print(w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Files] > ", player.session_speed)).lower()

            if choice == 'l':
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT id, filename, uploader_handle, description FROM files ORDER BY id") as c: files = await c.fetchall()
                for f in files: await utils.bbs_print(w, f"ID {f[0]}: '{f[1]}' by {f[2]} - {f[3]}", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)
            elif choice == 'e':
                file_id = await utils.prompt_for_input(r, w, "File ID to edit: ", player.session_speed)
                new_desc = await utils.prompt_for_input(r, w, "New description: ", player.session_speed)
                async with aiosqlite.connect(self.db_file) as db:
                    await db.execute("UPDATE files SET description=? WHERE id=?", (new_desc, file_id)); await db.commit()
                await utils.bbs_print(w, "Description updated.", player.session_speed); await utils.wait(1.5)
            elif choice == 'r':
                file_id = await utils.prompt_for_input(r, w, "File ID to rename: ", player.session_speed)
                new_name = await utils.prompt_for_input(r, w, "New filename: ", player.session_speed)
                async with aiosqlite.connect(self.db_file) as db:
                    async with db.execute("SELECT filename FROM files WHERE id=?", (file_id,)) as c: res = await c.fetchone()
                if res:
                    old_path = os.path.join(FILE_DIR, res[0]); new_path = os.path.join(FILE_DIR, new_name)
                    try:
                        os.rename(old_path, new_path)
                        async with aiosqlite.connect(self.db_file) as db:
                            await db.execute("UPDATE files SET filename=? WHERE id=?", (new_name, file_id)); await db.commit()
                        await utils.bbs_print(w, "File renamed successfully.", player.session_speed)
                    except OSError as e: await utils.bbs_print(w, f"OS Error: {e}", player.session_speed)
                else: await utils.bbs_print(w, "File ID not found.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'd':
                file_id = await utils.prompt_for_input(r, w, "File ID to DELETE: ", player.session_speed)
                confirm = await utils.prompt_for_input(r, w, "Type 'delete' to confirm: ", player.session_speed)
                if confirm.lower() == 'delete':
                    async with aiosqlite.connect(self.db_file) as db:
                        async with db.execute("SELECT filename FROM files WHERE id=?", (file_id,)) as c: res = await c.fetchone()
                    if res:
                        try: os.remove(os.path.join(FILE_DIR, res[0]))
                        except FileNotFoundError: await utils.bbs_print(w, "File not on disk, deleting DB entry.", player.session_speed)
                        async with aiosqlite.connect(self.db_file) as db:
                             await db.execute("DELETE FROM files WHERE id=?", (file_id,)); await db.commit()
                        await utils.bbs_print(w, "File deleted.", player.session_speed)
                    else: await utils.bbs_print(w, "File ID not found.", player.session_speed)
                else: await utils.bbs_print(w, "Deletion cancelled.", player.session_speed)
                await utils.wait(1.5)
            elif choice == 'q': break
    
    # --- ATASCII Text Editor ---
    async def run_text_editor(self, player):
        """Provides a simple line-based text editor for SysOps."""
        w, r = player.writer, player.reader
        while True:
            await utils.bbs_print(w, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(w, "--- ATASCII Text Editor ---", player.session_speed, inverse=True)
            await utils.bbs_print(w, "(E)dit / Create File", player.session_speed)
            await utils.bbs_print(w, "(L)ist Files", player.session_speed)
            await utils.bbs_print(w, "(V)iew File", player.session_speed)
            await utils.bbs_print(w, "(Q)uit to SysOp Menu", player.session_speed)
            choice = (await utils.prompt_for_input(r, w, "[SysOp/Editor] > ", player.session_speed)).lower()

            if choice == 'l':
                await utils.bbs_print(w, f"\n--- Files in {FILE_DIR} ---", player.session_speed)
                try:
                    files = [f for f in os.listdir(FILE_DIR) if os.path.isfile(os.path.join(FILE_DIR, f))]
                    if not files:
                        await utils.bbs_print(w, "No files found.", player.session_speed)
                    else:
                        for filename in sorted(files):
                            await utils.bbs_print(w, f"- {filename}", player.session_speed)
                except FileNotFoundError:
                    await utils.bbs_print(w, f"Directory '{FILE_DIR}' not found.", player.session_speed)
                await utils.prompt_for_enter(r, w, player.session_speed)

            elif choice == 'v':
                filename = await utils.prompt_for_input(r, w, "Filename to view: ", player.session_speed)
                filepath = os.path.join(FILE_DIR, filename)
                if not os.path.exists(filepath):
                    await utils.bbs_print(w, "File not found.", player.session_speed)
                else:
                    await utils.bbs_print(w, f"\n--- Contents of {filename} ---", player.session_speed, inverse=True)
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            await utils.bbs_print(w, line.strip('\n\r'), player.session_speed)
                    await utils.bbs_print(w, "--- End of File ---", player.session_speed, inverse=True)
                await utils.prompt_for_enter(r, w, player.session_speed)

            elif choice == 'e':
                filename = await utils.prompt_for_input(r, w, "Filename to edit: ", player.session_speed)
                await self._edit_file_loop(player, filename)

            elif choice == 'q':
                break

    async def _edit_file_loop(self, player, filename):
        """The actual line-editor loop."""
        w, r = player.writer, player.reader
        filepath = os.path.join(FILE_DIR, filename)
        lines = []
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = [line.strip('\n\r') for line in f.readlines()]
                await utils.bbs_print(w, f"Loaded {len(lines)} lines from '{filename}'.", player.session_speed)
            except Exception as e:
                await utils.bbs_print(w, f"Error loading file: {e}", player.session_speed)
                await utils.wait(2)
                return

        await utils.bbs_print(w, "\n--- Starting Editor ---", player.session_speed)
        await utils.bbs_print(w, "Enter text line by line. Type '/s' to save or '/q' to quit.", player.session_speed)
        
        line_num = len(lines)
        while True:
            line_num += 1
            prompt = f"{line_num:03d}> "
            line = await utils.prompt_for_input(r, w, prompt, player.session_speed)

            if line.lower() == '/s':
                try:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        for l in lines:
                            f.write(l + '\n')
                    await utils.bbs_print(w, f"File '{filename}' saved successfully.", player.session_speed)
                except Exception as e:
                    await utils.bbs_print(w, f"Error saving file: {e}", player.session_speed)
                await utils.wait(1.5)
                break 
            
            elif line.lower() == '/q':
                await utils.bbs_print(w, "Quitting without saving.", player.session_speed)
                await utils.wait(1.5)
                break
            
            else:
                lines.append(line)