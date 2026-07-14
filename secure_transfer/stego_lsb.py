import math
import struct
from pathlib import Path

from PIL import Image


MAGIC = b"STEG"
HEADER_FORMAT = ">4sBI"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


def _channel_indexes(count):
    if count not in (1, 2, 3):
        raise ValueError("channel_count must be 1, 2, or 3")
    return tuple(range(count))


def _validate_bit_count(bit_count):
    if bit_count < 1 or bit_count > 4:
        raise ValueError("bit_count must be between 1 and 4")


def required_capacity_bytes(image_path, channel_count, bit_count):
    _validate_bit_count(bit_count)
    indexes = _channel_indexes(channel_count)
    with Image.open(image_path) as image:
        width, height = image.size
    return (width * height * len(indexes) * bit_count) // 8 - HEADER_SIZE


def embed_bytes(payload, cover_path, output_path, channel_count=3, bit_count=1):
    _validate_bit_count(bit_count)
    indexes = _channel_indexes(channel_count)
    cover = Image.open(cover_path).convert("RGB")
    data = struct.pack(HEADER_FORMAT, MAGIC, bit_count, len(payload)) + payload
    total_bits = len(data) * 8
    capacity = cover.width * cover.height * len(indexes) * bit_count
    if total_bits > capacity:
        raise ValueError(
            f"payload needs {total_bits} bits, image only provides {capacity} bits"
        )

    pixels = cover.load()
    bit_pos = 0
    mask = (1 << bit_count) - 1
    clear_mask = 255 ^ mask

    for y in range(cover.height):
        for x in range(cover.width):
            values = list(pixels[x, y])
            for channel in indexes:
                if bit_pos >= total_bits:
                    pixels[x, y] = tuple(values)
                    cover.save(output_path)
                    return
                chunk = 0
                for _ in range(bit_count):
                    chunk <<= 1
                    if bit_pos < total_bits:
                        byte_index = bit_pos // 8
                        offset = 7 - (bit_pos % 8)
                        chunk |= (data[byte_index] >> offset) & 1
                    bit_pos += 1
                values[channel] = (values[channel] & clear_mask) | chunk
            pixels[x, y] = tuple(values)

    cover.save(output_path)


def extract_bytes(stego_path, channel_count=3, bit_count=None):
    indexes = _channel_indexes(channel_count)
    image = Image.open(stego_path).convert("RGB")

    def bit_stream(width):
        pixels = image.load()
        for y in range(image.height):
            for x in range(image.width):
                values = pixels[x, y]
                for channel in indexes:
                    value = values[channel]
                    for shift in range(width - 1, -1, -1):
                        yield (value >> shift) & 1

    if bit_count:
        _validate_bit_count(bit_count)
        bits = bit_stream(bit_count)
        header = _read_bytes(bits, HEADER_SIZE)
        magic, stored_bits, payload_size = struct.unpack(HEADER_FORMAT, header)
        if magic != MAGIC or stored_bits != bit_count:
            raise ValueError("image does not contain a compatible LSB payload")
        return _read_bytes(bits, payload_size)

    for guessed_bits in range(1, 5):
        try:
            return extract_bytes(stego_path, channel_count, guessed_bits)
        except ValueError:
            continue
    raise ValueError("unable to detect LSB bit_count")


def _read_bytes(bits, size):
    out = bytearray()
    current = 0
    seen = 0
    for bit in bits:
        current = (current << 1) | bit
        seen += 1
        if seen == 8:
            out.append(current)
            current = 0
            seen = 0
            if len(out) == size:
                return bytes(out)
    raise ValueError("image ended before payload was fully read")


def make_cover_image(path, min_payload_bytes, channel_count=3, bit_count=1):
    _validate_bit_count(bit_count)
    indexes = _channel_indexes(channel_count)
    bits_needed = (HEADER_SIZE + min_payload_bytes) * 8
    pixels_needed = math.ceil(bits_needed / (len(indexes) * bit_count))
    side = max(128, math.ceil(math.sqrt(pixels_needed)))
    image = Image.new("RGB", (side, side))
    pixels = image.load()
    for y in range(side):
        for x in range(side):
            r = (37 + x * 3 + y * 5) % 256
            g = (83 + x * 7 + y * 2) % 256
            b = (151 + x * 5 + y * 11) % 256
            pixels[x, y] = (r, g, b)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
