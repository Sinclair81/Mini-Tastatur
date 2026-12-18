# code_main.py
# Persistenter Header (Zeile 1) + wechselnde Inhalte (ab Zeile 2) als Pages
# Hardware: Raspberry Pi Pico + SSD1306/SSD1315 I2C 128x64 @ 0x3C (GP13=SCL, GP12=SDA)
# Umschalten der Pages per Taster an GP0 (Pull-Up)

# v3 - https://www.waveshare.com/wiki/RP2350-Zero

import time
import board
import rotaryio
import busio
import displayio
from i2cdisplaybus import I2CDisplayBus
from adafruit_displayio_ssd1306 import SSD1306
from adafruit_display_text import label
from adafruit_display_text.text_box import TextBox
import terminalio
import usb_hid
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode
import neopixel

from display_page import Page, PageManager
from debounced_buttons import DebouncedButtons
from favorites_parser import Parser

# --- MENU & TASTEN ---
tasten_bezeichnung_name     = {0:"", 1:"", 2:"", 3:"", 4:"", 5:"", 6:"", 7:"", 8:"", 9:"", 10:"", 11:"", 12:"", 13:"", 14:"", 15:"", 16:"", 17:""}
tasten_bezeichnung_inaktiv  = {0:"", 1:"", 2:"", 3:"", 4:"", 5:"", 6:"", 7:"", 8:"", 9:"", 10:"", 11:"", 12:"", 13:"", 14:"", 15:"", 16:"", 17:""}
tasten_bezeichnung_aktiv    = {0:"", 1:"", 2:"", 3:"", 4:"", 5:"", 6:"", 7:"", 8:"", 9:"", 10:"", 11:"", 12:"", 13:"", 14:"", 15:"", 16:"", 17:""}
tasten_bezeichnung_hotkey_l = {0:"", 1:"", 2:"", 3:"", 4:"", 5:"", 6:"", 7:"", 8:"", 9:"", 10:"", 11:"", 12:"", 13:"", 14:"", 15:"", 16:"", 17:""}
tasten_bezeichnung_hotkey_s = {0:"", 1:"", 2:"", 3:"", 4:"", 5:"", 6:"", 7:"", 8:"", 9:"", 10:"", 11:"", 12:"", 13:"", 14:"", 15:"", 16:"", 17:""}

# --- USER.JSON & FAVORITS.INI ---
lastname, name_abbreviation, buttons, menu, encoder, btn_inactive, btn_active = Parser.parse_user_json_default("User.json")
color_default, color_active, color_brightness = Parser.parse_user_json_leds("User.json")

for i, btn in enumerate(buttons):
    tasten_bezeichnung_name[i]      = btn + menu[4]
    tasten_bezeichnung_name[i+9]    = btn + menu[5]
    tasten_bezeichnung_inaktiv[i]   = btn_inactive[0] + btn + btn_inactive[1]
    tasten_bezeichnung_inaktiv[i+9] = btn_inactive[2] + btn + btn_inactive[3]
    tasten_bezeichnung_aktiv[i]     = btn_active[0] + btn + btn_active[1]
    tasten_bezeichnung_aktiv[i+9]   = btn_active[2] + btn + btn_active[3]

def file_exists(path):
    try:
        with open(path, "rb"):
            return True
    except OSError:
        return False

USE_FAVORITES_INI = bool(lastname and name_abbreviation) and file_exists("Favorites.ini")
if lastname and name_abbreviation and not USE_FAVORITES_INI:
    print("Favorites.ini nicht gefunden -> nutze button_names/button_hotkeys aus User.json")

if USE_FAVORITES_INI: # Win PC with AutoHotkey
    base_hotkey_long, base_hotkey_short, name, hotkey, num = Parser.parse_favorits_lines("Favorites.ini", lastname, name_abbreviation)
    print(base_hotkey_long)
    print(base_hotkey_short)
    print(name)
    print(hotkey)
    print(num)
    for i, nm in enumerate(name):
        if i not in tasten_bezeichnung_aktiv:
            break
        tasten_bezeichnung_aktiv[i] = nm
    for i, hk in enumerate(hotkey):
        if i not in tasten_bezeichnung_hotkey_l:
            break
        hk_str = base_hotkey_long + " + " + hk
        if len(hk_str) > 21:
            hk_str = hk_str.replace(" + ", " ")       
        tasten_bezeichnung_hotkey_l[i] = hk_str
        tasten_bezeichnung_hotkey_s[i] = base_hotkey_short + hk
    
