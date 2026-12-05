# Lab 10 - LCD display (builds on Lab 9: Protocol Buffers over MQTT)
#
# One codebase for every Pico. config.ROLE decides whether this Pico is the
# publisher (measures temperature and sends it) or the subscriber (receives
# readings and scrolls "The temperature is N degrees. This is ..." across
# the LCD, ignoring new readings until the scroll has finished).
#
# Messages are TemperatureReading protobufs (see temperature.proto), encoded
# with uprotobuf: message.encode() to send, Message.decode(data) to receive.

import sys
import time

import config
import display

try:
    import machine
except ImportError:          # only when testing off-device
    machine = None

try:
    import network
except ImportError:          # only when testing off-device
    network = None

# --- MQTT client: robust if installed, else simple, else the flat copy for Wokwi
try:
    from umqtt.robust import MQTTClient
except ImportError:
    try:
        from umqtt.simple import MQTTClient
    except ImportError:
        from umqtt_simple import MQTTClient

# --- Generated protobuf classes ------------------------------------------
# The uprotobuf generator writes "from protobuf.uprotobuf import ...", which
# expects uprotobuf.py inside a protobuf/ folder. If it was copied to the
# root instead (e.g. on Wokwi), register it under that name first.
try:
    import temperature_upb2 as schema
except ImportError:
    import uprotobuf
    sys.modules["protobuf"] = uprotobuf
    sys.modules["protobuf.uprotobuf"] = uprotobuf
    import temperature_upb2 as schema


TOPIC = config.TOPIC.encode()


# ------------------------------------------------------------------------
# Networking
# ------------------------------------------------------------------------
def connect_wifi():
    if network is None:
        return
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    # Joining can be slow (e.g. Wokwi with two simulations running), so
    # wait up to 30 s, then start the join again, up to 3 times.
    for attempt in range(1, 4):
        if wlan.isconnected():
            break
        print("Connecting to Wi-Fi", config.WIFI_SSID, "(attempt", attempt, ")", end="")
        if attempt > 1:
            wlan.disconnect()
        wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
        for _ in range(30):
            if wlan.isconnected():
                break
            print(".", end="")
            time.sleep(1)
        print()
    if not wlan.isconnected():
        raise RuntimeError("Wi-Fi connection failed")
    print("Wi-Fi connected, IP", wlan.ifconfig()[0])


def sync_clock():
    """Set the RTC from NTP so the timestamps are real. Not fatal if it fails."""
    # Wokwi's free simulator blocks NTP, and a failed attempt can stall its
    # network, so config.SYNC_CLOCK is False there. Real Picos should use True.
    if not getattr(config, "SYNC_CLOCK", True):
        print("Clock sync disabled, using board clock")
        return
    try:
        import ntptime
        ntptime.settime()
        print("Clock set from NTP")
    except Exception as e:
        print("NTP sync failed, using board clock:", e)


def connect_mqtt():
    # Each Pico needs its own client id; two clients with the same id
    # keep kicking each other off the broker.
    client_id = "lab10-{}-{}".format(config.ROLE, config.PUBLISHER_ID).encode()
    client = MQTTClient(
        client_id=client_id,
        server=config.MQTT_HOST.encode(),
        port=config.MQTT_PORT,
        keepalive=60,
    )
    # A public broker sometimes drops a connection before replying
    # (umqtt raises MQTTException -1), so try a few times before giving up.
    for attempt in range(1, 6):
        try:
            client.connect()
            print("Connected to MQTT broker", config.MQTT_HOST, "as", client_id.decode())
            return client
        except Exception as e:
            print("MQTT connect attempt", attempt, "failed:", repr(e))
            time.sleep(3)
    raise RuntimeError("Could not connect to the MQTT broker")


# ------------------------------------------------------------------------
# Temperature + time
# ------------------------------------------------------------------------
def make_sensor():
    if machine is None:
        return None
    if config.SENSOR == "internal":
        return machine.ADC(4)
    return machine.ADC(26)


