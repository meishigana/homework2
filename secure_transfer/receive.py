import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .config import load_config, selected_channels
from .fragment import restore_payload
from .stego_lsb import extract_bytes


def main():
    args = parse_args()
    parser = load_config(args.config)
    channels = selected_channels(parser, args.channels)
    inbox = Path(args.inbox)
    inbox.mkdir(parents=True, exist_ok=True)
    shards = {}

    with ThreadPoolExecutor(max_workers=len(channels)) as executor:
        tasks = {
            executor.submit(channel.collect, args.transfer_id, args.timeout): channel
            for channel in channels
        }
        results = []
        for task in as_completed(tasks):
            results.append((tasks[task], task.result()))

    for channel, messages in results:
        for message in messages:
            image_path = inbox / f"{message.transfer_id}-{message.shard_index}.png"
            image_path.write_bytes(message.payload)
            shard = extract_bytes(
                image_path,
                channel_count=args.channel_count,
                bit_count=args.bit_count,
            )
            shards[message.shard_index] = shard
            print(
                f"received shard={message.shard_index} channel={channel.name} "
                f"image={image_path}"
            )

    data = restore_payload([shards[index] for index in sorted(shards)])
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_bytes(data)
    print(f"restored output={args.output} bytes={len(data)}")


def parse_args():
    parser = argparse.ArgumentParser(description="receive hidden fragments")
    parser.add_argument("--transfer-id", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", default="config.ini")
    parser.add_argument("--inbox", default="output/inbox")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--channels", nargs="+", help="config sections to use")
    parser.add_argument("--channel-count", type=int, default=3)
    parser.add_argument("--bit-count", type=int)
    return parser.parse_args()


if __name__ == "__main__":
    main()
