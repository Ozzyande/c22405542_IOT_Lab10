# Driver for a 16x2 HD44780 LCD behind a PCF8574 I2C backpack (address 0x27).
# This is the LCD Wokwi simulates ("wokwi-lcd1602" with pins = "i2c").
#
# It offers the same methods main.py uses from the course driver (lcd1602.py):
# clear(), setCursor(col, row) and print(text), so either LCD can be used.

import time

# PCF8574 pin -> LCD signal
_RS = 0x01
_EN = 0x04
_BACKLIGHT = 0x08


class LCD_PCF8574:
    def __init__(self, i2c, addr=0x27):
        self.i2c = i2c
        self.addr = addr
        self.backlight = _BACKLIGHT
        self._out(0)
        time.sleep_ms(50)
        # HD44780 datasheet init sequence for 4-bit mode
        for _ in range(3):
            self._pulse(0x30)
            time.sleep_ms(5)
        self._pulse(0x20)
        time.sleep_ms(1)
        self.command(0x28)  # 4-bit bus, 2 lines, 5x8 font
        self.command(0x0C)  # display on, cursor off, blink off
        self.command(0x06)  # cursor moves right, no display shift
        self.clear()

    def _out(self, byte):
        self.i2c.writeto(self.addr, bytes([byte | self.backlight]))

    def _pulse(self, byte):
        # Data is latched on the falling edge of EN.
        self._out(byte | _EN)
        self._out(byte & ~_EN)

    def _send(self, value, rs):
        self._pulse((value & 0xF0) | rs)
        self._pulse(((value << 4) & 0xF0) | rs)

    def command(self, value):
        self._send(value, 0)
        if value in (0x01, 0x02):  # clear / home are slow
            time.sleep_ms(2)

    def write(self, char_code):
        self._send(char_code, _RS)

    def clear(self):
        self.command(0x01)

    def setCursor(self, col, row):
        self.command(0x80 | (col + (0x40 if row else 0)))

    def print(self, text):
        for ch in text:
            self.write(ord(ch))