else: # Mac or Win PC without AutoHotkey
    # button_names/button_hotkeys: Index 0..8 = kurz (Taste 1..9), 9..17 = lang (Taste 1..9)
    button_names, button_hotkeys = Parser.parse_user_json_buttons("User.json")
    for i, nm in enumerate(button_names):
        if i not in tasten_bezeichnung_aktiv:
            break
        tasten_bezeichnung_aktiv[i] = nm
        tasten_bezeichnung_hotkey_s[i] = button_hotkeys[i]  # wird gesendet
        tasten_bezeichnung_hotkey_l[i] = button_hotkeys[i]  # wird im Menü angezeigt


# --- Neopixels ---
neopixel_index_map = {
    "Button_A": 0, "Button_B": 1, "Button_C": 2,
    "Button_D": 3, "Button_E": 4, "Button_F": 5,
    "Button_G": 6, "Button_H": 7, "Button_I": 8
}
NUM_PIXELS = 9
PIXEL_PIN = board.GP11
pixels = neopixel.NeoPixel(PIXEL_PIN, NUM_PIXELS, brightness=0.3, auto_write=False) # auto_write=True -> no need for pixels.show()
def set_all_leds_off():
    for i in range(NUM_PIXELS):
        pixels[i] = (0,0,0)
    pixels.show()
def set_all_leds_default():
    for i in range(NUM_PIXELS):
        pixels[i] = (color_default[0], color_default[1], color_default[2])
    pixels.show()
def set_all_leds_default_active(num):
    for i in range(NUM_PIXELS):
        if i == num:
            pixels[i] = (color_active[0], color_active[1], color_active[2])
        else:
            pixels[i] = (color_default[0], color_default[1], color_default[2])
    pixels.show()
set_all_leds_default()

# --- HID ---
# Autohotkey modifier keys:
# ^ {Ctrl} ; + {Shift} ; ! {Alt} ; # {Win}
cc = ConsumerControl(usb_hid.devices)
kbd = Keyboard(usb_hid.devices)

MOD_MAP = {
    '^': Keycode.LEFT_CONTROL,
    '+': Keycode.LEFT_SHIFT,
    '!': Keycode.LEFT_ALT,
    '#': Keycode.LEFT_GUI,   # Windows-Taste
    '$': Keycode.COMMAND,    # Mac Command-Taste
}
DIGIT_MAP = {
    '0': Keycode.ZERO, '1': Keycode.ONE, '2': Keycode.TWO, '3': Keycode.THREE, '4': Keycode.FOUR,
    '5': Keycode.FIVE, '6': Keycode.SIX, '7': Keycode.SEVEN, '8': Keycode.EIGHT, '9': Keycode.NINE,
}
NAME_MAP = {
    "ESC": Keycode.ESCAPE, "ESCAPE": Keycode.ESCAPE, "TAB": Keycode.TAB,
    "ENTER": Keycode.ENTER, "RETURN": Keycode.ENTER,
    "SPACE": Keycode.SPACEBAR, "SPACEBAR": Keycode.SPACEBAR,
    "BACKSPACE": Keycode.BACKSPACE, "DELETE": Keycode.DELETE,
    "HOME": Keycode.HOME, "END": Keycode.END,
    "PAGEUP": Keycode.PAGE_UP, "PAGEDOWN": Keycode.PAGE_DOWN,
    "UP": Keycode.UP_ARROW, "DOWN": Keycode.DOWN_ARROW,
    "LEFT": Keycode.LEFT_ARROW, "RIGHT": Keycode.RIGHT_ARROW,
    "F1": Keycode.F1, "F2": Keycode.F2, "F3": Keycode.F3, "F4": Keycode.F4,
    "F5": Keycode.F5, "F6": Keycode.F6, "F7": Keycode.F7, "F8": Keycode.F8,
    "F9": Keycode.F9, "F10": Keycode.F10, "F11": Keycode.F11, "F12": Keycode.F12,
}

