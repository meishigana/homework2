import argparse
from pathlib import Path

from .config import load_config, selected_channels
from .fragment import split_payload
from .stego_lsb import embed_bytes, make_cover_image, required_capacity_bytes


def main():
    args = parse_args()
    parser = load_config(args.config)
    channels = selected_channels(parser, args.channels)
    data = Path(args.input).read_bytes()
    transfer_id, shards = split_payload(data, args.transfer_id, len(channels))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"transfer_id={transfer_id}")
    print(f"input_bytes={len(data)} channels={len(channels)}")
    for index, (channel, shard) in enumerate(zip(channels, shards)):
        cover_path = out_dir / f"cover-{index}.png"
        stego_path = out_dir / f"stego-{transfer_id}-{index}.png"
        existing_cover = Path(args.cover) if args.cover else cover_path
        if not existing_cover.exists():
            make_cover_image(
                existing_cover,
                len(shard),
                args.channel_count,
                args.bit_count,
            )
        capacity = required_capacity_bytes(
            existing_cover,
            args.channel_count,
            args.bit_count,
        )
        if capacity < len(shard):
            make_cover_image(
                cover_path,
                len(shard),
                args.channel_count,
                args.bit_count,
            )
            existing_cover = cover_path
        embed_bytes(
            shard,
            existing_cover,
            stego_path,
            channel_count=args.channel_count,
            bit_count=args.bit_count,
        )
        payload = stego_path.read_bytes()
        channel.publish(transfer_id, index, payload)
        print(
            f"sent shard={index}/{len(shards)} channel={channel.name} "
            f"image={stego_path} bytes={len(payload)}"
        )


def parse_args():
    parser = argparse.ArgumentParser(description="send hidden fragments")
    parser.add_argument("--input", required=True, help="file to transfer")
    parser.add_argument("--config", default="config.ini")
    parser.add_argument("--cover", help="optional cover image")
    parser.add_argument("--out-dir", default="output")
    parser.add_argument("--transfer-id")
    parser.add_argument("--channels", nargs="+", help="config sections to use")
    parser.add_argument("--channel-count", type=int, default=3)
    parser.add_argument("--bit-count", type=int, default=1)
    return parser.parse_args()


if __name__ == "__main__":
    main()
