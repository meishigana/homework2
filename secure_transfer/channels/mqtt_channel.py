import os
import socket
import struct
import time

from .base import Channel, ChannelMessage


class MqttChannel(Channel):
    name = "mqtt"

    def __init__(self, topic_prefix, host="test.mosquitto.org", port=1883):
        self.topic_prefix = topic_prefix.strip("/")
        self.host = host
        self.port = int(port)

    def publish(self, transfer_id, shard_index, payload):
        topic = self._topic(transfer_id, shard_index)
        with _MqttSocket(self.host, self.port) as client:
            client.connect()
            client.publish(topic, payload, retain=True)

    def collect(self, transfer_id, timeout):
        deadline = time.time() + timeout
        messages = {}
        with _MqttSocket(self.host, self.port) as client:
            client.connect()
            for index in range(8):
                client.subscribe(self._topic(transfer_id, index))
            while time.time() < deadline:
                item = client.read_publish(deadline - time.time())
                if not item:
                    continue
                topic, payload = item
                try:
                    index = int(topic.rsplit("/", 1)[-1])
                except ValueError:
                    continue
                messages[index] = ChannelMessage(transfer_id, index, payload)
                if messages:
                    break
        return list(messages.values())

    def _topic(self, transfer_id, shard_index):
        return f"{self.topic_prefix}/{transfer_id}/{shard_index}"


class _MqttSocket:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.sock = None
        self.client_id = f"secure-transfer-{os.getpid()}-{time.time_ns()}"
        self.packet_id = 1
        self.pending = []

    def __enter__(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=20)
        self.sock.settimeout(20)
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            self.sock.close()
        except OSError:
            pass

    def connect(self):
        variable = _utf8("MQTT") + bytes([4, 2, 0, 60])
        payload = _utf8(self.client_id)
        self._send(1, variable + payload)
        packet_type, payload = self._read_packet()
        if packet_type != 2 or payload[-1] != 0:
            raise RuntimeError("MQTT connect failed")

    def publish(self, topic, payload, retain=False):
        flags = 1 if retain else 0
        self._send(3, _utf8(topic) + payload, flags)

    def subscribe(self, topic):
        packet_id = self.packet_id
        self.packet_id += 1
        payload = struct.pack(">H", packet_id) + _utf8(topic) + b"\x00"
        self._send(8, payload, 2)
        while True:
            packet_type, body = self._read_packet()
            if packet_type == 9:
                return
            if packet_type == 3:
                item = self._decode_publish(body)
                if item:
                    self.pending.append(item)

    def read_publish(self, timeout):
        if self.pending:
            return self.pending.pop(0)
        self.sock.settimeout(max(0.1, timeout))
        try:
            packet_type, payload = self._read_packet()
        except (socket.timeout, TimeoutError):
            return None
        if packet_type != 3:
            return None
        return self._decode_publish(payload)

    def _decode_publish(self, payload):
        topic_length = struct.unpack(">H", payload[:2])[0]
        topic = payload[2 : 2 + topic_length].decode("utf-8")
        body = payload[2 + topic_length :]
        return topic, body

    def _send(self, packet_type, payload, flags=0):
        header = bytes([(packet_type << 4) | flags]) + _remaining_length(len(payload))
        self.sock.sendall(header + payload)

    def _read_packet(self):
        first = self.sock.recv(1)
        if not first:
            raise TimeoutError("MQTT connection closed")
        remaining = _read_remaining_length(self.sock)
        payload = _recv_exact(self.sock, remaining)
        return first[0] >> 4, payload


def _utf8(value):
    data = value.encode("utf-8")
    return struct.pack(">H", len(data)) + data


def _remaining_length(length):
    encoded = bytearray()
    while True:
        digit = length % 128
        length //= 128
        if length:
            digit |= 128
        encoded.append(digit)
        if not length:
            return bytes(encoded)


def _read_remaining_length(sock):
    multiplier = 1
    value = 0
    while True:
        digit = sock.recv(1)[0]
        value += (digit & 127) * multiplier
        if digit & 128 == 0:
            return value
        multiplier *= 128


def _recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise TimeoutError("MQTT connection closed")
        data.extend(chunk)
    return bytes(data)
