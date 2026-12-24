"""In-memory Server-Sent Events (SSE) broadcaster for active Webprobe ai scans."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable


@dataclass
class _ScanChannel:
    history: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=120))
    subscribers: set[asyncio.Queue[dict[str, Any]]] = field(default_factory=set)
    sequence: int = 0
    terminal: bool = False


class ScanEventBus:
    """Lightweight asyncio pub/sub bus for scan progress, findings, and status updates."""

    def __init__(self, max_retained_channels: int = 30) -> None:
        self._channels: dict[str, _ScanChannel] = {}
        self._max_retained_channels = max_retained_channels

    def _get_or_create(self, scan_id: str) -> _ScanChannel:
        channel = self._channels.get(scan_id)
        if channel is None:
            while len(self._channels) >= self._max_retained_channels:
                oldest = next(iter(self._channels))
                self._channels.pop(oldest, None)
            channel = _ScanChannel()
            self._channels[scan_id] = channel
        return channel

    def publish(self, scan_id: str, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        channel = self._get_or_create(scan_id)
        channel.sequence += 1
        event = {
            "id": channel.sequence,
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        channel.history.append(event)
        if event_type in ("scan_completed", "scan_failed", "scan_cancelled"):
            channel.terminal = True

        for queue in list(channel.subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass
        return event

    def subscribe(
        self, scan_id: str
    ) -> tuple[list[dict[str, Any]], asyncio.Queue[dict[str, Any]], bool, Callable[[], None]]:
        channel = self._get_or_create(scan_id)
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=120)
        channel.subscribers.add(queue)
        snapshot = list(channel.history)
        is_terminal = channel.terminal

        def unsubscribe() -> None:
            ch = self._channels.get(scan_id)
            if ch is not None:
                ch.subscribers.discard(queue)

        return snapshot, queue, is_terminal, unsubscribe

    def clear_scan(self, scan_id: str) -> None:
        self._channels.pop(scan_id, None)


scan_event_bus = ScanEventBus()
