# --- File: utils/message_mod.py ---
import aiosqlite
from . import atascii_mod as utils
from . import log_utils

class MessageManager:
    """Handles all private user-to-user messaging functionality."""
    def __init__(self, db_file, players_dict, find_player_func):
        self.db_file = db_file
        self.players = players_dict
        self.find_player = find_player_func

    async def _ensure_db_setup(self):
        """Ensures the 'messages' table exists in the database."""
        async with aiosqlite.connect(self.db_file) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, sender TEXT, recipient TEXT, subject TEXT,
                    body TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, is_read INTEGER DEFAULT 0
                )''')
            await db.commit()

    async def run_message_menu(self, player):
        """Main menu loop for the private message system."""
        await self._ensure_db_setup()
        while True:
            unread_count = await self._get_unread_count(player.name)
            await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(player.writer, "--- ATASCII Mail ---", player.session_speed, inverse=True)
            await utils.bbs_print(player.writer, f"You have {unread_count} unread messages.", player.session_speed)
            await utils.bbs_print(player.writer, "", player.session_speed)
            await utils.bbs_print(player.writer, "(R)ead Messages", player.session_speed)
            await utils.bbs_print(player.writer, "(S)end Message", player.session_speed)
            await utils.bbs_print(player.writer, "(Q)uit to Main Arcade", player.session_speed)
            
            choice = await utils.prompt_for_input(player.reader, player.writer, "\nYour choice: ", player.session_speed)
            if not choice: continue

            choice = choice.lower()
            if choice == 'r':
                await self._run_read_menu(player)
            elif choice == 's':
                await self._run_send_menu(player)
            elif choice == 'q':
                break

    async def _get_unread_count(self, recipient_name):
        """Counts the number of unread messages for a specific user."""
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT COUNT(*) FROM messages WHERE recipient=? AND is_read=0", (recipient_name,)) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else 0

    async def _run_read_menu(self, player):
        """Displays a user's messages and allows them to read one."""
        # Fetch all messages for the player initially
        async with aiosqlite.connect(self.db_file) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT id, sender, subject, timestamp, is_read FROM messages WHERE recipient=? ORDER BY timestamp DESC", (player.name,)) as cursor:
                messages = await cursor.fetchall()

        if not messages:
            await utils.bbs_print(player.writer, "\nYou have no messages.", player.session_speed)
            await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)
            return

        while True:
            await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
            await utils.bbs_print(player.writer, "--- Your Messages ---", player.session_speed, inverse=True)
            for i, msg in enumerate(messages, 1):
                status = " " if msg['is_read'] else "*" # Mark unread messages with an asterisk
                await utils.bbs_print(player.writer, f"{status} {i}. From: {msg['sender']:<15} Subj: {msg['subject']}", player.session_speed)
            
            choice = await utils.prompt_for_input(player.reader, player.writer, "\nEnter message # to read, or (Q)uit: ", player.session_speed)
            if not choice or choice.lower() == 'q':
                break
            
            if choice.isdigit() and 1 <= int(choice) <= len(messages):
                msg_id_to_read = messages[int(choice) - 1]['id']
                
                # Mark as read and fetch the full content in one transaction
                async with aiosqlite.connect(self.db_file) as db_read:
                    db_read.row_factory = aiosqlite.Row
                    async with db_read.execute("SELECT * FROM messages WHERE id=?", (msg_id_to_read,)) as cursor_read:
                        full_msg = await cursor_read.fetchone()
                    await db_read.execute("UPDATE messages SET is_read=1 WHERE id=?", (msg_id_to_read,))
                    await db_read.commit()

                # Display the full message
                await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
                await utils.bbs_print(player.writer, f"From:    {full_msg['sender']}", player.session_speed)
                await utils.bbs_print(player.writer, f"Subject: {full_msg['subject']}", player.session_speed)
                await utils.bbs_print(player.writer, f"Sent:    {full_msg['timestamp']}", player.session_speed)
                await utils.bbs_print(player.writer, "-" * 40, player.session_speed)
                for line in full_msg['body'].splitlines():
                    await utils.bbs_print(player.writer, line, player.session_speed)
                
                await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

                # Refresh message list to show updated read status
                async with aiosqlite.connect(self.db_file) as db:
                    db.row_factory = aiosqlite.Row
                    async with db.execute("SELECT id, sender, subject, timestamp, is_read FROM messages WHERE recipient=? ORDER BY timestamp DESC", (player.name,)) as cursor:
                        messages = await cursor.fetchall()


    async def _run_send_menu(self, player):
        """Guides the user through sending a message."""
        recipient_name = await utils.prompt_for_input(player.reader, player.writer, "To (handle): ", player.session_speed)
        if not recipient_name: return

        # Check if recipient exists before proceeding
        async with aiosqlite.connect(self.db_file) as db:
            async with db.execute("SELECT handle FROM users WHERE handle=?", (recipient_name,)) as cursor:
                if not await cursor.fetchone():
                    await utils.bbs_print(player.writer, "No user with that handle exists.", player.session_speed)
                    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed); return

        subject = await utils.prompt_for_input(player.reader, player.writer, "Subject: ", player.session_speed)
        await utils.bbs_print(player.writer, "Enter message body. Type /s on a new line to send.", player.session_speed)
        
        body_lines = []
        while True:
            line = await utils.prompt_for_input(player.reader, player.writer, "> ", player.session_speed)
            if line.strip().lower() == '/s':
                break
            body_lines.append(line)
        body = "\n".join(body_lines)

        async with aiosqlite.connect(self.db_file) as db:
            await db.execute("INSERT INTO messages (sender, recipient, subject, body) VALUES (?, ?, ?, ?)",
                             (player.name, recipient_name, subject, body))
            await db.commit()
        
        await utils.bbs_print(player.writer, "Message sent!", player.session_speed)
        log_utils.log_message(f"MESSAGE: {player.name} sent a message to {recipient_name}")
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)