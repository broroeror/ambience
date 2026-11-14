"""What the lights listen to. Mono float32 at 48 kHz, kept in a short ring buffer the music
analyser reads from. Three kinds of source (the `source` string, saved in sync.json):

- "default"        everything you hear: the monitor of the default output.
- "device:<name>"  one PulseAudio/PipeWire source: another output's monitor, or an input
                   (an audio interface, a microphone).
- "app:<name>"     one application (its `application.name`), e.g. "Spotify" or "vesktop".
                   PipeWire keeps each app's sound as its own stream; we listen to those
                   streams directly, so the app still plays normally. Apps open new streams
                   per song/tab/call, so we follow the NAME: every matching stream that is
                   PLAYING is listened to and summed, and the set is re-checked every ~1.5 s.
                   Paused ("corked") streams are skipped: pipewiresrc waits forever for one
                   to start, which once froze the whole sync process (a paused Zen tab).
                   With none playing the analyser hears silence (the lights' quiet glow).

No permission dialog in any case.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

import numpy as np  # noqa: E402

RATE = 48000
KEEP = 8192          # ~170 ms of history: enough for a 4096-point FFT with overlap


class AudioCaptureError(RuntimeError):
    pass


def _set_state_later(pipe, state) -> None:
    """Change a per-app pipeline's state without waiting for it. pipewiresrc can block a
    state change indefinitely (a stream that pauses mid-change); that must cost at most a
    stuck background thread, never a frozen sync process."""
    threading.Thread(target=pipe.set_state, args=(state,), name="ambience-gst-state", daemon=True).start()


def list_sources() -> list[dict]:
    """What can be listened to right now: [{id, name, kind}], kind = default/app/output/input."""
    out = [{"id": "default", "name": "Everything you hear", "kind": "default"}]

    def pactl(*args):
        try:
            return json.loads(subprocess.run(["pactl", "-f", "json", *args], capture_output=True,
                                             text=True, timeout=3).stdout or "[]")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return []

    apps = sorted({(si.get("properties") or {}).get("application.name") or ""
                   for si in pactl("list", "sink-inputs")} - {""}, key=str.lower)
    out += [{"id": "app:" + a, "name": a[:1].upper() + a[1:], "kind": "app"} for a in apps]
    try:
        default_sink = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True,
                                      timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        default_sink = ""
    for src in pactl("list", "sources"):
        name, desc = src.get("name", ""), src.get("description", "")
        if name.endswith(".monitor"):
            if name[:-len(".monitor")] != default_sink:       # the default one is "Everything"
                out.append({"id": "device:" + name, "name": desc.removeprefix("Monitor of "), "kind": "output"})
        else:
            out.append({"id": "device:" + name, "name": desc, "kind": "input"})
    return out


class AudioCapture:
    def __init__(self, source: str = "default"):
        self.source = source or "default"
        self.device = self.source[len("device:"):] if self.source.startswith("device:") else "@DEFAULT_MONITOR@"
        self.app = self.source[len("app:"):] if self.source.startswith("app:") else ""
        self._streams: dict[int, list] = {}     # app mode: serial → [pipeline, ring, last-sample time]
        self._watch: threading.Thread | None = None
        self._stopping = threading.Event()
        self._buf = np.zeros(KEEP, np.float32)
        self._count = 0
        self._lock = threading.Lock()
        self._pipeline = None
        self.error = ""

    def start(self) -> None:
        Gst.init(None)
        if self.app:
            self._watch = threading.Thread(target=self._follow_app, name="ambience-app-audio", daemon=True)
            self._watch.start()
            return
        desc = (f"pulsesrc device={self.device} client-name=Ambience "
                "! audioconvert ! audioresample "
                f"! audio/x-raw,format=F32LE,channels=1,rate={RATE} "
                "! appsink name=sink emit-signals=true sync=false max-buffers=4 drop=true")
        try:
            self._pipeline = Gst.parse_launch(desc)
        except Exception as e:  # noqa: BLE001
            raise AudioCaptureError(f"audio pipeline failed: {e}") from e
        self._pipeline.get_by_name("sink").connect("new-sample", self._on_sample)
        if self._pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise AudioCaptureError("couldn't listen to the sound output (is PipeWire running?)")

    def latest(self) -> tuple[np.ndarray, int]:
        """(the newest KEEP samples, block counter)."""
        with self._lock:
            if not self.app:
                return self._buf.copy(), self._count
            # app mode: the sum of the app's streams that played in the last 0.3 s
            now, mix = time.monotonic(), np.zeros(KEEP, np.float32)
            for _pipe, ring, seen in self._streams.values():
                if now - seen[0] < 0.3:
                    mix += ring[0]
            return mix, self._count

    def stop(self) -> None:
        self._stopping.set()
        with self._lock:
            streams, self._streams = list(self._streams.values()), {}
        for pipe, _ring, _seen in streams:
            _set_state_later(pipe, Gst.State.NULL)
        if self._pipeline is not None:
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None

    def _on_sample(self, sink):
        smp = sink.emit("pull-sample")
        buf = smp.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if ok:
            try:
                a = np.frombuffer(info.data, np.float32)
                with self._lock:
                    n = min(len(a), KEEP)
                    self._buf = np.concatenate([self._buf[n:], a[-n:]])
                    self._count += 1
            finally:
                buf.unmap(info)
        return Gst.FlowReturn.OK

    # --- one app: follow its streams ---------------------------------------------------
    def _follow_app(self) -> None:
        while not self._stopping.is_set():
            try:
                out = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True,
                                     text=True, timeout=3).stdout
                serials = {int(si["index"]) for si in json.loads(out or "[]")
                           if (si.get("properties") or {}).get("application.name") == self.app
                           and not si.get("corked")}
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
                serials = set(self._streams)
            with self._lock:
                gone = [self._streams.pop(sr) for sr in list(self._streams) if sr not in serials]
                new = serials - set(self._streams)
            for pipe, _ring, _seen in gone:
                _set_state_later(pipe, Gst.State.NULL)
            for serial in new:
                self._open_stream(serial)
            self._stopping.wait(1.5)

    def _open_stream(self, serial: int) -> None:
        desc = (f"pipewiresrc target-object={serial} client-name=Ambience "
                "! audioconvert ! audioresample "
                f"! audio/x-raw,format=F32LE,channels=1,rate={RATE} "
                "! appsink name=sink emit-signals=true sync=false max-buffers=4 drop=true")
        try:
            pipe = Gst.parse_launch(desc)
        except Exception as e:  # noqa: BLE001
            self.error = f"couldn't listen to {self.app}: {e}"
            return
        ring, seen = [np.zeros(KEEP, np.float32)], [0.0]

        def on_sample(sink):
            smp = sink.emit("pull-sample")
            buf = smp.get_buffer()
            ok, info = buf.map(Gst.MapFlags.READ)
            if ok:
                try:
                    a = np.frombuffer(info.data, np.float32)
                    n = min(len(a), KEEP)
                    with self._lock:
                        ring[0] = np.concatenate([ring[0][n:], a[-n:]])
                        seen[0] = time.monotonic()
                        self._count += 1
                finally:
                    buf.unmap(info)
            return Gst.FlowReturn.OK

        pipe.get_by_name("sink").connect("new-sample", on_sample)
        with self._lock:
            if self._stopping.is_set():
                return
            self._streams[serial] = [pipe, ring, seen]
        _set_state_later(pipe, Gst.State.PLAYING)
