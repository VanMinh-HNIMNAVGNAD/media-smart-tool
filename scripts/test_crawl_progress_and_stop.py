"""
Quét tài khoản Facebook "không ra gì" (12/2026): gallery-dl mở từng trang ảnh một
(1-2 giây mỗi ảnh) nên lượt quét dài trông như bị treo, bấm Hủy thì mất sạch.

  1. Facebook: dừng gallery-dl ngay khi đủ số bài người dùng chọn, không quét dư gấp 5
     lần như nền tảng khác (thứ tự ảnh trong bài: xem test_facebook_post_order.py).
  2. Đang quét phải báo số tệp đã tìm thấy.
  3. Lệnh `stop` kết thúc sớm lượt quét và GIỮ phần đã quét; `cancel` vẫn bỏ hết.

Chạy offline với gallery-dl giả in từng dòng JSON như `output.jsonl` thật.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time

import pytest

from core import cancellation
from core.extractors.gallery import GalleryDlExtractor

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(PROJECT_ROOT, "core", "extractor_cli.py")
FB_PHOTOS = "https://www.facebook.com/nguoidung/photos"

# In mục tài khoản + FAKE_FAST ảnh ngay lập tức rồi "treo" như đang tải trang kế tiếp
FAKE_GALLERY_DL = """#!{python}
import json, os, sys, time
open(os.environ["FAKE_ARGS"], "a").write(json.dumps(sys.argv[1:]) + "\\n")
def out(x):
    print(json.dumps(x), flush=True)
fast = int(os.environ.get("FAKE_FAST", "3"))
meta = {{"category": "facebook", "username": "Người Dùng"}}
if fast:
    out([2, meta])
for i in range(1, fast + 1):
    out([3, f"https://scontent.xx.fbcdn.net/v/{{i}}.jpg", dict(meta, id=str(i), extension="jpg")])
