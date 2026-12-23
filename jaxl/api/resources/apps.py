"""
Copyright (c) 2010-present by Jaxl Innovations Private Limited.

All rights reserved.

Redistribution and use in source and binary forms,
with or without modification, is strictly prohibited.
"""

import argparse
import asyncio
import base64
import importlib
import json
import logging
import os
import shutil
import sys
import tempfile
import uuid
import warnings
import wave
from typing import TYPE_CHECKING, Any, Dict, List, Optional, cast

from fastapi.websockets import WebSocketState
from starlette.websockets import WebSocketDisconnect

from jaxl.api.base import (
    HANDLER_RESPONSE,
    BaseJaxlApp,
    JaxlStreamMeta,
    JaxlStreamRequest,
    JaxlWebhookEvent,
    JaxlWebhookRequest,
    JaxlWebhookResponse,
)
from jaxl.api.client.models.call_tag_response import CallTagResponse
from jaxl.api.client.types import Response
from jaxl.api.resources.accounts import accounts_me
from jaxl.api.resources.calls import calls_ahangup, calls_atag_add
from jaxl.api.resources.silence import SilenceDetector


if TYPE_CHECKING:
    from fastapi import FastAPI


DUMMY_RESPONSE = JaxlWebhookResponse(prompt=[" . "], num_characters=0)

logger = logging.getLogger(__name__)

# BaseJaxlApp hooks that only ever fire over the `/stream/` websocket. An app
# overriding any of them expects a stream; if none opens, tell the developer
# (see `_warn_if_stream_never_opens`).
STREAMING_HANDLERS = (
    "on_stream_connect",
    "handle_speech_detection",
    "handle_audio_chunk",
    "handle_speech_chunks",
    "handle_speech_segment",
    "handle_transcription",
    "handle_stream_mark",
)
# How long after the SETUP webhook Jaxl normally takes to open `/stream/`
# (it opens it right after the setup response; seconds, generous for slow
# links and grout).
STREAM_OPEN_GRACE_S = 8.0


def streaming_handlers_overridden(app: BaseJaxlApp) -> List[str]:
    """Names of the streaming hooks this app implements (overrides)."""
    return [
        name
        for name in STREAMING_HANDLERS
        if getattr(type(app), name, None) is not getattr(BaseJaxlApp, name, None)
    ]

warnings.filterwarnings(
    "ignore",
    message="FP16 is not supported on CPU; using FP32 instead",
)
warnings.filterwarnings(
    "ignore",
    message="pkg_resources is deprecated as an API",
)