def parse_combo(combo):
    """'^#+A' -> (CTRL, GUI, SHIFT, A). Sondertasten in [ ], z. B. '#+[ESC]'."""
    codes = []
    i = 0
    while i < len(combo):
        ch = combo[i]
        if ch in MOD_MAP:
            codes.append(MOD_MAP[ch])
            i += 1
        elif ch == '[':
            j = combo.find(']', i + 1)
            if j == -1:
                raise ValueError("Fehlende ] in " + combo)
            key_name = combo[i+1:j].strip().upper()
            if key_name not in NAME_MAP:
                raise ValueError("Unbekannte Sondertaste [" + key_name + "]")
            codes.append(NAME_MAP[key_name])
            i = j + 1
        elif 'A' <= ch.upper() <= 'Z':
            codes.append(getattr(Keycode, ch.upper()))
            i += 1
        elif ch in DIGIT_MAP:
            codes.append(DIGIT_MAP[ch])
            i += 1
        elif ch in (' ', '\t'):
            i += 1
        else:
            raise ValueError("Nicht unterstuetztes Zeichen: " + ch)
    result = []
    for c in codes:
        if c not in result:
            result.append(c)
    return result

def send_hotkey(idx):
    """Sendet den Hotkey für Index 0..17 (0..8 kurz, 9..17 lang)."""
    combo = tasten_bezeichnung_hotkey_s.get(idx, "")
    if not combo:
        return
    try:
        codes = parse_combo(combo)
        if codes:
            kbd.send(*codes)
    except Exception as e:
        print("Fehler bei Hotkey", idx, combo, "->", e)

# --- Display initialisieren ---
displayio.release_displays()
i2c = busio.I2C(scl=board.GP13, sda=board.GP12)
display_bus = I2CDisplayBus(i2c, device_address=0x3C)  # ggf. 0x3D
display = SSD1306(display_bus, width=128, height=64)

# Root-Gruppe
root = displayio.Group()
display.root_group = root

# --- Layout-Konstanten ---
W = display.width
# H = display.height  # aktuell nicht benötigt

# Horizontale Anker-Positionen (mit kleinem Innenabstand)
X_L = 2  # links
X_C = W // 2  # Mitte
X_R = W - 2  # rechts

# Vertikale Zentren:
HY1 = 5
# Page A (5-Zeilen-Ansicht): Z2..Z5
P1Y2, P1Y3, P1Y4, P1Y5 = 19, 32, 45, 58
# Page B (6-Zeilen-Ansicht, eng gesetzt): Z2..Z5
P2Y2, P2Y3, P2Y4, P2Y5 = 19, 32, 45, 58
# --- Hilfsfunktion zum Label-Bau ---
def make_label(text, x, y, anchor, scale=1, color=0xFFFFFF, background_color=0x000000, padding_left=0, padding_right=0):
    lbl = label.Label(terminalio.FONT, text=str(text), color=color, background_color=background_color, scale=scale, padding_left=padding_left, padding_right=padding_right)
    lbl.anchor_point = anchor
    lbl.anchored_position = (x, y)
    return lbl

def make_text_box(text, x, y, anchor, scale=1, color=0xFFFFFF, background_color=0x000000, align=TextBox.ALIGN_CENTER, width=128):
    lbl = TextBox(terminalio.FONT, width, TextBox.DYNAMIC_HEIGHT, align=align, text=text, background_color=background_color, color=color, scale=1)
    lbl.anchor_point = anchor
    lbl.anchored_position = (x, y)
    return lbl

# ==========================================================
# 1) Header-Gruppe (Zeile 1) -> bleibt IMMER sichtbar
# ==========================================================
header = displayio.Group()
# Menü-/Titelzeile (scale=1)
header_title = make_label(menu[0], X_C, HY1, (0.5, 0.5), scale=1, padding_left=128, padding_right=128)
header.append(header_title)
# Optional: Pfeile links/rechts im Header (vorerst verborgen)
header_left = make_label(menu[1], X_L, HY1, (0.0, 0.5), scale=1, color=0x000000, background_color=0xFFFFFF)
header_right = make_label(menu[2], X_R, HY1, (1.0, 0.5), scale=1, color=0x000000, background_color=0xFFFFFF)
header.append(header_left)
header.append(header_right)
header_left.hidden = True
header_right.hidden = True
root.append(header)

