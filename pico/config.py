# Per-Pico settings. main.py is identical on every Pico; only this file changes.

# "publisher"  -> measures the temperature and sends it
# "subscriber" -> receives readings and scrolls them across the LCD
ROLE = "publisher"

# Sent inside every message so the subscriber knows who measured it.
# Also used to build a unique MQTT client id, so give each Pico its own.
PUBLISHER_ID = "pico-1"

# --- Wi-Fi ---------------------------------------------------------------
# Wokwi's simulated network is "Wokwi-GUEST" with no password.
# On real hardware use the phone hotspot the Raspberry Pi is on.
WIFI_SSID = "Wokwi-GUEST"
WIFI_PASSWORD = ""

# --- MQTT ----------------------------------------------------------------
# Real hardware: the Raspberry Pi's IP address running Mosquitto (see mosquitto.conf).
# Wokwi can't reach a Pi on your LAN, so use a free public broker instead.
MQTT_HOST = "broker.hivemq.com"
MQTT_PORT = 1883
# On a public broker, other people may use "temp/pico" too; a unique prefix
# avoids decoding their messages. On your own Pi, plain "temp/pico" is fine.
TOPIC = "lab9-osbor/temp/pico"

# --- Sensor / output -----------------------------------------------------
# "internal" -> the RP2040's built-in temperature sensor (real Pico)
# "ntc"      -> an NTC thermistor on GP26 (Wokwi's adjustable temperature sensor)
SENSOR = "ntc"

PUBLISH_INTERVAL_S = 1   # publisher sends once per second

# --- Subscriber's LCD (Lab 10) --------------------------------------------
# "rgb1602" -> the lab's RGB LCD1602, using the Brightspace driver lcd1602.py
# "pcf8574" -> Wokwi's LCD1602 with an I2C backpack (lcd_pcf8574.py)
LCD_TYPE = "pcf8574"
I2C_ID = 0               # I2C0
I2C_SDA = 4              # GP4
I2C_SCL = 5              # GP5

# Below COLD_BELOW_C is too cold, above HOT_ABOVE_C is too hot,
# and anything in between (inclusive) is just right.
COLD_BELOW_C = 16
HOT_ABOVE_C = 25

SCROLL_TIME_S = 5        # time to scroll from the start to the end of the message
SCROLL_HOLD_S = 1        # pause on the first and last frame so they can be read

LED_PIN = 15             # optional "too hot" LED; None to disable ("LED" = on-board)

# Set the clock from the internet (NTP) at start-up so timestamps are real.
# Must be False on Wokwi: it blocks NTP and the failed attempt can stall the
# simulated network. Set True on real hardware.
SYNC_CLOCK = False

# Hours to add to UTC for the timestamp (Ireland: 0 in winter, 1 in summer).
UTC_OFFSET_HOURS = 0