def _start_server(
    app: BaseJaxlApp,
    transcribe: bool = False,
    transcribe_model_size: str = "small",
    transcribe_language: str = "en",
    transcribe_device: str = "cpu",
    transcribe_temperature: float = 0.3,
    vad_aggressiveness: int = 2,
    vad_silence_frame_threshold: int = 12,
    vad_speech_frame_threshold: int = 5,
) -> "FastAPI":
    from fastapi import FastAPI, Request, WebSocket

    server = FastAPI()

    # Transcription tasks
    model: Optional["whisper.Whisper"] = None
    mlock = asyncio.Lock()
    ttasks: Dict[str, asyncio.Task[Dict[str, Any]]] = {}

    if transcribe:
        import whisper

        model = whisper.load_model(transcribe_model_size, device=transcribe_device)

    def _save_raw_audio_as_wav(slin16s: List[bytes]) -> str:
        """Stores raw chunks to a wav file on disk"""
        audio_data = b"".join(slin16s)
        # pylint: disable=consider-using-with
        wav_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        with wave.open(wav_file, "wb") as wf:
            # pylint: disable=no-member
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            wf.writeframes(audio_data)
        return wav_file.name

    async def _transcribe(slin16s: List[bytes]) -> Dict[str, Any]:
        assert model is not None
        wav_path: Optional[str] = None
        try:
            async with mlock:
                wav_path = _save_raw_audio_as_wav(slin16s)
                return cast(
                    Dict[str, Any],
                    model.transcribe(
                        audio=wav_path,
                        language=transcribe_language,
                        temperature=transcribe_temperature,
                    ),
                )
        finally:
            if wav_path:
                os.unlink(wav_path)

    async def _ttask_done_callback_async(
        req: JaxlStreamRequest,
        ttask: asyncio.Task[Dict[str, Any]],
        tsid: str,
    ) -> None:
        try:
            await app.handle_transcription(req, ttask.result(), len(ttasks) - 1)
        # pylint: disable=broad-exception-caught
        except Exception as exc:
            logger.warning(f"Transcription task failed: {exc}")
        finally:
            del ttasks[tsid]

    def _ttask_done_callback(
        req: JaxlStreamRequest,
        task: asyncio.Task[Dict[str, Any]],
        tsid: str,
    ) -> None:
        asyncio.create_task(_ttask_done_callback_async(req, task, tsid))

    wss: Dict[int, WebSocket] = {}

    async def _add_tag(
        call_id: int, tag: str, rationale: Optional[str] = None
    ) -> Response[CallTagResponse]:
        return await calls_atag_add(
            {"call_id": call_id, "tag": tag, "rationale": rationale}
        )

    async def _hangup(call_id: int) -> Response[Any]:
        return await calls_ahangup({"call_id": call_id})

    async def _clear_audio(call_id: int) -> bool:
        try:
            await wss[call_id].send_text(json.dumps({"event": "clear"}))
            return True
        # pylint: disable=broad-exception-caught
        except Exception as exc:
            logger.warning(f"⚠️ clear_audio failure: {exc}")
            return False

    async def _send_audio(call_id: int, slin16: bytes) -> bool:
        try:
            await wss[call_id].send_text(
                json.dumps(
                    {
                        "event": "media",
                        "media": {
                            "payload": base64.b64encode(slin16).decode("ascii"),
                        },
                    }
                )
            )
            return True
        # pylint: disable=broad-exception-caught
        except Exception as exc:
            logger.warning(f"⚠️ send_audio failure: {exc}")
            return False

    async def _send_mark(call_id: int, mark: str) -> bool:
        try:
            await wss[call_id].send_text(
                json.dumps(
                    {
                        "event": "mark",
                        "mark": {
                            "name": mark,
                        },
                    }
                )
            )
            return True
        # pylint: disable=broad-exception-caught
        except Exception as exc:
            logger.warning(f"⚠️ send_mark failure: {exc}")
            return False

    app.send_audio = _send_audio  # type: ignore[method-assign]
    app.clear_audio = _clear_audio  # type: ignore[method-assign]
    app.add_tag = _add_tag  # type: ignore[method-assign]
    app.hangup = _hangup  # type: ignore[method-assign]
    app.send_mark = _send_mark  # type: ignore[method-assign]

    streaming_handlers = streaming_handlers_overridden(app)

    async def _warn_if_stream_never_opens(call_id: int) -> None:
        """F-193 (2026-09-25): the #1 silent failure for new SDK users — the
        app implements streaming handlers, the webhook fires, and then
        nothing: no audio, no error. Cause: the IVR was registered as a
        plain webhook URL, so Jaxl never opens `/stream/` (that needs
        `?stream` in the IVR URL). Say so, loudly, once per call."""
        await asyncio.sleep(STREAM_OPEN_GRACE_S)
        if call_id in wss:
            return
        logger.warning(
            "⚠️ call#%s: your app implements %s but Jaxl never opened the "
            "/stream/ websocket for this call in %.0fs. Streaming needs a "
            "STREAMING webhook IVR — re-create it with `?stream` (or "
            "`?stream&conv` for conversational apps) in the URL, e.g. "
            "`jaxl ivrs create --message \"https://<host>/webhook/?stream\"`.",
            call_id,
            ", ".join(streaming_handlers),
            STREAM_OPEN_GRACE_S,
        )

    @server.api_route(
        "/webhook/",
        methods=["POST", "DELETE"],
        response_model=HANDLER_RESPONSE,
    )
    async def webhook(req: JaxlWebhookRequest, request: Request) -> HANDLER_RESPONSE:
        """Jaxl Webhook IVR Endpoint."""
        response: HANDLER_RESPONSE = None
        if req.event == JaxlWebhookEvent.SETUP:
            assert request.method == "POST"
            if req.state is None:
                response = await app.handle_configure(req)
                if response is None:
                    # Configure event is used to prewarm TTS for your IVR.
                    # But its not absolutely essential to prewarm if you wish to do so.
                    # Mock dummy response for now, allowing module developers
                    # to not override handle_teardown if they wish not to use it.
                    response = DUMMY_RESPONSE
            elif req.data:
                response = await app.handle_user_data(req)
            else:
                if streaming_handlers and req.state.call_id not in wss:
                    asyncio.get_running_loop().create_task(
                        _warn_if_stream_never_opens(req.state.call_id)
                    )
                response = await app.handle_setup(req)
        elif req.event == JaxlWebhookEvent.OPTION:
            assert request.method == "POST"
            if req.data:
                response = await app.handle_user_data(req)
            else:
                response = await app.handle_option(req)
        elif req.event == JaxlWebhookEvent.TEARDOWN:
            assert request.method == "DELETE"
            response = await app.handle_teardown(req)
            if response is None:
                # Teardown request doesn't really expect any response,
                # atleast currently its not even being processed at Jaxl servers.
                # Just mock a dummy response for now, allowing module developers
                # to not override handle_teardown if they wish not to use it.
                response = DUMMY_RESPONSE
        elif req.event == JaxlWebhookEvent.MARK:
            assert request.method == "POST"
            response = await app.handle_mark(req)
        if response is not None:
            return response
        # logger.warning(f"Unhandled event {req.event} or handler returned None")
        return None

    @server.websocket("/stream/")
    async def stream(ws: WebSocket) -> None:
        """Jaxl Streaming Unidirectional Websockets Endpoint."""
        _ivr_id = ws.query_params.get("ivr_id")
        _state = ws.query_params.get("state")
        _call_id = ws.query_params.get("call_id")
        # Exactly ONE of `state` (legacy: the full webhook-state blob,
        # base64-encoded into the websocket URL) or `call_id` (slim
        # form: only the call identity rides the URL; the full state
        # travels via the SETUP webhook) must be present — never both,
        # never neither.
        if _ivr_id is None or (_state is None) == (_call_id is None):
            await ws.close(code=1008)
            return

        ivr_id = int(_ivr_id)
        if _state is not None:
            state = json.loads(base64.urlsafe_b64decode(_state))
            call_id = int(state["call_id"])
        else:
            state = None
            call_id = int(_call_id)  # type: ignore[arg-type]

        # Speech detector, Speech state & Segment buffer
        sdetector = SilenceDetector(
            aggressiveness=vad_aggressiveness,
            silence_frame_threshold=vad_silence_frame_threshold,
            speech_frame_threshold=vad_speech_frame_threshold,
        )
        speaking: bool = False
        slin16s: List[bytes] = []

        await ws.accept()
        wss[call_id] = ws

        # pylint: disable=too-many-nested-blocks
        try:
            await app.on_stream_connect(call_id)
        except BaseException:
            if wss.get(call_id) is ws:
                del wss[call_id]
            raise
        try:
            while True:
                try:
                    raw = await ws.receive_text()
                except (WebSocketDisconnect, RuntimeError):
                    # The socket is already gone: a clean client disconnect,
                    # or a RuntimeError ("WebSocket is not connected") when the
                    # call was torn down from another task and that close raced
                    # this receive loop. Either way there is nothing more to
                    # read — exit cleanly. (Scoped to the receive so a genuine
                    # error in a handler below still surfaces.)
                    break
                if wss.get(call_id) is not ws:
                    # Superseded by a replacement stream for the same call_id;
                    # ignore late inbound frames so old audio/marks cannot leak
                    # into the active stream.
                    continue
                data = json.loads(raw)
                ev = data["event"]
                if ev == "media":
                    req = JaxlStreamRequest(pk=ivr_id, state=state, call_id=call_id)
                    slin16 = base64.b64decode(data[ev]["payload"])
                    # Optional per-packet metadata (e.g. speaker attribution)
                    _meta = data[ev].get("meta")
                    meta = JaxlStreamMeta(**_meta) if _meta else None
                    # Invoke audio chunk handlers
                    await app.handle_audio_chunk(req, slin16, meta=meta)
                    # Detect start/end of speech
                    change = sdetector.process(slin16)
                    # Manage speech segments
                    if change is True:
                        speaking = change
                        await app.handle_speech_detection(call_id, speaking)
                        # Pull the detector's preroll — this contains the
                        # trigger frames (the `speech_frame_threshold` speech
                        # frames that fired speech-start) plus a few earlier
                        # frames for consonant-onset context. Forwarding
                        # this preroll fixes the head-clipping bug where
                        # short utterances ("haan", "ji") were truncated.
                        preroll_bytes = sdetector.consume_preroll()
                        if preroll_bytes:
                            preroll_chunks = [preroll_bytes]
                            slin16s.extend(preroll_chunks)
                            await app.handle_speech_chunks(req, preroll_chunks)
                    elif change is False:
                        speaking = change
                        await app.handle_speech_detection(call_id, speaking)
                        if len(slin16s) > 0:
                            # Invoke speech segment handlers
                            await app.handle_speech_segment(req, slin16s)
                            if model:
                                tsid = uuid.uuid4().hex
                                ttask = asyncio.create_task(_transcribe(slin16s))
                                ttasks[tsid] = ttask
                                ttask.add_done_callback(
                                    lambda task: _ttask_done_callback(
                                        req,
                                        task,
                                        tsid,
                                    )
                                )
                        slin16s = []
                    else:
                        assert change is None
                        if speaking is True:
                            # Forward EVERY chunk during an active speech
                            # segment — including frames webrtcvad flagged
                            # as not-speech. Inter-word silences (e.g.
                            # between "haan" and "maam") are part of the
                            # utterance and dropping them corrupts prosody
                            # and confuses downstream ASR.
                            await app.handle_speech_chunks(req, [slin16])
                            slin16s.append(slin16)
                        else:
                            assert speaking is False
                elif ev == "handoff":
                    await app.handle_handoff(
                        call_id,
                        int(data[ev]["call_id"]),
                        str(data[ev]["status"]),
                    )
                elif ev == "mark":
                    # Echo envelope is {"event": "mark", "mark": {"name": ...}}
                    await app.handle_stream_mark(
                        call_id, str(data[ev]["name"])
                    )
                elif ev == "connected":
                    pass
                else:
                    logger.warning(f"UNHANDLED STREAMING EVENT {ev}")
        except WebSocketDisconnect:
            pass
        finally:
            try:
                if wss.get(call_id) is ws:
                    del wss[call_id]
                if ws.client_state != WebSocketState.DISCONNECTED:
                    try:
                        await ws.close()
                    except RuntimeError:
                        # Already closing / closed (e.g. teardown closed it
                        # from another task) — "Cannot call send once a close
                        # message has been sent." Nothing to do.
                        pass
            finally:
                await app.on_stream_disconnect(call_id)

    async def _on_startup() -> None:
        """Give the app its ONE pre-traffic moment with a live event
        loop. The app object is constructed synchronously before the
        server starts, so `__init__` cannot schedule background work —
        this is where a pool/cache/client warm-up belongs. Guarded: a
        slow or failing warm-up must never stop the server serving."""
        try:
            await app.on_startup()
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.exception(f"on_startup failed, continuing: {exc!r}")

    async def _on_shutdown() -> None:
        try:
            await app.on_shutdown()
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.exception(f"on_shutdown failed, continuing: {exc!r}")

    server.add_event_handler("startup", _on_startup)
    server.add_event_handler("shutdown", _on_shutdown)

    for config, func in app.api_routes():
        server.add_api_route(
            path=config[0],
            methods=config[1],
            response_model=config[2],
            endpoint=func,
        )

    for path, wfunc in app.websocket_routes():
        server.add_websocket_route(path, wfunc)

    return server


