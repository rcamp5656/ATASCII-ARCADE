# Filename: bbs_simulator_toggle.py
# Path:     (Project Root)/
# Author:   [Your Name]
# Date:     2025-09-12
#
# Description: A Python script to simulate a classic BBS. The 'S' key
#              toggles the entire system's output speed between
#              normal and a simulated 300 baud.

import time
import sys

# --- Constants and Configuration ---
BAUD_RATE = 300
BITS_PER_CHAR = 10
CHAR_DELAY = 1.0 / (BAUD_RATE / BITS_PER_CHAR)

# --- Core Printing Function ---

def bbs_print(text, is_baud_mode, end='\n'):
    """
    A custom print function that can simulate 300 baud speed.
    Checks the is_baud_mode flag to determine print speed.
    """
    if is_baud_mode:
        for char in str(text):
            print(char, end='', flush=True)
            time.sleep(CHAR_DELAY)
        print(end=end, flush=True)
    else:
        print(text, end=end, flush=True)

# --- Sub-Menus ---

def message_menu(user_name, is_baud_mode):
    """Handles the message base sub-menu, respecting the baud mode."""
    while True:
        bbs_print("\n--- Message Base ---", is_baud_mode)
        bbs_print("R) Read Messages", is_baud_mode)
        bbs_print("P) Post a New Message", is_baud_mode)
        bbs_print("Q) Quit to Main Menu", is_baud_mode)
        bbs_print("--------------------", is_baud_mode)
        
        bbs_print("Message Base> ", is_baud_mode, end='')
        choice = input().upper()

        if choice == 'R':
            bbs_print("\n--> No new messages for you.", is_baud_mode)
        elif choice == 'P':
            bbs_print("\n--> Access denied.", is_baud_mode)
        elif choice == 'Q':
            bbs_print("\n--> Returning to Main Menu...", is_baud_mode)
            return
        else:
            bbs_print(f"\n--> Unknown command '{choice}'.", is_baud_mode)

def bulletin_menu(is_baud_mode):
    """Handles the bulletin board sub-menu, respecting the baud mode."""
    while True:
        bbs_print("\n--- System Bulletins ---", is_baud_mode)
        bbs_print("1) Welcome to the System!", is_baud_mode)
        bbs_print("2) System Rules", is_baud_mode)
        bbs_print("Q) Quit to Main Menu", is_baud_mode)
        bbs_print("------------------------", is_baud_mode)

        bbs_print("Bulletin Menu> ", is_baud_mode, end='')
        choice = input().upper()
        
        if choice == '1':
            bbs_print("\n--> Bulletin 1: Welcome! We are glad you called.", is_baud_mode)
        elif choice == '2':
            bbs_print("\n--> Bulletin 2: RULE #1 - Have fun.", is_baud_mode)
        elif choice == 'Q':
            bbs_print("\n--> Returning to Main Menu...", is_baud_mode)
            return
        else:
            bbs_print(f"\n--> Unknown command '{choice}'.", is_baud_mode)

# --- Main Program Logic ---

def main_system():
    """Contains the main logic and the primary user interface loop."""
    # NEW: State variable to track if the slow baud mode is on or off
    is_baud_mode = False
    
    bbs_print("Please enter your name: ", is_baud_mode, end='')
    user_name = input()
    bbs_print(f"\nWelcome to the system, {user_name}!", is_baud_mode)
    
    location = [0, 0]

    while True:
        bbs_print("\n--- Main Menu ---", is_baud_mode)
        bbs_print("M) Message Base       B) Bulletins", is_baud_mode)
        bbs_print("F) File Selection     S) Speed Toggle (300 Baud)", is_baud_mode)
        bbs_print("G) Goodbye (Log off)", is_baud_mode)
        bbs_print("\n--- Navigation ---", is_baud_mode)
        bbs_print("N) North  W) West  E) East  S) South", is_baud_mode)
        bbs_print("-----------------", is_baud_mode)

        bbs_print("Your choice: ", is_baud_mode, end='')
        command = input().upper()

        if command == 'M':
            message_menu(user_name, is_baud_mode)
        elif command == 'B':
            bulletin_menu(is_baud_mode)
        elif command == 'F':
            bbs_print("\n--> File Section is currently under construction.", is_baud_mode)
        
        # NEW: 'S' command is now a toggle
        elif command == 'S':
            is_baud_mode = not is_baud_mode  # Flip the boolean value
            if is_baud_mode:
                bbs_print("\n--> 300 Baud Simulation: ACTIVATED", is_baud_mode)
            else:
                bbs_print("\n--> Normal Speed: RESTORED", is_baud_mode)
        
        elif command == 'N':
            location[1] += 1
            bbs_print(f"\n--> You walk North. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'S':
            location[1] -= 1
            bbs_print(f"\n--> You walk South. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'E':
            location[0] += 1
            bbs_print(f"\n--> You walk East. Coords: ({location[0]}, {location[1]}).", is_baud_mode)
        elif command == 'W':
            location[0] -= 1
            bbs_print(f"\n--> You walk West. Coords: ({location[0]}, {location[1]}).", is_baud_mode)

        elif command == 'G':
            bbs_print("\nAre you sure you want to log off? (yes/no): ", is_baud_mode, end='')
            confirm_choice = input().lower()
            if confirm_choice.startswith('y'):
                bbs_print(f"\nThanks for calling the system, {user_name}!", is_baud_mode)
                bbs_print("Call back again.", is_baud_mode)
                break
            else:
                bbs_print("\nReturning to the main menu.", is_baud_mode)
        
        else:
            bbs_print(f"\n--> Invalid command '{command}'.", is_baud_mode)

if __name__ == "__main__":
    main_system()