time.sleep(float(os.environ.get("FAKE_HANG", "0")))
"""


@pytest.fixture
def fake_gdl(tmp_path, monkeypatch):
    path = tmp_path / "gallery-dl"
    path.write_text(FAKE_GALLERY_DL.format(python=sys.executable), encoding="utf-8")
    path.chmod(0o755)
    args_log = tmp_path / "args.jsonl"
    args_log.touch()
    monkeypatch.setenv("GALLERY_DL_PATH", str(path))
    monkeypatch.setenv("FAKE_ARGS", str(args_log))

    def runs():
        return [json.loads(line) for line in args_log.read_text().splitlines()]

    return runs


def _range_of(args):
    return args[args.index("--range") + 1]


# ── 1. Không quét dư ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("media_type", ["all", "image"])
def test_facebook_photos_fetches_exactly_the_requested_posts(monkeypatch, fake_gdl, media_type):
    monkeypatch.setenv("FAKE_FAST", "21")
    monkeypatch.setenv("FAKE_HANG", "60")  # quét tiếp sau bài 21 là treo
    started = time.monotonic()
    res = GalleryDlExtractor().crawl_profile(FB_PHOTOS, limit=20, media_type=media_type, browser="none")
    assert time.monotonic() - started < 10
    assert len(res.media) == 20


def test_facebook_range_stops_at_the_last_requested_post(monkeypatch, fake_gdl):
    monkeypatch.setenv("FAKE_FAST", "41")
    monkeypatch.setenv("FAKE_HANG", "60")
    started = time.monotonic()
    res = GalleryDlExtractor().crawl_profile(FB_PHOTOS, limit=11, browser="none", range_start=30, range_end=40)
    assert time.monotonic() - started < 10
    assert [m.url.rsplit("/", 1)[-1] for m in res.media] == [f"{i}.jpg" for i in range(30, 41)]


def test_platforms_with_many_files_per_post_keep_the_headroom(fake_gdl):
    GalleryDlExtractor().crawl_profile("https://www.tumblr.com/nguoidung", limit=20, browser="none")
    assert _range_of(fake_gdl()[0]) == "1-100"


# ── 2 + 3. Qua đúng giao thức IPC mà Rust dùng ───────────────────────────────

class Engine:
    def __init__(self):
        self.proc = subprocess.Popen(
            [sys.executable, CLI, "--stdin"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
        )
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(json.loads(line))

    def send(self, **req):
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()

    def until(self, match, timeout=15):
        """Đọc tới thông điệp khớp `match`; trả về (thông điệp đó, các thông điệp trước nó)."""
        seen, deadline = [], time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            assert left > 0, f"Không thấy thông điệp mong đợi, chỉ có: {seen}"
            try:
                msg = self.lines.get(timeout=left)
            except queue.Empty:
                continue
            if match(msg):
                return msg, seen
            seen.append(msg)

    def reply(self, req_id, timeout=15):
        return self.until(lambda m: m.get("id") == req_id and "event" not in m, timeout)

    def close(self):
        self.proc.kill()
        self.proc.wait()


@pytest.fixture
def engine(fake_gdl):
    eng = Engine()
    yield eng
    eng.close()


def _crawl(engine, req_id="c1", **extra):
    engine.send(id=req_id, action="crawl", url=FB_PHOTOS, limit=0, browser="none", **extra)


def _is_progress(msg):
    return msg.get("event") == "progress"


def test_running_crawl_reports_files_found_before_it_finishes(monkeypatch, fake_gdl):
    monkeypatch.setenv("FAKE_HANG", "60")
    eng = Engine()
    try:
        _crawl(eng)
        msg, before = eng.until(_is_progress)
        assert msg == {"id": "c1", "event": "progress", "files": 1}
        assert before == [], "tiến độ phải tới trong lúc gallery-dl còn đang chạy"
    finally:
        eng.close()


def test_stop_keeps_what_was_already_scanned(monkeypatch, fake_gdl):
    monkeypatch.setenv("FAKE_HANG", "60")
    eng = Engine()
    try:
        _crawl(eng)
        eng.until(_is_progress)
        time.sleep(0.5)  # để 3 dòng in sẵn vào hết ống dẫn
        started = time.monotonic()
        eng.send(id="s1", action="stop", target="c1")
        res, _ = eng.reply("c1")
        assert time.monotonic() - started < 5
        assert res["success"] is True, res
        assert len(res["data"]["media"]) == 3
        assert "đã dừng theo yêu cầu" in res["data"]["stats"]
        assert "hết thời gian" not in res["data"]["stats"]
        assert len(fake_gdl()) == 1, "đã dừng thì không được chạy thêm tiến trình nào"
    finally:
        eng.close()


def test_stop_with_nothing_scanned_yet_is_a_plain_cancel(monkeypatch, fake_gdl):
    monkeypatch.setenv("FAKE_HANG", "60")
    monkeypatch.setenv("FAKE_FAST", "0")
    eng = Engine()
    try:
        _crawl(eng)
        deadline = time.monotonic() + 10
        while not fake_gdl() and time.monotonic() < deadline:
            time.sleep(0.05)
        eng.send(id="s1", action="stop", target="c1")
        res, _ = eng.reply("c1")
        assert res["success"] is False and res.get("cancelled") is True, res
        assert len(fake_gdl()) == 1, "không được thử engine khác sau khi người dùng đã dừng"
    finally:
        eng.close()


def test_stop_arriving_before_the_crawl_starts_runs_nothing(engine, fake_gdl):
    engine.send(id="s1", action="stop", target="c1")
    _crawl(engine)
    res, _ = engine.reply("c1")
    assert res["success"] is False and res.get("cancelled") is True, res
    assert fake_gdl() == []


def test_cancel_still_discards_the_result(monkeypatch, fake_gdl):
    monkeypatch.setenv("FAKE_HANG", "60")
    eng = Engine()
    try:
        _crawl(eng)
        eng.until(_is_progress)
        eng.send(id="x1", action="cancel", target="c1")
        res, _ = eng.reply("c1")
        assert res["success"] is False and res.get("cancelled") is True
    finally:
        eng.close()


def test_normal_crawl_result_is_unchanged(engine):
    _crawl(engine)
    res, before = engine.reply("c1")
    assert res["success"] is True
    assert [m["url"].rsplit("/", 1)[-1] for m in res["data"]["media"]] == ["1.jpg", "2.jpg", "3.jpg"]
    assert "dừng" not in res["data"]["stats"]
    assert all(_is_progress(m) for m in before)


def test_a_broken_progress_listener_does_not_break_the_crawl(fake_gdl):
    def boom(_files):
        raise BrokenPipeError

    cancellation.begin_request("p1", on_progress=boom)
    try:
        res = GalleryDlExtractor().crawl_profile(FB_PHOTOS, limit=0, browser="none")
    finally:
        cancellation.end_request("p1")
    assert len(res.media) == 3
