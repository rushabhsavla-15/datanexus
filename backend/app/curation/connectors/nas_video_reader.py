"""Decode NAS HEVC recordings with the system FFmpeg and retain their timestamps."""

import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread

import numpy as np

from app.core.exceptions import FatalConnectorError


_PTS = re.compile(rb"\bpts_time:([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s")


def open_hevc_reader(path: Path):
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,width,height,avg_frame_rate,r_frame_rate,duration,nb_frames",
             "-of", "json", str(path)],
            check=True, capture_output=True, timeout=15,
        )
        stream = json.loads(probe.stdout)["streams"][0]
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None
    if stream.get("codec_name") != "hevc":
        return None
    return HevcReader(path, stream)


def _number(value, cast):
    try:
        return cast(value)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0


class HevcReader:
    def __init__(self, path: Path, stream: dict):
        self.fps = float(_number(stream.get("avg_frame_rate"), Fraction)
                         or _number(stream.get("r_frame_rate"), Fraction) or 25)
        self.duration = _number(stream.get("duration"), float)
        self.expected_frames = _number(stream.get("nb_frames"), int)
        self.shape = (stream["height"], stream["width"], 3)
        self.frame_bytes = self.shape[0] * self.shape[1] * self.shape[2]
        self.timestamp = None
        self._timestamps = SimpleQueue()
        self._process = subprocess.Popen(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-nostats",
             "-threads", "3", "-filter_threads", "1", "-noautorotate", "-i", str(path),
             "-map", "0:v:0", "-vf", "showinfo", "-fps_mode", "passthrough",
             "-threads", "1", "-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self._reader = Thread(target=self._read_timestamps, daemon=True)
        self._reader.start()

    def _read_timestamps(self):
        try:
            for line in self._process.stderr:
                if b"showinfo" in line and b" pts_time:" in line:
                    match = _PTS.search(line)
                    self._timestamps.put(float(match[1]) if match else None)
        finally:
            self._timestamps.put(None)

    def read(self):
        raw = self._process.stdout.read(self.frame_bytes)
        if not raw:
            if self._process.wait(timeout=10):
                raise FatalConnectorError("FFmpeg could not finish decoding this HEVC video.")
            return False, None
        if len(raw) != self.frame_bytes:
            raise FatalConnectorError("FFmpeg returned an incomplete HEVC frame.")
        try:
            self.timestamp = self._timestamps.get(timeout=10)
        except Empty as exc:
            raise FatalConnectorError("FFmpeg did not return frame timestamps.") from exc
        return True, np.frombuffer(raw, dtype=np.uint8).reshape(self.shape)

    def release(self):
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
        self._reader.join(timeout=5)
        self._process.stdout.close()
        self._process.stderr.close()