# ==========================================================
# 2) Content-Container (ab Zeile 2) -> enthält mehrere Pages
# (Nur EINMAL anlegen und an root anhängen!)
# ==========================================================
content = displayio.Group()
root.append(content)

# --- Page A: Z2 (scale=2) + Z3..Z5 (3er-Labels) ---
def build_page_a():
    page = displayio.Group()
    # Z2: groß zentriert (scale=1 hier)
    p2_center = make_label(encoder[0], X_C, P1Y2, (0.5, 0.5), scale=1)
    # Z3
    p3_left  = make_label(tasten_bezeichnung_inaktiv[0], X_L, P1Y3, (0.0, 0.5), scale=1)
    p3_mid   = make_label(tasten_bezeichnung_inaktiv[1], X_C, P1Y3, (0.5, 0.5), scale=1)
    p3_right = make_label(tasten_bezeichnung_inaktiv[2], X_R, P1Y3, (1.0, 0.5), scale=1)
    # Z4
    p4_left  = make_label(tasten_bezeichnung_inaktiv[3], X_L, P1Y4, (0.0, 0.5), scale=1)
    p4_mid   = make_label(tasten_bezeichnung_inaktiv[4], X_C, P1Y4, (0.5, 0.5), scale=1)
    p4_right = make_label(tasten_bezeichnung_inaktiv[5], X_R, P1Y4, (1.0, 0.5), scale=1)
    # Z5
    p5_left  = make_label(tasten_bezeichnung_inaktiv[6], X_L, P1Y5, (0.0, 0.5), scale=1)
    p5_mid   = make_label(tasten_bezeichnung_inaktiv[7], X_C, P1Y5, (0.5, 0.5), scale=1)
    p5_right = make_label(tasten_bezeichnung_inaktiv[8], X_R, P1Y5, (1.0, 0.5), scale=1)

    for lbl in (
        p2_center,
        p3_left, p3_mid, p3_right,
        p4_left, p4_mid, p4_right,
        p5_left, p5_mid, p5_right
    ):
        page.append(lbl)

    refs = {
        "z2": p2_center,
        "z3_l": p3_left, "z3_m": p3_mid, "z3_r": p3_right,
        "z4_l": p4_left, "z4_m": p4_mid, "z4_r": p4_right,
        "z5_l": p5_left, "z5_m": p5_mid, "z5_r": p5_right,
    }
    return page, refs

# --- Page B: kompakte Liste Z2..Z5 ---
def build_page_b():
    page = displayio.Group()
    p2 = make_label("Z2", X_L, P2Y2, (0.0, 0.5), scale=1)
    p3 = make_label("Z3", X_L, P2Y3, (0.0, 0.5), scale=1)
    p4 = make_label("Z4", X_L, P2Y4, (0.0, 0.5), scale=1)
    p5 = make_label("Z5", X_L, P2Y5, (0.0, 0.5), scale=1)
    for lbl in (p2, p3, p4, p5):
        page.append(lbl)
    refs = {"z2": p2, "z3": p3, "z4": p4, "z5": p5}
    return page, refs

# Pages bauen
group_a, refs_a = build_page_a()
group_b, refs_b = build_page_b()

# Wrapper erstellen
page_a = Page("A", group_a, refs_a)
page_b = Page("B", group_b, refs_b)

# Manager anlegen und Pages registrieren
min_page = 0
max_page = 17 # 8
current_page = 0
show_menu = False

def update_header():
    if show_menu:
        header_title.text = f"{menu[3]} {tasten_bezeichnung_name[current_page]}"
        header_title.color = 0x000000
        header_title.background_color = 0xFFFFFF
        header_left.hidden = False if current_page > min_page else True
        header_right.hidden = False if current_page < max_page else True
    else:
        header_title.text = menu[0]
        header_title.color = 0xFFFFFF
        header_title.background_color = 0x000000
        header_left.hidden = True
        header_right.hidden = True

