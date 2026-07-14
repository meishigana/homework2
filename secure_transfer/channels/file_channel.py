import time
from pathlib import Path

from .base import Channel, ChannelMessage


class FileChannel(Channel):
    name = "file"

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def publish(self, transfer_id, shard_index, payload):
        path = self.directory / f"{transfer_id}-{shard_index}.png"
        path.write_bytes(payload)

    def collect(self, transfer_id, timeout):
        deadline = time.time() + timeout
        messages = {}
        while time.time() < deadline:
            for path in self.directory.glob(f"{transfer_id}-*.png"):
                index = int(path.stem.split("-")[-1])
                messages[index] = ChannelMessage(transfer_id, index, path.read_bytes())
            if messages:
                break
            time.sleep(1)
        return list(messages.values())
