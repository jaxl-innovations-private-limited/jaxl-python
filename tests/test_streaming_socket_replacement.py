"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import asyncio
import base64
import json
import unittest
from typing import Any, List, Optional
from unittest.mock import patch

from starlette.websockets import WebSocketDisconnect, WebSocketState

from jaxl.api.base import BaseJaxlApp, JaxlStreamMeta, JaxlStreamRequest
from jaxl.api.resources import apps as apps_mod


class _DummySilenceDetector:
    def __init__(self, **_: Any) -> None:
        pass

    def process(self, _: bytes) -> None:
        return None


class _FakeWebSocket:
    def __init__(self, call_id: int) -> None:
        self.query_params = {"ivr_id": "1", "call_id": str(call_id)}
        self.client_state = WebSocketState.CONNECTING
        self.inbox: "asyncio.Queue[Optional[str]]" = asyncio.Queue()
        self.sent: List[str] = []
        self.reading = asyncio.Event()

    async def accept(self) -> None:
        self.client_state = WebSocketState.CONNECTED

    async def receive_text(self) -> str:
        self.reading.set()
        item = await self.inbox.get()
        if item is None:
            raise WebSocketDisconnect(code=1000)
        return item

    async def send_text(self, text: str) -> None:
        self.sent.append(text)

    async def close(self, code: int = 1000) -> None:
        self.client_state = WebSocketState.DISCONNECTED
        await self.inbox.put(None)

    async def push_json(self, payload: dict[str, Any]) -> None:
        self.reading.clear()
        await self.inbox.put(json.dumps(payload))
        await asyncio.wait_for(self.reading.wait(), timeout=2.0)


class _RecordingStreamApp(BaseJaxlApp):
    def __init__(self, *, block_first_connect: bool = False) -> None:
        self.connects: List[int] = []
        self.disconnects: List[int] = []
        self.chunks: List[bytes] = []
        self.marks: List[str] = []
        self._block_first_connect = block_first_connect
        self.connect_entered = asyncio.Event()

    async def on_stream_connect(self, call_id: int) -> None:
        self.connects.append(call_id)
        if self._block_first_connect:
            self._block_first_connect = False
            self.connect_entered.set()
            await asyncio.Event().wait()

    async def on_stream_disconnect(self, call_id: int) -> None:
        self.disconnects.append(call_id)

    async def handle_audio_chunk(
        self,
        req: JaxlStreamRequest,
        slin16: bytes,
        meta: Optional[JaxlStreamMeta] = None,
    ) -> None:
        self.chunks.append(slin16)

    async def handle_stream_mark(self, call_id: int, name: str) -> None:
        self.marks.append(name)


class TestStreamingSocketReplacement(unittest.IsolatedAsyncioTestCase):
    async def test_replaced_socket_cannot_drop_outbound_or_leak_inbound(self) -> None:
        app = _RecordingStreamApp()
        with patch.object(apps_mod, "SilenceDetector", _DummySilenceDetector):
            server = apps_mod._start_server(app)
            stream = next(r.endpoint for r in server.routes if r.path == "/stream/")
            old, new = _FakeWebSocket(901), _FakeWebSocket(901)
            t_old = asyncio.create_task(stream(old))
            await asyncio.wait_for(old.reading.wait(), timeout=2.0)
            t_new = asyncio.create_task(stream(new))
            await asyncio.wait_for(new.reading.wait(), timeout=2.0)

            # Late media & mark frames on the superseded socket must be ignored.
            await old.push_json(
                {
                    "event": "media",
                    "media": {"payload": base64.b64encode(b"OLD").decode()},
                }
            )
            await old.push_json({"event": "mark", "mark": {"name": "stale-mark"}})

            # Active replacement socket still receives inbound & outbound traffic.
            await new.push_json(
                {
                    "event": "media",
                    "media": {"payload": base64.b64encode(b"NEW").decode()},
                }
            )
            await new.push_json({"event": "mark", "mark": {"name": "live-mark"}})
            self.assertTrue(await app.send_audio(901, b"before"))

            # Closing the old socket must NOT delete the replacement from wss,
            # while still firing its balanced on_stream_disconnect.
            await old.close()
            await asyncio.wait_for(t_old, timeout=2.0)
            self.assertTrue(await app.send_audio(901, b"after"))
            self.assertEqual(len(new.sent), 2)
            self.assertEqual(app.chunks, [b"NEW"])
            self.assertEqual(app.marks, ["live-mark"])
            self.assertEqual(app.connects, [901, 901])
            self.assertEqual(app.disconnects, [901])

            # Closing the replacement socket finishes cleanup cleanly.
            await new.close()
            await asyncio.wait_for(t_new, timeout=2.0)
            self.assertFalse(await app.send_audio(901, b"gone"))
            self.assertEqual(app.disconnects, [901, 901])

    async def test_cancelled_connect_does_not_delete_sibling_replacement(self) -> None:
        app = _RecordingStreamApp(block_first_connect=True)
        with patch.object(apps_mod, "SilenceDetector", _DummySilenceDetector):
            server = apps_mod._start_server(app)
            stream = next(r.endpoint for r in server.routes if r.path == "/stream/")
            old, new = _FakeWebSocket(902), _FakeWebSocket(902)
            t_old = asyncio.create_task(stream(old))
            await asyncio.wait_for(app.connect_entered.wait(), timeout=2.0)
            t_new = asyncio.create_task(stream(new))
            await asyncio.wait_for(new.reading.wait(), timeout=2.0)

            t_old.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t_old

            self.assertTrue(await app.send_audio(902, b"still-alive"))
            self.assertEqual(len(new.sent), 1)
            self.assertEqual(app.disconnects, [])

            await new.close()
            await asyncio.wait_for(t_new, timeout=2.0)
            self.assertEqual(app.disconnects, [902])


if __name__ == "__main__":
    unittest.main()
