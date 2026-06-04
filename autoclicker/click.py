#!/usr/bin/env python3
"""
Autoclicker local pour jeu clicker / idle.

Dependances :
    pip install pyautogui pynput

Fonctionnement :
    - F6  : demarre / arrete le clic automatique (toggle)
    - F8  : quitte le programme
    - Securite : remonter la souris dans le coin haut-gauche de l'ecran
      declenche le fail-safe de pyautogui et coupe tout.

Tout est configurable dans la section CONFIG ci-dessous.
"""

import time
import threading

import pyautogui
from pynput import keyboard

# ----------------------- CONFIG -----------------------
INTERVAL = 0.10          # secondes entre deux clics (0.10 = 10 clics/s)
BUTTON = "left"          # "left", "right" ou "middle"
CLICKS_PER_ACTION = 1    # nombre de clics par action (1 = simple, 2 = double)

# Position du clic :
#   None              -> clique a la position actuelle de la souris
#   (x, y)            -> clique a une position fixe a l'ecran, ex: (640, 480)
CLICK_POSITION = None

# Limite de clics (None = illimite tant que c'est active)
MAX_CLICKS = None

TOGGLE_KEY = keyboard.Key.f6
QUIT_KEY = keyboard.Key.f8
# ------------------------------------------------------

pyautogui.FAILSAFE = True   # coin haut-gauche = arret d'urgence
pyautogui.PAUSE = 0          # on gere nous-memes le timing

_running = False
_stop = False
_count = 0
_lock = threading.Lock()


def clicker_loop():
    global _count
    while not _stop:
        if _running:
            if MAX_CLICKS is not None and _count >= MAX_CLICKS:
                print(f"[autoclicker] limite atteinte ({MAX_CLICKS} clics).")
                time.sleep(0.2)
                continue
            try:
                if CLICK_POSITION is None:
                    pyautogui.click(button=BUTTON, clicks=CLICKS_PER_ACTION)
                else:
                    x, y = CLICK_POSITION
                    pyautogui.click(x=x, y=y, button=BUTTON,
                                    clicks=CLICKS_PER_ACTION)
                with _lock:
                    _count += CLICKS_PER_ACTION
            except pyautogui.FailSafeException:
                print("[autoclicker] fail-safe declenche, arret.")
                break
            time.sleep(INTERVAL)
        else:
            time.sleep(0.05)


def on_press(key):
    global _running, _stop
    if key == TOGGLE_KEY:
        _running = not _running
        etat = "ACTIF" if _running else "en pause"
        print(f"[autoclicker] {etat} (total clics : {_count})")
    elif key == QUIT_KEY:
        print("[autoclicker] fermeture.")
        _stop = True
        return False  # stoppe le listener clavier


def main():
    print("Autoclicker pret.")
    print(f"  F6 : start/stop   |   F8 : quitter")
    print(f"  intervalle : {INTERVAL}s   bouton : {BUTTON}   "
          f"position : {'souris' if CLICK_POSITION is None else CLICK_POSITION}")
    print("  Securite : monte la souris dans le coin haut-gauche pour tout couper.\n")

    t = threading.Thread(target=clicker_loop, daemon=True)
    t.start()

    with keyboard.Listener(on_press=on_press) as listener:
        listener.join()

    time.sleep(0.2)
    print(f"Termine. Total clics effectues : {_count}")


if __name__ == "__main__":
    main()