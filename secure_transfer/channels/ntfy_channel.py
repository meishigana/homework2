import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .base import Channel, ChannelMessage


class NtfyChannel(Channel):
    name = "ntfy"

    def __init__(self, topic, server="https://ntfy.sh"):
        self.topic = topic
        self.server = server.rstrip("/")

    def publish(self, transfer_id, shard_index, payload):
        filename = f"{transfer_id}-{shard_index}.png"
        topic_url = f"{self.server}/{urllib.parse.quote(self.topic)}"
        url = f"{topic_url}?filename={urllib.parse.quote(filename)}"
        request = urllib.request.Request(
            url,
            data=payload,
            method="PUT",
            headers={"Title": transfer_id, "Tags": f"shard-{shard_index}"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()

    def collect(self, transfer_id, timeout):
        deadline = time.time() + timeout
        seen = {}
        while time.time() < deadline:
            url = (
                f"{self.server}/{urllib.parse.quote(self.topic)}/json"
                f"?poll=1&since=all"
            )
            try:
                with urllib.request.urlopen(url, timeout=20) as response:
                    for line in response:
                        if not line.strip():
                            continue
                        item = json.loads(line.decode("utf-8"))
                        title = item.get("title", "")
                        attachment = item.get("attachment") or {}
                        name = attachment.get("name", "")
                        if title != transfer_id or not name.startswith(transfer_id):
                            continue
                        index = int(name.removesuffix(".png").split("-")[-1])
                        download_url = attachment.get("url")
                        if not download_url:
                            continue
                        if download_url.startswith("/"):
                            download_url = self.server + download_url
                        with urllib.request.urlopen(download_url, timeout=30) as img:
                            seen[index] = ChannelMessage(
                                transfer_id, index, img.read()
                            )
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                pass
            if seen:
                break
            time.sleep(2)
        return list(seen.values())
