"""
Quét tài khoản Facebook phải theo BÀI ĐĂNG, không theo album Ảnh (12/2026).

gallery-dl đi theo album Ảnh: các bài mới → cũ, nhưng ảnh trong một bài bị xáo so với
bài đăng thật. App gom ảnh cùng thời điểm đăng thành một bài rồi xếp theo trang bộ ảnh
của chính bài đó (`media/set/?set=pcb.<ID bài>`).

ID ảnh lấy từ một bài 18 ảnh có thật. Chạy offline với gallery-dl giả.
"""

import json
import sys
import time

import pytest

from core import cancellation
from core.extractors import facebook_posts
from core.extractors.gallery import GalleryDlExtractor

FB_PHOTOS = "https://www.facebook.com/nguoidung/photos"
POST_ID = "27371076575821115"
# Thứ tự gallery-dl trả về (album Ảnh) và thứ tự thật trong bài
ALBUM = ["27370781829183923", "27370781592517280", "27370781455850627", "27370780502517389", "27370779245850848"]
IN_POST = ["27370779245850848", "27370781592517280", "27370781455850627", "27370781829183923", "27370780502517389"]

# (id ảnh, ngày đăng): bài 1 ảnh → bài 5 ảnh → bài 1 ảnh → bài 2 ảnh
PHOTOS = (
    [("28195079726754125", "2026-08-17 13:40:27")]
    + [(pid, "2026-06-08 14:32:45") for pid in ALBUM]
    + [("26539099585685489", "2026-03-30 11:22:23")]
    + [("302", "2025-11-23 11:43:06"), ("301", "2025-11-23 11:43:06")]
)

FAKE = """#!{python}
import json, os, sys, time
open({log!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
for i, (pid, date) in enumerate(json.load(open({photos!r})), 1):
    print(json.dumps([3, "https://scontent.xx.fbcdn.net/v/%s.jpg" % pid, {{
        "category": "facebook", "subcategory": "photos", "id": pid, "date": date, "num": i,
        "user_id": "100", "username": "Người Dùng", "extension": "jpg"}}]), flush=True)
    time.sleep({delay})
time.sleep({hang})
"""


def _photo_page(post_id):
    return '"container_story":{"post_id":"%s","id":"x"}' % post_id


def _set_page(ids):
    return "".join('{"__typename":"Photo","image":{},"id":"%s","creation_story":{}}' % i for i in ids)


@pytest.fixture
def facebook(tmp_path, monkeypatch):
    """Dựng gallery-dl giả + trang Facebook giả; trả về danh sách trang đã mở."""
    opened = []
    pages = {
        "fbid=" + ALBUM[1]: _photo_page(POST_ID),
        "set=pcb." + POST_ID: _set_page(IN_POST),
        "fbid=301": _photo_page("900"),
        "set=pcb.900": _set_page(["301", "302"]),
    }

    def fetch(self, url):
        opened.append(url)
        return next((html for part, html in pages.items() if url.endswith(part)), "")

    monkeypatch.setattr(facebook_posts.FacebookPosts, "_fetch", fetch)

    def setup(photos=PHOTOS, delay=0.0, hang=0.0):
        data, log, path = tmp_path / "photos.json", tmp_path / "args", tmp_path / "gallery-dl"
        data.write_text(json.dumps(photos))
        path.write_text(FAKE.format(python=sys.executable, log=str(log), photos=str(data), delay=delay, hang=hang))
        path.chmod(0o755)
        monkeypatch.setenv("GALLERY_DL_PATH", str(path))
        return opened

    setup.pages = pages
    return setup


def _crawl(**kw):
    return GalleryDlExtractor().crawl_profile(FB_PHOTOS, browser="none", **{"limit": 0, **kw})


def _ids(res):
    return [m.url.rsplit("/", 1)[-1][:-4] for m in res.media]


@pytest.mark.parametrize("media_type", ["all", "image"])
def test_photos_follow_the_post_not_the_album(facebook, media_type):
    facebook()
    res = _crawl(media_type=media_type)
    assert _ids(res) == ["28195079726754125", *IN_POST, "26539099585685489", "301", "302"]
    assert "từ 4 bài đăng" in res.stats


def test_photos_are_labelled_with_their_place_in_the_post(facebook):
    facebook()
    media = _crawl().media
    assert [(m.index_in_post, m.total_in_post) for m in media[:7]] == [
        (None, None), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5), (None, None)]
    assert {m.post_id for m in media[1:6]} == {POST_ID}
    assert media[1].post_url == f"https://www.facebook.com/100/posts/{POST_ID}"


def test_single_photo_posts_cost_no_extra_page(facebook):
    opened = facebook([p for p in PHOTOS if p[1][:4] == "2026" and p[0] not in ALBUM])
    assert len(_crawl().media) == 2
    assert opened == []


def test_limit_counts_posts_keeps_them_whole_and_stops_scanning(facebook):
    facebook(hang=30)
    started = time.monotonic()
    res = _crawl(limit=2)
    assert _ids(res) == ["28195079726754125", *IN_POST]
    assert time.monotonic() - started < 10, "đủ bài rồi thì phải dừng gallery-dl"
    assert "dừng" not in res.stats


def test_range_counts_posts(facebook):
    facebook()
    assert _ids(_crawl(limit=2, range_start=2, range_end=3)) == [*IN_POST, "26539099585685489"]


def test_album_order_is_kept_when_the_post_cannot_be_read(facebook):
    facebook.pages.clear()
    facebook()
    assert _ids(_crawl()) == [pid for pid, _ in PHOTOS]


def test_photos_missing_from_the_set_page_stay_at_the_end(facebook):
    facebook.pages["set=pcb." + POST_ID] = _set_page(IN_POST[:3])
    facebook()
    assert _ids(_crawl())[1:6] == IN_POST[:3] + [p for p in ALBUM if p not in IN_POST[:3]]


def test_gives_up_after_repeated_failures(facebook):
    facebook.pages.clear()
    photos = [(f"{n}{k}", f"2026-01-{n} 00:00:00") for n in range(10, 28) for k in "12"]
    opened = facebook(photos, delay=0.02)
    assert len(_crawl().media) == 36
    assert len(opened) < 10, "Facebook đang chặn thì không được gọi dồn thêm"


def test_stopping_early_still_orders_the_posts_already_scanned(facebook):
    facebook(hang=60)
    cancellation.begin_request("fb-stop")
    try:
        import threading
        threading.Timer(1.5, cancellation.stop_request, ["fb-stop"]).start()
        started = time.monotonic()
        res = _crawl()
        assert time.monotonic() - started < 8
    finally:
        cancellation.end_request("fb-stop")
    assert _ids(res)[1:6] == IN_POST
    assert "đã dừng theo yêu cầu" in res.stats
