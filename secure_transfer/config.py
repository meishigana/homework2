import configparser
from pathlib import Path

from .channels.file_channel import FileChannel
from .channels.mqtt_channel import MqttChannel
from .channels.ntfy_channel import NtfyChannel


def load_config(path):
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")
    return parser


def build_channel(parser, name):
    section = parser[name]
    channel_type = section.get("type")
    if channel_type == "ntfy":
        return NtfyChannel(
            topic=section["topic"],
            server=section.get("server", "https://ntfy.sh"),
        )
    if channel_type == "mqtt":
        return MqttChannel(
            topic_prefix=section["topic_prefix"],
            host=section.get("host", "test.mosquitto.org"),
            port=section.getint("port", 1883),
        )
    if channel_type == "file":
        return FileChannel(section.get("directory", "demo_channel_store"))
    raise ValueError(f"unsupported channel type: {channel_type}")


def selected_channels(parser, names=None):
    if names:
        keys = names
    else:
        keys = [item.strip() for item in parser["transfer"]["channels"].split(",")]
    if len(keys) < 2:
        raise ValueError("at least two channels are required")
    return [build_channel(parser, key) for key in keys]


def ensure_parent(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