def on_page_shown(name, idx, page):
    # Header aktualisieren, wenn Page gewechselt wird
    if idx == 0:
        print(f"Seite A")
    else:
        print(f"Seite B")

pm = PageManager(content, on_show=on_page_shown)
pm.add(page_a, visible=True)  # Startseite
pm.add(page_b, visible=False)

# --- Einfaches Page-Management ---
def show_page(which):
    if which == 0:
        pm.show(0)  # Hauptseite
    else:
        pm.show(1)  # Infos der Tasten (Page B)
        page_b.set_text("z2", tasten_bezeichnung_aktiv[current_page])
        page_b.set_text("z3", tasten_bezeichnung_hotkey_l[current_page])
        if current_page < 9:
            key = "Button_" + chr(ord("A") + current_page)
        else:
            key = "Button_" + chr(ord("A") + (current_page-9))
        led = neopixel_index_map.get(key, None)
        set_all_leds_default_active(led)
    update_header()

# === NEW: Mapping Tastenindex -> Page-A-Label-Keys ===
index_to_key = ['z3_l','z3_m','z3_r','z4_l','z4_m','z4_r','z5_l','z5_m','z5_r']
button_index_map = {
    "Button_A": 0, "Button_B": 1, "Button_C": 2,
    "Button_D": 3, "Button_E": 4, "Button_F": 5,
    "Button_G": 6, "Button_H": 7, "Button_I": 8,
}

# === NEW: Anzeige-Steuerung (nicht blockierend) ===
FLASH_SECONDS = 5.0
flash_deadline = 0.0  # 0 = inaktiv

def page_a_reset_texts():
    """Setzt die 'Initial-Anzeige' von Page A."""
    page_a.set_text("z2", encoder[0])
    for idx, key in enumerate(index_to_key):
        page_a.set_text(key, tasten_bezeichnung_inaktiv[idx])

def page_a_hide_all():
    """Blendet alle Labels von Page A aus."""
    for lbl in page_a.refs.values():
        lbl.hidden = True

def page_a_show_keys(keys):
    """Blendet ausgewählte Labels ein. keys = 'all' oder Liste von Keys."""
    if keys == 'all':
        for lbl in page_a.refs.values():
            lbl.hidden = False
    else:
        for k in keys:
            page_a.refs[k].hidden = False

def flash_page_a(keys='all', seconds=FLASH_SECONDS, set_texts=False):
    """Zeigt definierte Labels für 'seconds' Sekunden, danach wieder aus."""
    global flash_deadline
    if set_texts:
        page_a_reset_texts()
    page_a_hide_all()
    page_a_show_keys(keys)
    flash_deadline = time.monotonic() + float(seconds)

# --- Taster ---
button_map = {
    "Encoder": board.GP0,
    "Button_A": board.GP1,
    "Button_B": board.GP2,
    "Button_C": board.GP3,
    "Button_D": board.GP4,
    "Button_E": board.GP5,
    "Button_F": board.GP6,
    "Button_G": board.GP7,
    "Button_H": board.GP8, 
    "Button_I": board.GP9,
}
buttons = DebouncedButtons(button_map, debounce_time=0.02, hold_time=1.5)

encoder_btn = rotaryio.IncrementalEncoder(board.GP15, board.GP14, 4)
last_position = encoder_btn.position

# === NEW: Header Auto-Hide Konfiguration & State ===
HEADER_IDLE_SECONDS = 15.0
last_activity = time.monotonic()

def touch_activity():
    """Bei Eingabe aufrufen -> Header sichtbar + Zeitstempel aktualisieren."""
    global last_activity
    last_activity = time.monotonic()
    header.hidden = False

# === CHANGED: Start-Setup: Page A anzeigen + 5s "alle Texte" ===
show_page(0)
page_a_reset_texts()
flash_page_a('all', seconds=20.0)
touch_activity()

