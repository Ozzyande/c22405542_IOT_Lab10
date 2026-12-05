#!/usr/bin/env python3
"""Compile temperature.proto for MicroPython (uprotobuf) and CPython (protobuf).

    pip install protobuf grpcio-tools     # once
    python build.py                       # writes pico/temperature_upb2.py
    python build.py --check               # also round-trips a message as a sanity check

Uses `protoc` from PATH if it exists, otherwise the copy bundled with grpcio-tools.
Works on Windows, macOS and Linux (on Windows protoc can't run a .py plugin
directly, so a small .cmd wrapper is generated).
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROTO = "temperature.proto"
PLUGIN = os.path.join(HERE, "tools", "uprotobuf_plugin.py")
PICO_DIR = os.path.join(HERE, "pico")
BUILD_DIR = os.path.join(HERE, "build")


def protoc_cmd():
    if shutil.which("protoc"):
        return ["protoc"]
    try:
        import grpc_tools  # noqa: F401
    except ImportError:
        sys.exit("No protoc found. Install it, or run: pip install grpcio-tools")
    return [sys.executable, "-m", "grpc_tools.protoc"]


def plugin_path(tmp):
    if os.name == "nt":
        wrapper = os.path.join(tmp, "protoc-gen-custom.cmd")
        with open(wrapper, "w") as f:
            f.write('@"{}" "{}" %*\n'.format(sys.executable, PLUGIN))
        return wrapper
    wrapper = os.path.join(tmp, "protoc-gen-custom")
    with open(wrapper, "w") as f:
        f.write('#!/bin/sh\nexec "{}" "{}" "$@"\n'.format(sys.executable, PLUGIN))
    os.chmod(wrapper, 0o755)
    return wrapper


def run(args):
    print(">", " ".join(args))
    subprocess.run(args, cwd=HERE, check=True)


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    protoc = protoc_cmd()
    with tempfile.TemporaryDirectory() as tmp:
        # MicroPython classes -> pico/temperature_upb2.py
        run(protoc + ["-I.", "--plugin=protoc-gen-custom=" + plugin_path(tmp),
                      "--custom_out=" + PICO_DIR, PROTO])
    # CPython classes -> build/temperature_pb2.py (for the sanity check only)
    run(protoc + ["-I.", "--python_out=" + BUILD_DIR, PROTO])

    # The uprotobuf plugin leaves a debug file behind; tidy it up.
    for leftover in (os.path.join(HERE, "item.out"),):
        if os.path.exists(leftover):
            os.remove(leftover)

    print("Generated pico/temperature_upb2.py")
    if "--check" in sys.argv:
        check()


def check():
    """Encode with uprotobuf, decode with Google's protobuf, and back again."""
    sys.path[:0] = [BUILD_DIR, PICO_DIR]
    import uprotobuf
    sys.modules["protobuf"] = uprotobuf
    sys.modules["protobuf.uprotobuf"] = uprotobuf
    import temperature_pb2 as pb
    import temperature_upb2 as upb

    u = upb.TemperatureReading()
    u.publisher_id, u.temperature = "pico-1", 26.5
    u.time.hour, u.time.minute, u.time.second = 14, 3, 59
    micro = u.encode()

    g = pb.TemperatureReading()
    g.ParseFromString(micro)
    official = g.SerializeToString()
    back = upb.TemperatureReading.decode(official)

    print("uprotobuf bytes:", micro.hex())
    print("protobuf  bytes:", official.hex())
    print("Google protobuf decoded:", g.publisher_id, g.temperature,
          "{:02d}:{:02d}:{:02d}".format(g.time.hour, g.time.minute, g.time.second))
    assert micro == official, "encodings differ"
    assert (back.publisher_id, back.temperature, back.time.second) == ("pico-1", 26.5, 59)
    print("Check passed: both libraries agree.")


if __name__ == "__main__":
    main()
