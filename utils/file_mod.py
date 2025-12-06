# --- File: utils/file_mod.py ---
import aiosqlite
import base64
import os

from . import atascii_mod as utils
from . import log_utils

DB_FILE = "bbs.sqlite"
FILE_DIR = "BBS_FILES"

async def _ensure_db_setup():
    """Ensures the 'files' table exists in the database."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY, filename TEXT UNIQUE, description TEXT,
                uploader_handle TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, filesize INTEGER
            )''')
        await db.commit()

async def run_file_menu(player):
    """Main menu loop for the file transfer section."""
    await _ensure_db_setup() # Ensure the table exists before proceeding
    while True:
        await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(player.writer, "--- File Transfers ---", player.session_speed, inverse=True)
        await utils.bbs_print(player.writer, "(L)ist Files", player.session_speed)
        await utils.bbs_print(player.writer, "(U)pload File", player.session_speed)
        await utils.bbs_print(player.writer, "(D)ownload File", player.session_speed)
        await utils.bbs_print(player.writer, "(Q)uit to Main Arcade", player.session_speed)
        
        choice = await utils.prompt_for_input(player.reader, player.writer, "\nYour choice: ", player.session_speed)
        if not choice or choice.lower() == 'q':
            break
            
        choice = choice.lower()
        if choice == 'l':
            await list_files(player)
        elif choice == 'u':
            await upload_file(player)
        elif choice == 'd':
            await download_file(player)

async def list_files(player):
    """Displays a list of available files from the database."""
    await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
    await utils.bbs_print(player.writer, "--- Available Files ---", player.session_speed, inverse=True)
    async with aiosqlite.connect(DB_FILE) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM files ORDER BY id") as cursor:
            files = await cursor.fetchall()
            
    if not files:
        await utils.bbs_print(player.writer, "No files have been uploaded yet.", player.session_speed)
    else:
        await utils.bbs_print(player.writer, "ID | Filename         | Uploader   | Size (bytes) | Description", player.session_speed)
        await utils.bbs_print(player.writer, "-" * 70, player.session_speed)
        for f in files:
            # Truncate long fields to prevent line wrapping
            filename = (f['filename'][:14] + '..') if len(f['filename']) > 16 else f['filename']
            uploader = (f['uploader_handle'][:8] + '..') if len(f['uploader_handle']) > 10 else f['uploader_handle']
            desc = (f['description'][:25] + '..') if len(f['description']) > 27 else f['description']
            await utils.bbs_print(player.writer, f"{f['id']:<2} | {filename:<16} | {uploader:<10} | {f['filesize']:<12} | {desc}", player.session_speed)
            
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

async def upload_file(player):
    """Handles the Base64 upload process."""
    filename = await utils.prompt_for_input(player.reader, player.writer, "Filename (e.g., image.jpg): ", player.session_speed)
    if not filename or ' ' in filename:
        await utils.bbs_print(player.writer, "Invalid filename.", player.session_speed)
        await utils.wait(1.5)
        return
    
    desc = await utils.prompt_for_input(player.reader, player.writer, "Brief description: ", player.session_speed)
    await utils.bbs_print(player.writer, "Please paste the Base64 encoded content now.", player.session_speed)
    await utils.bbs_print(player.writer, "Type '/end' on a new line when finished.", player.session_speed)
    
    base64_data = ""
    while True:
        line = await utils.prompt_for_input(player.reader, player.writer, "", player.session_speed)
        if line.strip().lower() == '/end':
            break
        base64_data += line.strip()
        
    try:
        decoded_data = base64.b64decode(base64_data)
        filepath = os.path.join(FILE_DIR, filename)
        
        with open(filepath, "wb") as f:
            f.write(decoded_data)
            
        filesize = os.path.getsize(filepath)
        
        async with aiosqlite.connect(DB_FILE) as db:
            await db.execute("INSERT INTO files (filename, description, uploader_handle, filesize) VALUES (?, ?, ?, ?)",
                             (filename, desc, player.name, filesize))
            await db.commit()
            
        await utils.bbs_print(player.writer, "\nUpload successful!", player.session_speed)
        log_utils.log_message(f"FILES: {player.name} uploaded '{filename}' ({filesize} bytes)")
    except Exception as e:
        await utils.bbs_print(player.writer, f"\nAn error occurred: {e}", player.session_speed)
        log_utils.log_error(f"FILES: Upload failed for {player.name}. Reason: {e}")
        
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)

async def download_file(player):
    """Handles the Base64 download process."""
    file_id_str = await utils.prompt_for_input(player.reader, player.writer, "Enter the ID of the file to download: ", player.session_speed)
    if not file_id_str.isdigit():
        await utils.bbs_print(player.writer, "Invalid ID.", player.session_speed)
        await utils.wait(1.5)
        return
    
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT filename FROM files WHERE id=?", (int(file_id_str),)) as cursor:
            result = await cursor.fetchone()
            
    if not result:
        await utils.bbs_print(player.writer, "File ID not found.", player.session_speed)
        await utils.wait(1.5)
        return
        
    filename = result[0]
    filepath = os.path.join(FILE_DIR, filename)
    
    if not os.path.exists(filepath):
        await utils.bbs_print(player.writer, "Error: File is missing from server storage.", player.session_speed)
        await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)
        return
        
    await utils.bbs_print(player.writer, f"\nPreparing '{filename}' for Base64 transfer...", player.session_speed)
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed, prompt="Press [Enter] to begin transfer...")
    
    with open(filepath, "rb") as f:
        encoded_data = base64.b64encode(f.read())
    
    await utils.bbs_print(player.writer, "\n--- BASE64 START ---", player.session_speed)
    # Send the data in manageable chunks to avoid overwhelming the connection
    chunk_size = 76
    for i in range(0, len(encoded_data), chunk_size):
        await utils.bbs_print(player.writer, encoded_data[i:i+chunk_size].decode('ascii'), player.session_speed)
    await utils.bbs_print(player.writer, "--- BASE64 END ---", player.session_speed)
    
    log_utils.log_message(f"FILES: {player.name} downloaded '{filename}'")
    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed, prompt="Download complete. Press [Enter] to return...")