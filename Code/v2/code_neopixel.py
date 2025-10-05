import time
import board
import neopixel

# Anzahl der LEDs
NUM_PIXELS = 9

# Pin, an dem die NeoPixels angeschlossen sind
PIXEL_PIN = board.GP19

# Initialisierung des NeoPixel-Objekts
pixels = neopixel.NeoPixel(PIXEL_PIN, NUM_PIXELS, brightness=0.3, auto_write=False)

# Farben definieren (RGB)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
OFF = (0, 0, 0)

# Beispielanimation: Jede LED nacheinander rot, grün, blau
while True:
    for i in range(NUM_PIXELS):
        pixels[i] = RED
        pixels.show()
        time.sleep(0.1)
        pixels[i] = GREEN
        pixels.show()
        time.sleep(0.1)
        pixels[i] = BLUE
        pixels.show()
        time.sleep(0.1)
        pixels[i] = OFF
        pixels.show()
