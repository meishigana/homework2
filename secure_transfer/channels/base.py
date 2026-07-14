from dataclasses import dataclass


@dataclass
class ChannelMessage:
    transfer_id: str
    shard_index: int
    payload: bytes


class Channel:
    name = "base"

    def publish(self, transfer_id, shard_index, payload):
        raise NotImplementedError

    def collect(self, transfer_id, timeout):
        raise NotImplementedError
