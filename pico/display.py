# LCD output for the subscriber: picking the driver, wording the message,
# and scrolling it across the 16-character screen.

import time

import config

WIDTH = 16


# ------------------------------------------------------------------------
# Choosing the LCD
# ------------------------------------------------------------------------
def make_lcd():
    """Return an LCD object with clear(), setCursor() and print(), or None off-device."""
    try:
        from machine import I2C, Pin
    except ImportError:
        return None
    i2c = I2C(config.I2C_ID, sda=Pin(config.I2C_SDA), scl=Pin(config.I2C_SCL), freq=400000)
    if config.LCD_TYPE == "rgb1602":
        # The lab's LCD, using the driver from Brightspace (lcd1602.py)
        from lcd1602 import LCD1602_RGB
        return LCD1602_RGB(i2c, 2, 0)
    if config.LCD_TYPE == "pcf8574":
        # Wokwi's simulated LCD
        from lcd_pcf8574 import LCD_PCF8574
        return LCD_PCF8574(i2c)
    raise ValueError("config.LCD_TYPE must be 'rgb1602' or 'pcf8574'")


# ------------------------------------------------------------------------
# Wording
# ------------------------------------------------------------------------
TOO_COLD = "too cold"
JUST_RIGHT = "just right"
TOO_HOT = "too hot"


def whole_degrees(temperature):
    """Round to the nearest degree (halves round up)."""
    return int(temperature + 0.5) if temperature >= 0 else -int(-temperature + 0.5)


def classify(degrees):
    """Below 16 is too cold, above 25 too hot, 16-25 inclusive just right.

    Uses the rounded value so the category always matches the number shown
    (25.4 C shows as "25 degrees" and counts as just right).
    """
    if degrees < config.COLD_BELOW_C:
        return TOO_COLD
    if degrees > config.HOT_ABOVE_C:
        return TOO_HOT
    return JUST_RIGHT


def build_message(temperature):
    degrees = whole_degrees(temperature)
    label = classify(degrees)
    text = "The temperature is {} degrees. This is {}.".format(degrees, label)
    return degrees, label, text


# Backlight colour for the RGB LCD (ignored by LCDs without one)
COLOURS = {TOO_COLD: (0, 80, 255), JUST_RIGHT: (0, 255, 0), TOO_HOT: (255, 0, 0)}


def set_colour(lcd, label):
    if lcd is not None and hasattr(lcd, "set_rgb"):
        lcd.set_rgb(*COLOURS[label])


# ------------------------------------------------------------------------
# Scrolling
# ------------------------------------------------------------------------
class Scroller:
    """Scrolls one message along the top row, one step per update() call when due.

    It never sleeps, so the caller can keep servicing MQTT while it runs.
    busy is True from start() until the last frame has been shown.
    """

    def __init__(self, lcd, show=print):
        self.lcd = lcd
        self.show = show          # where frames go when there is no LCD (testing)
        self.frames = []
        self.index = 0
        self.busy = False
        self.step_ms = 0
        self.next_ms = 0

    @staticmethod
    def make_frames(text):
        # Start with the first 16 characters on screen, move one character
        # at a time, and finish with the end of the message on screen.
        if len(text) <= WIDTH:
            return [text + " " * (WIDTH - len(text))]
        return [text[i:i + WIDTH] for i in range(len(text) - WIDTH + 1)]

    def start(self, text, bottom_line=""):
        self.frames = self.make_frames(text)
        self.index = 0
        self.busy = True
        steps = max(len(self.frames) - 1, 1)
        self.step_ms = int(config.SCROLL_TIME_S * 1000 / steps)
        hold_ms = int(config.SCROLL_HOLD_S * 1000)
        if self.lcd is not None:
            self.lcd.clear()
            self.lcd.setCursor(0, 1)
            self.lcd.print(bottom_line[:WIDTH])
        self._draw()
        # Hold the first frame a moment so the start can be read.
        self.next_ms = time.ticks_add(time.ticks_ms(), hold_ms)

    def _draw(self):
        frame = self.frames[self.index]
        if self.lcd is not None:
            self.lcd.setCursor(0, 0)
            self.lcd.print(frame)
        else:
            self.show("LCD |" + frame + "|")

    def update(self):
        if not self.busy or time.ticks_diff(time.ticks_ms(), self.next_ms) < 0:
            return
        if self.index >= len(self.frames) - 1:
            # Last frame has been on screen for its full step: done.
            self.busy = False
            return
        self.index += 1
        self._draw()
        delay = self.step_ms
        if self.index == len(self.frames) - 1:
            delay += int(config.SCROLL_HOLD_S * 1000)  # hold the end too
        self.next_ms = time.ticks_add(time.ticks_ms(), delay)


def show_waiting(lcd):
    if lcd is None:
        return
    lcd.clear()
    lcd.setCursor(0, 0)
    lcd.print("Lab 10")
    lcd.setCursor(0, 1)
    lcd.print("Waiting for data")
