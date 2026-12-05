# Lab 10 – LCD display

# C22405542

This lab builds on Lab 9 (two Pico Ws exchanging Protocol Buffer temperature readings over MQTT).
I'm still using the **publisher** from the last lab. It sends a reading once a second.
I edited the **subscriber** to now shows each reading on a 16×2 LCD as a scrolling message.

### Run both pico's in a dual tab for this to work in Wokwi. Subscriber first then publisher

# Subscriber: https://wokwi.com/projects/482522800279008257

# Publisher: https://wokwi.com/projects/482511937687002113


## Files

| File | What it be doing |
|---|---|
| `pico/main.py` | MicroPython program for both roles (`ROLE` in `config.py`) |
| `pico/config.py` | Pico settings: role, Wi-Fi, broker, LCD type and pins, thresholds, scroll speed |
| `pico/display.py` | Chooses the LCD driver, words the message, and scrolls it |
| `pico/lcd1602.py` | The LCD driver from Brightspace|
| `pico/lcd_pcf8574.py` | Small driver for Wokwi's LCD1602, which uses a PCF8574 I2C backpack instead |
| `pico/uprotobuf.py`, `pico/umqtt_simple.py` | Libraries carried over from Lab 9 |
| `temperature.proto`, `build.py`, `tools/` | Protobuf schema and compiler script, from Lab 9 |
| `mosquitto.conf` | Broker config for the Raspberry Pi |