# --- Encoder ---
def check_Encoder():
    global last_position
    global current_page

    current_position = encoder_btn.position
    position_change = current_position - last_position

    if position_change > 0:
        for _ in range(position_change):
            if show_menu is True:
                if current_page < max_page:
                    current_page = current_page + 1
                    show_page(1)
                    touch_activity()
            else:
                # Nur Encoder-Text z2 für 5s einblenden
                page_a.set_text("z2", encoder[1])
                show_page(0)
                flash_page_a(keys=['z2'], seconds=5.0, set_texts=False)
                cc.send(ConsumerControlCode.VOLUME_INCREMENT)
                touch_activity()
                set_all_leds_default()

    elif position_change < 0:
        for _ in range(-position_change):
            if show_menu is True:
                if current_page > min_page:
                    current_page = current_page - 1
                    show_page(1)
                    touch_activity()
            else:
                show_page(0)
                page_a.set_text("z2", encoder[2])
                flash_page_a(keys=['z2'], seconds=5.0, set_texts=False)
                cc.send(ConsumerControlCode.VOLUME_DECREMENT)
                touch_activity()
                set_all_leds_default()

    last_position = current_position

# --- Hauptloop: Umschalten der Pages ---
while True:
    buttons.update()

    for name in button_map:
        if buttons.held(name):
            # Lange Taste A..I
            if not show_menu:
                # Nur passende Taste an ihrer Stelle für 5s einblenden
                idx = button_index_map.get(name, None)
                led = neopixel_index_map.get(name, None)
                if idx is not None:
                    key = index_to_key[idx]
                    page_a.set_text(key, tasten_bezeichnung_aktiv[idx+9])
                    send_hotkey(idx+9)
                    show_page(0)
                    flash_page_a(keys=[key], seconds=5.0, set_texts=False)
                    touch_activity()
                    set_all_leds_default_active(led)
            else:
                idx = button_index_map.get(name, None)
                led = neopixel_index_map.get(name, None)
                if idx is not None:
                    current_page = idx + 9
                    show_page(1)
                    touch_activity()
                    set_all_leds_default_active(led)
                # Wenn Menü offen ist, Menü-navigieren

        if buttons.pressed(name):
            # (Optional) unmittelbar gedrückt
            pass

        if buttons.short_press(name):
            # Verhalten bei kurzer Taste
            if name == "Encoder":
                # Menü toggeln
                if show_menu:
                    # Menü -> schließen
                    show_menu = False
                    show_page(0)
                    # Beim Menü-Ende: 5s alle Texte wie initial zeigen
                    page_a_reset_texts()
                    flash_page_a('all', seconds=15.0)
                    touch_activity()
                    set_all_leds_default()
                else:
                    # Menü -> öffnen
                    show_menu = True
                    show_page(1)
                    touch_activity()
            else:
                # Normale Taste A..I
                if not show_menu:
                    # Nur passende Taste an ihrer Stelle für 5s einblenden
                    idx = button_index_map.get(name, None)
                    led = neopixel_index_map.get(name, None)
                    if idx is not None:
                        key = index_to_key[idx]
                        page_a.set_text(key, tasten_bezeichnung_aktiv[idx])
                        send_hotkey(idx)
                        show_page(0)
                        flash_page_a(keys=[key], seconds=5.0, set_texts=False)
                        touch_activity()
                        set_all_leds_default_active(led)
                else:
                    idx = button_index_map.get(name, None)
                    led = neopixel_index_map.get(name, None)
                    if idx is not None:
                        current_page = idx
                        show_page(1)
                        touch_activity()
                        set_all_leds_default_active(led)
                    # Wenn Menü offen ist, Menü-navigieren

        if buttons.released(name):
            # (Optional) losgelassen
            pass

    # Encoder drehen?
    check_Encoder()

    # Ablauf der Flash-Anzeige überwachen
    if flash_deadline:
        if time.monotonic() > flash_deadline:
            page_a_hide_all()
            flash_deadline = 0.0
            set_all_leds_default()

    # === NEW: Header Auto-Hide prüfen ===
    now = time.monotonic()
    if (now - last_activity) > HEADER_IDLE_SECONDS:
        if not show_menu:
            header.hidden = True
            set_all_leds_off()

    time.sleep(0.01)