def read_temperature(adc):
    if adc is None:          # off-device testing
        return 20.0 + (time.time() % 10)
    raw = adc.read_u16()
    if config.SENSOR == "internal":
        # RP2040 datasheet: 27 C at 0.706 V, -1.721 mV per degree
        volts = raw * 3.3 / 65535
        return 27 - (volts - 0.706) / 0.001721
    # NTC thermistor (beta 3950, 10k) wired as in Wokwi's temperature sensor
    import math
    raw = min(max(raw, 1), 65534)
    return 1 / (math.log(1 / (65535 / raw - 1)) / 3950 + 1 / 298.15) - 273.15


def current_time():
    t = time.localtime(time.time() + config.UTC_OFFSET_HOURS * 3600)
    stamp = schema.Time()
    stamp.hour, stamp.minute, stamp.second = t[3], t[4], t[5]
    return stamp


def fmt_time(t):
    return "{:02d}:{:02d}:{:02d}".format(t.hour, t.minute, t.second)


# ------------------------------------------------------------------------
# Publisher
# ------------------------------------------------------------------------
def build_reading(temperature):
    msg = schema.TemperatureReading()
    msg.publisher_id = config.PUBLISHER_ID
    msg.temperature = temperature
    msg.time = current_time()
    return msg


def run_publisher(client):
    adc = make_sensor()
    while True:
        msg = build_reading(read_temperature(adc))
        payload = msg.encode()
        client.publish(TOPIC, payload)
        print("Sent {:.2f} C from {} at {} ({} bytes)".format(
            msg.temperature, msg.publisher_id, fmt_time(msg.time), len(payload)))
        time.sleep(config.PUBLISH_INTERVAL_S)


# ------------------------------------------------------------------------
# Subscriber
# ------------------------------------------------------------------------
def make_led():
    if machine is None or config.LED_PIN is None:
        return None
    led = machine.Pin(config.LED_PIN, machine.Pin.OUT)
    led.value(0)
    return led


def run_subscriber(client):
    led = make_led()
    lcd = display.make_lcd()
    scroller = display.Scroller(lcd)
    display.show_waiting(lcd)
    ignored = [0]   # readings dropped during the current scroll

    def on_message(topic, data):
        if topic != TOPIC:                  # ignore anything else
            return
        # While a message is scrolling, read incoming messages off the
        # socket but throw them away, so a stale backlog never builds up.
        if scroller.busy:
            ignored[0] += 1
            return
        try:
            msg = schema.TemperatureReading.decode(data)
        except Exception as e:
            print("Ignoring a message that isn't a TemperatureReading:", e)
            return

        degrees, label, text = display.build_message(msg.temperature)
        print("Received {:.2f} C from {} at {}: {}".format(
            msg.temperature, msg.publisher_id, fmt_time(msg.time), text))
        if led is not None:
            led.value(1 if label == display.TOO_HOT else 0)
        display.set_colour(lcd, label)
        scroller.start(text, "{} C {}".format(degrees, label))
        print("Scrolling; ignoring readings until done")

    client.set_callback(on_message)
    client.subscribe(TOPIC)
    print("Subscribed to", config.TOPIC)

    last_ping = time.time()
    was_busy = False
    while True:
        client.check_msg()                  # non-blocking; may call on_message
        scroller.update()                   # advances the scroll when a step is due
        if was_busy and not scroller.busy:
            print("Scroll finished ({} readings ignored); listening again".format(ignored[0]))
            ignored[0] = 0
        was_busy = scroller.busy
        if time.time() - last_ping > 30:    # keep the connection alive
            client.ping()
            last_ping = time.time()
        time.sleep(0.02)


# ------------------------------------------------------------------------
def main():
    print("Lab 10 starting as", config.ROLE)
    connect_wifi()
    sync_clock()
    client = connect_mqtt()
    if config.ROLE == "publisher":
        run_publisher(client)
    elif config.ROLE == "subscriber":
        run_subscriber(client)
    else:
        raise ValueError("config.ROLE must be 'publisher' or 'subscriber'")


main()
