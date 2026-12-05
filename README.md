# Lab 10 – LCD display

**Team members:** _add every team member's name here_

This lab builds on Lab 9 (two Pico Ws exchanging Protocol Buffer temperature readings over MQTT).
The **publisher** is unchanged: it sends a reading once a second.
The **subscriber** now shows each reading on a 16×2 LCD as a scrolling message:

> The temperature is 23 degrees. This is just right.

| Temperature | Message |
|---|---|
| below 16 °C | `This is too cold.` |
| 16–25 °C inclusive | `This is just right.` |
| above 25 °C | `This is too hot.` |

The temperature is rounded to the nearest whole degree first, so the category always matches the number shown.
For example, 25.4 °C shows as "25 degrees" and counts as just right, while 25.5 °C shows as "26 degrees" and counts as too hot.

The bottom row shows a short summary (e.g. `23 C just right`).
On the lab's RGB LCD the backlight also changes colour: blue for too cold, green for just right, red for too hot.
An optional LED on GP15 lights when it's too hot.

## How the marking points are met

| Mark | Where |
|---|---|
| Displaying anything on the LCD | `display.make_lcd()` and `show_waiting()`: "Lab 10 / Waiting for data" at start-up |
| Displaying the temperature | `display.build_message()` |
| Scrolling message | `display.Scroller`: 16-character window, about 5 s per pass |
| Ignoring messages while scrolling | `on_message()` in `main.py` returns early while `scroller.busy` is true. The publisher still sends every second. |

### Scrolling and ignoring messages

The scroller never sleeps. Each pass of the main loop does three things:

1. `client.check_msg()` reads any waiting MQTT message, without blocking.
2. `scroller.update()` moves the text one character left when the next step is due.
3. `client.ping()` keeps the connection alive every 30 s.

While `scroller.busy` is true, incoming readings are still read off the socket but immediately thrown away.
When the scroll finishes, the subscriber takes the **next fresh** reading.
That's different from just not reading the socket during the scroll: with that approach, readings would pile up in the socket and the Pico would work through a backlog of old ones afterwards.

The serial output shows this happening:

```
Received 12.30 C from browser at 23:49:43: The temperature is 12 degrees. This is too cold.
Scrolling; ignoring readings until done
Scroll finished (11 readings ignored); listening again
Received 21.60 C from browser at 23:49:55: The temperature is 22 degrees. This is just right.
```

The timing is set in `config.py`:
- `SCROLL_TIME_S = 5` is the time to move from the start of the message to the end (the lab suggests about 5 seconds).
- `SCROLL_HOLD_S = 1` pauses on the first and last frames so they can be read.

One message is therefore on screen for about 7 seconds. Increase `SCROLL_TIME_S` if the real LCD looks blurry while scrolling.

## Files

| File | Purpose |
|---|---|
| `pico/main.py` | MicroPython program for both roles (`ROLE` in `config.py`) |
| `pico/config.py` | Per-Pico settings: role, Wi-Fi, broker, LCD type and pins, thresholds, scroll speed |
| `pico/display.py` | Chooses the LCD driver, words the message, and scrolls it |
| `pico/lcd1602.py` | The LCD driver from Brightspace (unchanged), for the lab's RGB LCD1602 |
| `pico/lcd_pcf8574.py` | Small driver for Wokwi's LCD1602, which uses a PCF8574 I2C backpack instead |
| `pico/uprotobuf.py`, `pico/umqtt_simple.py` | Libraries carried over from Lab 9 |
| `temperature.proto`, `build.py`, `tools/` | Protobuf schema and compiler script, unchanged from Lab 9 |
| `wokwi/diagram.json` | Wokwi circuit: Pico W, I2C LCD on GP4/GP5, temperature sensor on GP26, LED on GP15 |
| `mosquitto.conf` | Broker config for the Raspberry Pi |

Generate `pico/temperature_upb2.py` with `python build.py` (see Lab 9). It isn't committed.

## Running on real hardware

1. Mosquitto on the Pi, umqtt on the Picos, and the Wi-Fi/broker settings in `config.py` are the same as in Lab 9.
2. On the subscriber, set `LCD_TYPE = "rgb1602"` and `SYNC_CLOCK = True`.
   Set `I2C_ID`, `I2C_SDA` and `I2C_SCL` to match how your LCD is wired. The defaults are I2C0 on GP4 (SDA) and GP5 (SCL).
3. Copy `main.py`, `config.py`, `display.py`, `lcd1602.py`, `temperature_upb2.py` and `uprotobuf.py` to each Pico.
   The publisher doesn't use the LCD files, but it's harmless to copy them.

## Running in Wokwi

Your Lab 9 publisher project works as the publisher, because it uses the same topic.
For the subscriber:

1. Create a MicroPython Pi Pico W project and use `wokwi/diagram.json`.
2. Add the files from `pico/` with the same names: `config.py`, `display.py`, `lcd_pcf8574.py`, `temperature_upb2.py`, `uprotobuf.py` and `umqtt_simple.py`.
3. In `config.py`, set `ROLE = "subscriber"` and `PUBLISHER_ID = "pico-2"`, and keep `LCD_TYPE = "pcf8574"`.
4. Start the subscriber first, then the publisher.

Run the two simulations in **separate browser windows side by side**. A simulation in a background tab pauses, and its MQTT connection can go stale.

## Testing done

- **Unit tests on MicroPython (unix port):**
  - Boundaries: 15.4 → too cold, 15.5/16/25/25.4 → just right, 25.5/26 → too hot.
  - The message is split into 35 frames, scrolled over 5 s, with a 1 s hold at each end.
- **End to end on MicroPython with a local MQTT broker:** the publisher sent a reading every second.
  The subscriber showed one reading and dropped the 7 that arrived during the scroll, three times in a row.
  The timestamps of the readings it accepted were 8 s apart, so it never worked through stale readings.
- **Wokwi:** the subscriber ran with the simulated I2C LCD and `broker.hivemq.com`, fed 12.3 °C, 21.6 °C and 27.8 °C readings at one per second.
  The LCD scrolled "too cold", then "just right", then "too hot" (with the LED on), and each scroll dropped the readings that arrived meanwhile.