def _load_app(dotted_path: str) -> BaseJaxlApp:
    module_name, class_name = dotted_path.split(":")
    module = importlib.import_module(module_name)
    app_cls = getattr(module, class_name)
    return cast(BaseJaxlApp, app_cls())


def apps_run(args: Dict[str, Any]) -> str:
    account = accounts_me()
    if account.status_code != 200:
        raise ValueError("Unable to authenticate")

    if args["transcribe"]:
        # Ensure ffmpeg is in path
        name = "ffmpeg"
        if shutil.which(name) is None:
            sys.exit(
                f"❌ {name} not found. Please install {name} and ensure it's in your PATH."
            )

    app = _start_server(
        _load_app(args["app"]),
        transcribe=args["transcribe"],
        transcribe_model_size=args["transcribe_model_size"],
        transcribe_language=args["transcribe_language"],
        transcribe_device=args["transcribe_device"],
        vad_aggressiveness=args["vad_aggressiveness"],
        vad_silence_frame_threshold=args["vad_silence_frame_threshold"],
        vad_speech_frame_threshold=args["vad_speech_frame_threshold"],
    )

    import uvicorn

    uvicorn.run(
        app,
        host=args["host"],
        port=args["port"],
        http="httptools",
        ws="wsproto",
    )

    return "Bbye"


def _subparser(parser: argparse.ArgumentParser) -> None:
    """Manage Apps for Webhooks and Streaming audio/speech/transcriptions."""
    subparsers = parser.add_subparsers(dest="action", required=True)

    # run
    apps_run_parser = subparsers.add_parser(
        "run",
        help="Run Jaxl SDK App for webhooks and streams",
    )
    apps_run_parser.add_argument(
        "--app",
        help="Dotted path to Jaxl SDK App module to run e.g. examples.app:JaxlApp",
    )
    apps_run_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Defaults to 127.0.0.1",
    )
    apps_run_parser.add_argument(
        "--port",
        type=int,
        default=9919,
        help="Defaults to 9919",
    )
    apps_run_parser.add_argument(
        "--transcribe",
        action="store_true",
        required=False,
        help="This flag is required to enable realtime transcription pipeline",
    )
    apps_run_parser.add_argument(
        "--transcribe-model-size",
        type=str,
        default="small",
        help="Options are: tiny, base, small, medium, large",
    )
    apps_run_parser.add_argument(
        "--transcribe-language",
        type=str,
        default="en",
        help="Options are: auto, ar, bg, bn, cs, da, de, el, en, es, et, fi, fil, "
        "fr, gu, he, hi, hr, hu, id, it, ja, kn, ko, lt, lv, ml, mr, nl, no, "
        "pa, pl, pt, ro, ru, sk, sl, sr, sv, ta, te, th, tr, uk, ur, vi, zh",
    )
    apps_run_parser.add_argument(
        "--transcribe-device",
        type=str,
        default="cpu",
        help="Options are: auto, cpu, cuda, cuda:N, mps",
    )
    apps_run_parser.add_argument(
        "--vad-aggressiveness",
        type=int,
        default=2,
        help="VAD Aggressiveness",
    )
    apps_run_parser.add_argument(
        "--vad-silence-frame-threshold",
        type=int,
        default=12,
        help="Number of 20ms frames of silence before silence detection is triggered",
    )
    apps_run_parser.add_argument(
        "--vad-speech-frame-threshold",
        type=int,
        default=5,
        help="Number of 20ms frames of speech before speech detection is triggered",
    )
    apps_run_parser.set_defaults(
        func=apps_run,
        _arg_keys=[
            "app",
            "host",
            "port",
            "transcribe",
            "transcribe_model_size",
            "transcribe_language",
            "transcribe_device",
            "vad_aggressiveness",
            "vad_silence_frame_threshold",
            "vad_speech_frame_threshold",
        ],
    )


class JaxlAppsSDK:
    # pylint: disable=no-self-use
    def run(self, **kwargs: Any) -> str:
        return apps_run(kwargs)
