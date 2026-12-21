#!/usr/bin/env python3
"""
Kiểm thử các thay đổi chính sách / kỹ thuật của nền tảng (cuối 10/2026):

  1. Reddit chặn hẳn khách gọi API .json ("blocked by network security"); nhà mạng /
     router còn có thể chặn DNS www.reddit.com (trỏ về 127.0.0.1).
  2. Quét tài khoản theo loại media, nhóm album và khoảng bài đăng.
     Instagram: gallery-dl nhớ kết quả tra tài khoản vĩnh viễn — bản ghi cũ thiếu
     "username" làm MỌI lượt quét báo "Requested user could not be found"; truy vấn mục
     Bài viết thiếu biến bắt buộc mới (mục Reels vẫn chạy); khách không còn xem được
     danh sách bài; API web_profile_info trả 429 (Story Instagram).
  3. Facebook: dữ liệu video không còn nằm trong HTML ("Cannot parse data") — khi đã
     đăng nhập thì không được báo "cần đăng nhập". Từ 24/10 (yt-dlp #17906) yt-dlp chỉ
     đọc được khi giả dạng Firefox (`--impersonate firefox`, cần curl_cffi) — mục 7.
  4. Threads chuyển sang threads.com, tách bài chính khỏi trả lời và nhận diện bài đã xoá.
  5. Firefox 142+ lưu hạn cookie bằng mili-giây (Chromium chạy ngầm từ chối cả lô).
  6. Avatar / ảnh bìa trang cá nhân không bao giờ là "ảnh trong bài".

Chạy offline:  python3 -m pytest -q scripts/test_platform_policy_2026_10.py
"""

import json
import os
import socket
import sqlite3
import stat
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import core.dispatcher
from core.cookies import browser_cookies
from core.cookies.browser_cookies import BrowserCookieExporter, expiry_seconds
from core.dispatcher import MediaDispatcher
from core.extractors import page_media, stream_sniffer
from core.extractors.gallery import GalleryDlExtractor, InstagramApiChanged, PlatformBlocked
from core.extractors.page_media import (
    NoPostMediaError, PageMediaExtractor, PostGoneError, _decor_or_junk, load_cookie_jar, post_redirected_home,
)
from core.extractors.story import StoryExtractor
from core.extractors.stream_sniffer import PlaywrightStreamSniffer
from core.extractors.web_scraper import WebScraperExtractor
from core.extractors.ytdlp import ImpersonationUnavailable, PlaylistUrlError, YtDlpExtractor, impersonation_target_for
from core.models import CrawlMediaItem, MediaImage, MediaMetadata, ProfileCrawlResult
from core.resolver import url_resolver
from core.resolver.url_resolver import UrlResolver, dns_blocked_host


def _row(host, name, value):
    return (host, "TRUE", "/", "TRUE", 0, name, value)


BROWSERS = {}


@pytest.fixture
def browsers(monkeypatch, tmp_path):
    """Kho cookie giả: mỗi bài kiểm thử tự đặt trình duyệt nào đăng nhập trang nào."""
    BROWSERS.clear()
    monkeypatch.setenv("CRWL_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(BrowserCookieExporter, "_raw_cookies_cached", lambda self, b: BROWSERS.get(b, []))
    browser_cookies.clear_cookie_cache()
    yield BROWSERS
    browser_cookies.clear_cookie_cache()


# ─────────────────────────────────────────────────────────────────────────────
# 1. DNS chặn tên miền / Reddit chặn khách
# ─────────────────────────────────────────────────────────────────────────────

def _fake_dns(monkeypatch, table):
    def getaddrinfo(host, port, *args, **kwargs):
        if host not in table:
            raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))
                for ip in table[host]]

    monkeypatch.setattr(url_resolver.socket, "getaddrinfo", getaddrinfo)
    for key in ("CRWL_PROXY", "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(key, raising=False)


def test_domain_resolving_to_loopback_is_reported_as_dns_block(monkeypatch):
    # Đúng tình trạng mạng nhà người dùng: router trỏ www.reddit.com về ::1 / 127.0.0.1
    _fake_dns(monkeypatch, {
        "www.reddit.com": ["::1", "127.0.0.1"],
        "i.redd.it": ["151.101.77.140"],
        "blocked.example.com": ["0.0.0.0"],
    })
    assert dns_blocked_host("https://www.reddit.com/r/aww/") == "www.reddit.com"
    assert dns_blocked_host("https://blocked.example.com/a") == "blocked.example.com"
    assert dns_blocked_host("https://i.redd.it/abc.jpg") is None
    # Không phân giải được: để bước tải báo lỗi mạng như thường
    assert dns_blocked_host("https://nxdomain.example/x") is None
    # Máy nội bộ / IP gõ thẳng: người dùng cố ý
    assert dns_blocked_host("http://127.0.0.1:8080/video.mp4") is None
    assert dns_blocked_host("http://localhost:8080/a") is None
    assert dns_blocked_host("http://nas.local/a.mp4") is None


def test_dns_check_is_skipped_behind_a_proxy(monkeypatch):
    _fake_dns(monkeypatch, {"www.reddit.com": ["127.0.0.1"]})
    monkeypatch.setenv("CRWL_PROXY", "socks5://127.0.0.1:1080")
    assert dns_blocked_host("https://www.reddit.com/") is None


def test_dispatcher_stops_at_a_dns_blocked_domain(monkeypatch):
    d = MediaDispatcher()
    monkeypatch.setattr(core.dispatcher, "dns_blocked_host", lambda url: "www.reddit.com")
    for engine in (d.gallery.extract_gallery, d.ytdlp.extract_metadata, d.page_media.extract):
        monkeypatch.setattr(engine.__self__, engine.__name__, lambda *a, **k: pytest.fail("không được chạy engine"))
    with pytest.raises(RuntimeError) as info:
        d.extract("https://www.reddit.com/r/videos/comments/6rrwyj/x/", browser="none")
    assert "đang chặn www.reddit.com" in str(info.value) and "1.1.1.1" in str(info.value)
    with pytest.raises(RuntimeError) as info:
        d.crawl_profile("https://www.reddit.com/r/aww/", limit=3, browser="none")
    assert "đang chặn www.reddit.com" in str(info.value)


def _fake_gallery_dl(tmp_path, stdout, stderr="", code=0):
    script = tmp_path / "gallery-dl"
    script.write_text(
        "#!/usr/bin/env python3\nimport sys\n"
        f"print({stdout!r})\nsys.stderr.write({stderr!r})\nsys.exit({code})\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ext = GalleryDlExtractor()
    ext.binary_path = str(script)
    return ext


REDDIT_POST = "https://www.reddit.com/r/videos/comments/6rrwyj/that_small_heart_attack/"
BLOCKED_JSON = '[[-1, {"error": "AbortExtraction", "message": "\\"You\'ve been blocked by network security.\\""}]]'


def test_reddit_guest_block_names_the_new_policy(tmp_path, browsers):
    ext = _fake_gallery_dl(tmp_path, BLOCKED_JSON)
    with pytest.raises(PlatformBlocked) as info:
        ext.extract_gallery(REDDIT_POST, browser="firefox")
    msg = str(info.value)
    assert "chặn truy cập khi chưa đăng nhập" in msg and "đăng nhập Reddit" in msg
    assert "network security" in msg  # lỗi gốc vẫn nằm trong phần "Chi tiết"


def test_reddit_block_with_a_session_points_to_an_expired_login(tmp_path, browsers):
    browsers["firefox"] = [_row(".reddit.com", "reddit_session", "r")]
    ext = _fake_gallery_dl(tmp_path, BLOCKED_JSON)
    with pytest.raises(RuntimeError) as info:
        ext.extract_gallery(REDDIT_POST, browser="firefox")
    assert "hết hạn" in str(info.value)
    # Có phiên đăng nhập thì dispatcher vẫn được thử đọc trang (Chromium kèm cookie)
    assert not isinstance(info.value, PlatformBlocked)


def test_reddit_crawl_keyerror_is_reported_as_a_block(tmp_path, browsers):
    # Quét r/aww khi bị chặn: gallery-dl nhận trang chặn thay cho JSON → KeyError 'data'
    ext = _fake_gallery_dl(tmp_path, '[[-1, {"error": "KeyError", "message": "\'data\'"}]]')
    with pytest.raises(PlatformBlocked) as info:
        ext.crawl_profile("https://www.reddit.com/r/aww/", limit=3, browser="none")
    assert "Reddit" in str(info.value) and "KeyError" in str(info.value)


def test_dispatcher_does_not_fall_back_after_a_platform_block(monkeypatch):
    d = MediaDispatcher()
    monkeypatch.setattr(d.resolver, "resolve_url", lambda url, expected_platform=None: type(
        "R", (), {"is_shortened": False, "resolved_url": url})())

    def blocked(url, browser=None, timeout=30):
        raise PlatformBlocked("Reddit đã chặn truy cập khi chưa đăng nhập (chính sách mới từ 10/2026).")

    monkeypatch.setattr(d.gallery, "extract_gallery", blocked)
    for name in ("ytdlp", "page_media", "web_scraper"):
        engine = getattr(d, name)
        attr = "extract_metadata" if name == "ytdlp" else "extract"
        monkeypatch.setattr(engine, attr, lambda *a, **k: pytest.fail("không được thử engine khác"))
    with pytest.raises(PlatformBlocked):
        d.extract(REDDIT_POST, browser="none")
    # Link video v.redd.it đi nhánh nền tảng video (yt-dlp trước) cũng dừng ở lỗi chặn
    monkeypatch.setattr(d.ytdlp, "extract_metadata", lambda *a, **k: (_ for _ in ()).throw(
        RuntimeError("ERROR: [Reddit] x: Account authentication is required")))
    with pytest.raises(PlatformBlocked):
        d.extract("https://v.redd.it/abcdef123", browser="none")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Instagram
# ─────────────────────────────────────────────────────────────────────────────

def test_instagram_runs_bypass_gallery_dl_persistent_user_cache(browsers):
    ext = GalleryDlExtractor()
    args, _ = ext.get_base_args("https://www.instagram.com/natgeo/posts/", browser="none")
    assert "user-cache=memory" in args
    args, _ = ext.get_base_args("https://x.com/natgeo/media", browser="none")
    assert "user-cache=memory" not in args


IG_POSTS = "https://www.instagram.com/natgeo/posts/"
IG_API_ERROR = "[instagram][error] Failed to load API data (KeyError: 'data')\n"


def test_instagram_api_change_while_logged_in_is_not_a_login_error(tmp_path, browsers):
    browsers["edge"] = [_row(".instagram.com", "sessionid", "s")]
    # gallery-dl mới thoát mã lỗi khi GraphQL từ chối truy vấn
    ext = _fake_gallery_dl(tmp_path, "", stderr=IG_API_ERROR, code=1)
    with pytest.raises(InstagramApiChanged) as info:
        ext.crawl_profile(IG_POSTS, limit=3, browser="edge")
    assert "Bản mới nhất" in str(info.value) and "Failed to load API data" in str(info.value)


def test_instagram_profile_without_login_asks_to_log_in(tmp_path, browsers):
    ext = _fake_gallery_dl(
        tmp_path, '[[-1, {"error": "NotFoundError", "message": "Requested user could not be found"}]]')
    with pytest.raises(PlatformBlocked) as info:
        ext._raise_probe_error(IG_POSTS, "none")
    assert "Instagram yêu cầu đăng nhập" in str(info.value)
    # Quét xong mà rỗng: cũng là lỗi đăng nhập khi chưa có phiên
    assert isinstance(ext.empty_crawl_error(IG_POSTS, "none"), PlatformBlocked)
    browsers["edge"] = [_row(".instagram.com", "sessionid", "s")]
    assert "Bản mới nhất" in str(ext.empty_crawl_error(IG_POSTS, "edge"))
    assert "không tìm thấy media" in str(ext.empty_crawl_error("https://x.com/a/media", "edge"))


def _crawl_dispatcher(monkeypatch, behaviours):
    d = MediaDispatcher()
    monkeypatch.setattr(d.resolver, "resolve_url", lambda url, expected_platform=None: type(
        "R", (), {"is_shortened": False, "resolved_url": url})())
    calls = []

    def crawl(url, **kwargs):
        calls.append(url)
        outcome = behaviours[url]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(d.gallery, "crawl_profile", crawl)
    return d, calls


def _reels_result():
    return ProfileCrawlResult(platform="instagram", name="natgeo", stats="Đã quét 1 tệp", media=[
        CrawlMediaItem(id=1, type="video", url="https://cdn/reel.mp4", post_url="https://www.instagram.com/reel/A/"),
    ])


def test_posts_tab_api_change_falls_back_to_reels_with_a_notice(monkeypatch):
    d, calls = _crawl_dispatcher(monkeypatch, {
        IG_POSTS: InstagramApiChanged("Không quét được tài khoản Instagram này."),
        "https://www.instagram.com/natgeo/reels/": _reels_result(),
    })
    res = d.crawl_profile("https://www.instagram.com/natgeo/", limit=3, media_type="all", browser="edge")
    assert calls == [IG_POSTS, "https://www.instagram.com/natgeo/reels/"]
    assert len(res.media) == 1 and "chỉ quét được Reels" in res.notice
    assert res.to_dict()["notice"] == res.notice


def test_photos_only_crawl_does_not_pretend_reels_are_photos(monkeypatch):
    # "Chỉ ảnh" quét mục Bài viết (/posts/) rồi lọc trong app — `/photos/` của gallery-dl
    # hỏng từ 12/2026 (coi mọi bài là reel). Lỗi API không được thay bằng Reels.
    posts = "https://www.instagram.com/natgeo/posts/"
    d, calls = _crawl_dispatcher(monkeypatch, {posts: InstagramApiChanged("Không quét được tài khoản Instagram này.")})
    with pytest.raises(InstagramApiChanged):
        d.crawl_profile("https://www.instagram.com/natgeo/", limit=3, media_type="image", browser="edge")
    assert calls == [posts]


@pytest.mark.parametrize("profile", [
    "https://www.instagram.com/natgeo/photos/?igsh=abc",
    "https://www.instagram.com/natgeo/#posts",
    "@natgeo",
])
def test_instagram_images_use_posts_even_for_a_photos_link(monkeypatch, profile):
    result = ProfileCrawlResult(platform="instagram", media=[CrawlMediaItem(id=1, type="image")])
    d, calls = _crawl_dispatcher(monkeypatch, {IG_POSTS: result})
    assert d.crawl_profile(profile, platform_hint="instagram", media_type="image") is result
    assert calls == [IG_POSTS]


def test_instagram_photos_link_keeps_an_implicit_image_filter(tmp_path):
    d = MediaDispatcher()
    d.gallery = _fake_gallery_dl(tmp_path, json.dumps([
        [3, "https://cdn.example/reel.mp4", {}], [3, "https://cdn.example/image.jpg", {}],
    ]))
    result = d.crawl_profile("https://www.instagram.com/natgeo/photos/", browser="none")
    assert result.url == IG_POSTS
    assert [m.type for m in result.media] == ["image"]


def test_facebook_username_honours_the_video_filter(monkeypatch):
    url = "https://www.facebook.com/natgeo/videos"
    result = ProfileCrawlResult(platform="facebook", media=[CrawlMediaItem(id=1, type="video")])
    d, calls = _crawl_dispatcher(monkeypatch, {url: result})
    monkeypatch.setattr(d.ytdlp, "extract_playlist", lambda *a, **k: pytest.fail("đã lấy được video"))
    assert d.crawl_profile("@natgeo", platform_hint="facebook", media_type="video") is result
    assert calls == [url]


@pytest.mark.parametrize(("url", "name"), [
    ("https://WWW.YOUTUBE.COM/@natgeo", "YouTube"),
    ("https://www.tiktok.com/@natgeo", "TikTok"),
    ("https://soundcloud.com/natgeo", "SoundCloud"),
    ("https://www.twitch.tv/natgeo", "Twitch"),
])
def test_video_profiles_reject_image_filter_before_crawling(monkeypatch, url, name):
    d, calls = _crawl_dispatcher(monkeypatch, {})
    monkeypatch.setattr(d.ytdlp, "extract_playlist", lambda *a, **k: pytest.fail("không lấy video"))
    with pytest.raises(RuntimeError, match=f"{name}.*không có mục ảnh riêng"):
        d.crawl_profile(url, media_type="image")
    assert not calls


def test_profile_filter_uses_the_host_not_a_link_in_the_query(monkeypatch):
    url = "https://www.artstation.com/artist?ref=https://youtube.com/channel/12"
    result = ProfileCrawlResult(platform="artstation", media=[CrawlMediaItem(id=1, type="image")])
    d, calls = _crawl_dispatcher(monkeypatch, {url: result})
    assert d.crawl_profile(url, media_type="image") is result
    assert calls == [url]


def test_facebook_image_crawl_does_not_fall_back_to_video_playlist(monkeypatch):
    url = "https://www.facebook.com/natgeo/photos"
    d, calls = _crawl_dispatcher(monkeypatch, {url: RuntimeError("Không đọc được ảnh")})
    monkeypatch.setattr(d.ytdlp, "extract_playlist", lambda *a, **k: pytest.fail("không lấy video"))
    with pytest.raises(RuntimeError, match="Không đọc được ảnh"):
        d.crawl_profile(url, media_type="image")
    assert calls == [url]


@pytest.mark.parametrize(("kind", "first", "second"), [
    ("image", "mp4", "jpg"), ("video", "jpg", "mp4"),
])
def test_type_filter_expands_mixed_posts_before_counting_the_range(monkeypatch, kind, first, second):
    ext = GalleryDlExtractor()
    monkeypatch.setattr(ext, "is_available", lambda: True)
    calls = []

    def entry(code, suffix, num=1, count=1):
        return [3, f"https://cdn.example/{code}-{num}.{suffix}", {
            "category": "instagram", "post_shortcode": code, "num": num, "count": count,
        }]

    cover = entry("mixed", first, count=2)
    entries = [entry("skip", first), entry("one", second), cover, entry("three", second)]

    def crawl(url, browser, last_post, timeout):
        assert last_post > 2
        return entries, 0, "", False

    def expand(url, browser):
        calls.append(url)
        return [cover, entry("mixed", second, num=2, count=2)]

    monkeypatch.setattr(ext, "_crawl_entries", crawl)
    monkeypatch.setattr(ext, "_fetch_post_entries", expand)
    result = ext.crawl_profile(IG_POSTS, media_type=kind, range_start=2, range_end=2, browser="none")
    assert [(m.post_id, m.type, m.index_in_post, m.total_in_post) for m in result.media] == [
        ("mixed", kind, 2, 2),
    ]
    assert calls == ["https://www.instagram.com/p/mixed/"]


def test_range_reserves_expansion_budget_for_the_requested_albums(monkeypatch):
    ext = GalleryDlExtractor()
    monkeypatch.setattr(ext, "is_available", lambda: True)
    monkeypatch.setattr(ext, "_MAX_EXPAND_POSTS", 1)
    covers = [[3, f"https://cdn.example/{n}.jpg", {
        "category": "instagram", "post_shortcode": str(n), "count": 2,
    }] for n in (1, 2, 3)]
    monkeypatch.setattr(ext, "_crawl_entries", lambda *a: (covers, 0, "", False))
    calls = []

    def expand(url, browser):
        calls.append(url)
        return [covers[1], [3, "https://cdn.example/second.jpg", covers[1][2]]]

    monkeypatch.setattr(ext, "_fetch_post_entries", expand)
    result = ext.crawl_profile(IG_POSTS, media_type="image", range_start=2, range_end=2, browser="none")
    assert calls == ["https://www.instagram.com/p/2/"]
    assert [m.url for m in result.media] == ["https://cdn.example/2.jpg", "https://cdn.example/second.jpg"]


@pytest.mark.parametrize(("url", "meta"), [
    ("https://cdn.example/clip", {"is_video": True}),
    ("https://cdn.example/stream.mpd", {}),
    ("https://cdn.example/clip.mkv", {}),
    ("ytdl:https://example.org/video/123", {}),
])
def test_gallery_and_profile_agree_about_video_type(tmp_path, url, meta):
    ext = _fake_gallery_dl(tmp_path, json.dumps([[3, url, meta]]))
    profile = "https://www.artstation.com/artist"
    assert ext.extract_gallery(profile, browser="none").type == "video"
    result = ext.crawl_profile(profile, media_type="video", browser="none")
    assert [(m.type, m.url, m.thumb) for m in result.media] == [
        ("video", url.removeprefix("ytdl:"), None),
    ]
    assert not ext.crawl_profile(profile, media_type="image", browser="none").media


def test_no_matching_posts_does_not_report_an_instagram_login_error(tmp_path):
    d = MediaDispatcher()
    d.gallery = _fake_gallery_dl(tmp_path, json.dumps([[3, "https://cdn.example/clip.mp4", {}]]))
    with pytest.raises(RuntimeError, match="Không tìm thấy ảnh") as error:
        d.crawl_profile(IG_POSTS, media_type="image", browser="none")
    assert "đăng nhập" not in str(error.value)


@pytest.mark.parametrize(("meta", "start", "post_id", "post_url"), [
    ({"category": "pixiv", "id": 123}, 0, "123", "https://www.pixiv.net/artworks/123"),
    ({"category": "weibo", "status": {"id": 456}}, 1, "456", "https://weibo.com/detail/456"),
    ({"category": "artstation", "id": 789, "hash_id": "AbCd"}, 1, "789", "https://www.artstation.com/artwork/AbCd"),
])
def test_multi_image_posts_keep_one_id_and_one_based_positions(tmp_path, meta, start, post_id, post_url):
    entries = [[3, f"https://cdn.example/{n}.jpg", {**meta, "num": n}] for n in range(start, start + 3)]
    ext = _fake_gallery_dl(tmp_path, json.dumps(entries))
    result = ext.crawl_profile("https://example.org/artist", limit=1, browser="none")
    assert [(m.post_id, m.post_url, m.index_in_post, m.total_in_post) for m in result.media] == [
        (post_id, post_url, n, 3) for n in (1, 2, 3)
    ]


def test_weibo_detects_a_post_cut_off_by_the_file_limit():
    entry = [3, "https://cdn.example/1.jpg", {"category": "weibo", "status": {"id": 456, "count": 3}, "num": 1}]
    assert GalleryDlExtractor._is_incomplete_post([entry])


def test_artstation_permalink_groups_files_without_a_project_code():
    url = "https://www.artstation.com/artwork/AbCd"
    entries = [[3, f"https://cdn.example/{n}.jpg", {
        "category": "artstation", "permalink": url, "asset": {"id": n},
    }] for n in (1, 2)]
    groups = GalleryDlExtractor()._group_by_post(entries)
    assert [(g["url"], len(g["entries"])) for g in groups] == [(url, 2)]


def test_story_user_id_is_read_from_the_profile_page_first(monkeypatch):
    s = StoryExtractor()
    seen = []

    def http_get(url, cookies=None, headers=None):
        seen.append(url)
        if url == "https://www.instagram.com/natgeo/":
            return '<script>{"props":{"profile_id":"787132","params":{"username":"natgeo"}}}</script>'
        pytest.fail("web_profile_info trả 429 từ 10/2026 — không được gọi khi trang hồ sơ đã có ID")

    monkeypatch.setattr(s, "_http_get", http_get)
    assert s._ig_get_user_id("natgeo", {"sessionid": "s"}) == "787132"
    assert seen == ["https://www.instagram.com/natgeo/"]


def test_crawl_result_without_notice_keeps_the_old_shape():
    assert "notice" not in ProfileCrawlResult(platform="x").to_dict()


# ─────────────────────────────────────────────────────────────────────────────
# 3. Facebook / Bilibili: trang đổi cấu trúc ≠ cần đăng nhập
# ─────────────────────────────────────────────────────────────────────────────

FB_VIDEO = "https://www.facebook.com/radiokicksfm/videos/3676516585958356/"
CANNOT_PARSE = ("yt-dlp extract thất bại: ERROR: [facebook] 3676516585958356: Cannot parse data; please report "
                "this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template")


def _video_dispatcher(monkeypatch, ytdlp_error):
    d = MediaDispatcher()
    monkeypatch.setattr(d.resolver, "resolve_url", lambda url, expected_platform=None: type(
        "R", (), {"is_shortened": False, "resolved_url": url})())
    monkeypatch.setattr(d.ytdlp, "extract_metadata", lambda *a, **k: (_ for _ in ()).throw(RuntimeError(ytdlp_error)))
    monkeypatch.setattr(d.gallery, "extract_gallery", lambda *a, **k: (_ for _ in ()).throw(
        RuntimeError("gallery-dl extract thất bại: Unsupported URL")))
    monkeypatch.setattr(d.web_scraper, "extract", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("không có video")))
    return d


def test_facebook_cannot_parse_data_while_logged_in_is_a_site_change(monkeypatch, browsers):
    browsers["firefox"] = [_row(".facebook.com", "c_user", "1000")]
    d = _video_dispatcher(monkeypatch, CANNOT_PARSE)
    with pytest.raises(RuntimeError) as info:
        d.extract(FB_VIDEO, browser="auto")
    msg = str(info.value)
    assert msg.startswith("Facebook vừa thay đổi") and "Bản mới nhất" in msg
    assert "yêu cầu đăng nhập" not in msg


def test_facebook_cannot_parse_data_as_guest_still_asks_to_log_in(monkeypatch, browsers):
    d = _video_dispatcher(monkeypatch, CANNOT_PARSE)
    with pytest.raises(RuntimeError) as info:
        d.extract(FB_VIDEO, browser="auto")
    assert "Nội dung Facebook yêu cầu đăng nhập" in str(info.value)


def test_broken_extractor_on_other_sites_is_reported_as_a_site_change(monkeypatch, browsers):
    d = _video_dispatcher(monkeypatch, "ERROR: [BiliBili] 13x41117TL: Unable to extract initial state; please "
                                       "report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= ")
    with pytest.raises(RuntimeError) as info:
        d.extract("https://www.bilibili.com/video/BV13x41117TL", browser="none")
    assert str(info.value).startswith("Bilibili vừa thay đổi")


def test_bilibili_language_prefix_is_removed():
    norm = MediaDispatcher._normalize_bilibili_url
    assert norm("https://www.bilibili.com/en/video/BV1PHpX6EEEF/") == "https://www.bilibili.com/video/BV1PHpX6EEEF/"
    assert norm("https://m.bilibili.com/zh-cn/video/BV1x?p=2") == "https://m.bilibili.com/video/BV1x?p=2"
    assert norm("https://www.bilibili.com/video/BV13x41117TL") == "https://www.bilibili.com/video/BV13x41117TL"
    assert norm("https://example.com/en/video/1") == "https://example.com/en/video/1"


# ─────────────────────────────────────────────────────────────────────────────
# 4. Threads chuyển sang threads.com
# ─────────────────────────────────────────────────────────────────────────────

def test_threads_com_is_recognised_everywhere(browsers):
    url = "https://www.threads.com/@zuck/post/DGrIRjBvRk7"
    assert UrlResolver.detect_platform(url) == ("threads", "Threads")
    assert UrlResolver.detect_platform("https://www.threads.net/@zuck") == ("threads", "Threads")
    assert MediaDispatcher().is_gallery_platform(url)
    assert GalleryDlExtractor._category_of(url) == "threads"
    assert "Threads yêu cầu đăng nhập" in GalleryDlExtractor._login_required_message(url, "x")
    # Cookie dán tay trong Cookie Manager (threads.txt) dùng được cho threads.com
    cookies_dir = os.path.join(os.environ["CRWL_CONFIG_DIR"], "cookies")
    os.makedirs(cookies_dir)
    with open(os.path.join(cookies_dir, "threads.txt"), "w", encoding="utf-8") as fh:
        fh.write("# Netscape HTTP Cookie File\n.threads.com\tTRUE\t/\tTRUE\t0\tsessionid\tt\n")
    assert browser_cookies._find_manual_cookie_file("www.threads.com")


THREADS_POST = "https://www.threads.net/@nasa/post/ABC"
THREADS_HOME = "https://www.threads.com/?error=invalid_post"


@pytest.mark.parametrize(("target", "destination", "gone"), [
    (THREADS_POST, THREADS_HOME, True),
    (THREADS_POST, "https://www.threads.com/@nasa/post/ABC", False),
    ("https://blog.example.com/post/1", "https://www.example.com/", True),
    ("https://example.com/post/1", "https://example.org/", False),
    ("https://first.co.uk/post/1", "https://second.co.uk/", False),
    ("https://example.com/post/1", "https://example.com/?p=1", False),
    ("https://example.com/post/1", "https://example.com/#/post/1", False),
    ("https://example.com/", "https://example.com/", False),
])
def test_only_a_redirect_to_the_same_sites_home_means_gone(target, destination, gone):
    assert post_redirected_home(target, destination) is gone


@pytest.mark.parametrize("status", [404, 410])
def test_error_page_images_are_not_post_media(monkeypatch, status):
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        url, status, "text/html", '<img src="/recommendation.jpg">', None,
    ))
    with pytest.raises(PostGoneError, match=f"HTTP {status}"):
        PageMediaExtractor().extract(THREADS_POST, browser="none")


@pytest.mark.parametrize("browser_status", [200, 404])
def test_browser_can_confirm_or_recover_from_a_static_404(monkeypatch, browser_status):
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        url, 404, "text/html", '<video src="/recommendation.mp4"></video>', None,
    ))
    sniffer = PlaywrightStreamSniffer()
    monkeypatch.setattr(sniffer, "is_available", lambda: True)
    monkeypatch.setattr(sniffer, "collect_page_media", lambda url, browser: {
        "status": browser_status, "dom": {"url": url, "items": [{"kind": "img", "src": "/photo.jpg"}]},
    })
    extractor = PageMediaExtractor(sniffer)
    if browser_status == 404:
        with pytest.raises(PostGoneError, match="HTTP 404"):
            extractor.extract(THREADS_POST, browser="none")
    else:
        result = extractor.extract(THREADS_POST, browser="none")
        assert [i.url for i in result.images] == ["https://www.threads.net/photo.jpg"]


def test_redirect_to_a_direct_file_at_the_root_is_not_a_deleted_post(monkeypatch):
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        "https://cdn.example.org/?token=123", 200, "image/jpeg", None, "image",
    ))
    result = PageMediaExtractor().extract("https://example.org/download/1", browser="none")
    assert result.images[0].url == "https://cdn.example.org/?token=123"


@pytest.mark.parametrize("dynamic", [False, True])
def test_deleted_threads_post_never_falls_back_to_home_feed(monkeypatch, dynamic):
    d = _video_dispatcher(monkeypatch, "Unsupported URL")
    monkeypatch.setattr(d.web_scraper, "extract", lambda *a, **kw: pytest.fail("không đọc trang chủ"))
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        url if dynamic else THREADS_HOME, 200, "text/html", "<script></script>", None,
    ))
    monkeypatch.setattr(d.sniffer, "is_available", lambda: True)

    def collect(url, browser):
        assert dynamic
        return {"dom": {"url": THREADS_HOME, "items": [{"kind": "img", "src": "/feed.jpg"}]}}

    monkeypatch.setattr(d.sniffer, "collect_page_media", collect)
    with pytest.raises(PostGoneError, match="đã bị xoá"):
        d.extract(THREADS_POST, browser="none")


@pytest.mark.parametrize("playlist", [False, True])
def test_generic_extraction_never_keeps_a_homepage_video(monkeypatch, playlist):
    d = _video_dispatcher(monkeypatch, "Unsupported URL")

    def video(url, **kwargs):
        if playlist:
            raise PlaylistUrlError("playlist", entry_urls=["https://player.example.net/watch/1"])
        return MediaMetadata(id="1", platform="generic", extractor_key="Generic")

    monkeypatch.setattr(d.ytdlp, "extract_metadata", video)
    monkeypatch.setattr(d.gallery, "extract_gallery", lambda *a, **kw: pytest.fail("không thử lại album"))
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        "https://example.org/", 200, "text/html", '<video src="/feed.mp4"></video>', None,
    ))
    with pytest.raises(PostGoneError):
        d.extract("https://example.org/post/123", browser="none")


THREADS_BODY = """
    <a href="/@NASA"><img src="/author.jpg"></a>
    <a href="/@nasa/post/ABC/media"><img src="/moon.jpg"></a>
    <video src="/moon.mp4" preload="none"></video>
    <a href="/@other/post/XYZ/media"><img src="/quote.jpg"></a>
    <a href="/@other"><img src="/other.jpg"></a>
    <a href="/@other/post/XYZ/media"><img src="/reply.jpg"></a>
    <video src="/reply.mp4" preload="none"></video>
"""


def test_threads_static_page_keeps_the_main_post_only(monkeypatch):
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        url, 200, "text/html", THREADS_BODY, None,
    ))
    result = PageMediaExtractor().extract(THREADS_POST, browser="none")
    assert [i.url.rsplit("/", 1)[-1] for i in result.images] == ["moon.jpg", "moon.mp4"]


def test_threads_without_an_avatar_uses_links_to_the_requested_post():
    items = [
        {"kind": "img", "src": "/moon.jpg", "link": "/@nasa/post/ABC/media"},
        {"kind": "img", "src": "/reply.jpg", "link": "/@other/post/XYZ/media"},
    ]
    raw = {"dom": {"items": items}}
    assert page_media.threads_main_post_only(raw, THREADS_POST)["dom"]["items"] == items[:1]
    assert page_media.threads_main_post_only(raw, "https://notthreads.com/@nasa/post/ABC") is raw
    assert raw["dom"]["items"] == items


@pytest.mark.parametrize("author", ['<a href="/@nasa"><img src="/author.jpg"></a>', ""])
def test_text_only_threads_post_never_returns_a_reply(monkeypatch, author):
    body = author + '<p>Moon</p><a href="/@other/post/XYZ/media"><img src="/reply.jpg"></a>'
    d = _video_dispatcher(monkeypatch, "Unsupported URL")
    monkeypatch.setattr(d.web_scraper, "extract", lambda *a, **k: pytest.fail("không quét lại phần trả lời"))
    monkeypatch.setattr(d.sniffer, "is_available", lambda: False)
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (url, 200, "text/html", body, None))
    with pytest.raises(NoPostMediaError):
        d.extract(THREADS_POST, browser="none")


def test_threads_rendered_post_does_not_reimport_replies(monkeypatch):
    d = _video_dispatcher(monkeypatch, "Unsupported URL")
    monkeypatch.setattr(page_media, "fetch_page", lambda url, browser: (
        url, 200, "text/html", '<script></script><video src="/reply.mp4"></video>', None,
    ))
    monkeypatch.setattr(d.sniffer, "is_available", lambda: True)
    monkeypatch.setattr(d.sniffer, "collect_page_media", lambda url, browser: {
        "dom": {"url": url, "items": [
            {"kind": "img", "link": "/@nasa"},
            {"kind": "img", "src": "/moon.jpg", "link": "/@nasa/post/ABC/media"},
            {"kind": "img", "link": "/@other"},
            {"kind": "iframe", "src": "https://player.example.org/reply"},
        ]},
        "frames": [{"url": "https://player.example.org/reply", "items": [{"kind": "video", "src": "/clip.mp4"}]}],
        "network": [{"url": "https://cdn.example/reply.mp4"}],
    })
    result = d.extract(THREADS_POST, browser="none")
    assert [i.url for i in result.images] == ["https://www.threads.net/moon.jpg"]


def test_threads_chromium_keeps_the_video_before_the_next_avatar():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        if not os.path.exists(pw.chromium.executable_path):
            pytest.skip("cần Chromium")
        browser = pw.chromium.launch()
        try:
            page = browser.new_page()
            page.route("**/*", lambda route: route.fulfill(body=THREADS_BODY, content_type="text/html")
                       if route.request.is_navigation_request() else route.abort())
            page.goto(THREADS_POST)
            dom = page.evaluate(stream_sniffer._COLLECT_PAGE_MEDIA_JS, {
                "max": 100, "chromeWords": [], "mainTokens": [], "articleItemtypes": [], "imgAttrs": ["src"],
            })
        finally:
            browser.close()
    raw = page_media.threads_main_post_only({"dom": dom}, THREADS_POST)
    assert [item["src"].rsplit("/", 1)[-1] for item in raw["dom"]["items"]] == ["moon.jpg", "moon.mp4"]


# ─────────────────────────────────────────────────────────────────────────────
# 5. Hạn cookie Firefox tính bằng mili-giây
# ─────────────────────────────────────────────────────────────────────────────

def test_expiry_in_milliseconds_is_converted_to_seconds():
    assert expiry_seconds(1_792_542_393_000) == 1_792_542_393
    assert expiry_seconds(1_792_542_393) == 1_792_542_393
    assert expiry_seconds("1792542393000") == 1_792_542_393
    for session_cookie in (0, None, "", -1, "abc"):
        assert expiry_seconds(session_cookie) == 0


def test_firefox_cookie_db_with_millisecond_expiry(tmp_path):
    db = tmp_path / "cookies.sqlite"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE moz_cookies (host TEXT, path TEXT, isSecure INT, expiry INT, name TEXT, value TEXT)")
    conn.executemany("INSERT INTO moz_cookies VALUES (?,?,?,?,?,?)", [
        (".x.com", "/", 1, 1_792_542_393_000, "auth_token", "a"),  # Firefox 142+ (schema 16)
        (".x.com", "/", 1, 1_792_542_393, "ct0", "b"),             # hồ sơ cũ
        (".x.com", "/", 1, 0, "guest_id", "c"),                    # cookie phiên
    ])
    conn.commit()
    conn.close()
    rows = {r[5]: r[4] for r in BrowserCookieExporter()._read_firefox_db(str(db))}
    assert rows == {"auth_token": 1_792_542_393, "ct0": 1_792_542_393, "guest_id": 0}


def test_cookie_jar_for_headless_browser_never_has_millisecond_expiry(tmp_path):
    path = tmp_path / "c.txt"
    path.write_text(
        "# Netscape HTTP Cookie File\n"
        ".x.com\tTRUE\t/\tTRUE\t1792542393000\tauth_token\ta\n"
        ".x.com\tTRUE\t/\tTRUE\t0\tct0\tb\n",
        encoding="utf-8",
    )
    jar = {c.name: c for c in load_cookie_jar(str(path))}
    # Playwright chỉ nhận -1 hoặc mốc GIÂY hợp lệ — một cookie sai làm hỏng cả lô
    assert jar["auth_token"].expires == 1_792_542_393
    assert jar["ct0"].expires is None


# ─────────────────────────────────────────────────────────────────────────────
# 6. Avatar / ảnh bìa / tài nguyên giao diện không phải media của bài
# ─────────────────────────────────────────────────────────────────────────────

AVATARS = [
    "https://pbs.twimg.com/profile_images/2041959940777242624/TQnPe3LT_400x400.jpg",
    "https://pbs.twimg.com/profile_banners/11348282/1600000000/1500x500",
    "https://scontent.cdninstagram.com/v/t51.2885-19/44884218_345707102882519_n.jpg",
    "https://scontent.xx.fbcdn.net/v/t39.30808-1/123_n.jpg",
    "https://p16-sign-va.tiktokcdn.com/tos-maliva-avt-0068/7310abc~c5_100x100.jpeg",
    "https://cdn.bsky.app/img/avatar/plain/did:plc:z72i7hdynmk6r22z27h6tvur/bafkrei@jpeg",
    "https://styles.redditmedia.com/t5_2qh1o/styles/communityIcon_x.png",
]


def test_social_avatars_are_never_post_media():
    for url in AVATARS:
        assert _decor_or_junk(url) == (True, False), url
    # Ảnh thật của bài đăng vẫn giữ
    for url in ("https://pbs.twimg.com/media/HUv20aiacAAoxXt?format=jpg&name=orig",
                "https://i.redd.it/abc123.jpeg",
                "https://scontent.cdninstagram.com/v/t51.82787-15/847_n.jpg"):
        assert _decor_or_junk(url) == (False, False), url


class _AvatarPage(BaseHTTPRequestHandler):
    BODY = (
        '<html><head><meta property="og:image" content="https://pbs.twimg.com/profile_images/1/a_400x400.jpg">'
        "</head><body>"
        + "".join(f'<img src="{u}">' for u in AVATARS[:2])
        + "</body></html>"
    ).encode()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.BODY)))
        self.end_headers()
        self.wfile.write(self.BODY)

    def log_message(self, *args):
        pass


def test_html_fallback_does_not_turn_avatars_into_an_album():
    # Bài X có video đã bị gỡ: trước đây ra "album 4 ảnh" toàn avatar
    server = HTTPServer(("127.0.0.1", 0), _AvatarPage)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/starwars/status/665052190608723968"
        try:
            res = WebScraperExtractor().extract(url)
        except Exception:
            return  # không có gì để trả về cũng là đúng
        assert not res.images, [i.url for i in res.images]
    finally:
        server.shutdown()
        server.server_close()


def test_sniffer_ignores_facebook_interface_files():
    sniffer = PlaywrightStreamSniffer.__new__(PlaywrightStreamSniffer)
    junk = [
        "https://static.xx.fbcdn.net/rsrc.php/yI/r/bg9JBgZmoaC.mp3?_nc_eui2=x",
        "https://www.facebook.com/data/manifest/",
        "https://static.xx.fbcdn.net/rsrc.php/v4/ye/r/oz-player/manifests/OzSegmentOptions",
        "https://static.xx.fbcdn.net/rsrc.php/v4/yj/r/^http(?:s)?:\\/\\/youtube\\.com\\/playlist\\?list\\=.+$",
    ]
    for url in junk:
        assert not sniffer._is_media_url(url), url
    assert sniffer._is_media_url("https://cdn.example.com/hls/master.m3u8?token=1")
    assert sniffer._is_media_url("https://video.xx.fbcdn.net/v/t42/abc.mp4?bytestart=0")


# ─────────────────────────────────────────────────────────────────────────────
# 7. Facebook 24/10/2026: yt-dlp chỉ đọc được trang khi giả dạng Firefox
# ─────────────────────────────────────────────────────────────────────────────

FB_REEL = "https://www.facebook.com/reel/1515445133963008"
FB_CANNOT_PARSE_STDERR = (
    "ERROR: [facebook] 1515445133963008: Cannot parse data; please report this issue on  "
    "https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template. "
    "Confirm you are on the latest version using  yt-dlp -U\n"
)
# stderr THẬT của yt-dlp 2026.10.21 khi Python chạy nó không có curl_cffi
IMPERSONATE_MISSING_STDERR = (
    "Traceback (most recent call last):\n"
    '  File "/usr/lib/python3/dist-packages/yt_dlp/YoutubeDL.py", line 768, in __init__\n'
    "    raise YoutubeDLError(\n"
    'yt_dlp.utils.YoutubeDLError: Impersonate target "firefox" is not available. Use '
    "--list-impersonate-targets to see available targets. You may be missing dependencies "
    "required to support this target.\n"
)
FB_INFO = {
    "_type": "video", "id": "1515445133963008", "title": "Reel", "extractor": "facebook",
    "extractor_key": "Facebook", "webpage_url": FB_REEL,
    "formats": [{"format_id": "hd", "url": "https://video.xx.fbcdn.net/v/t42/hd.mp4", "ext": "mp4",
                 "width": 1080, "height": 1920, "vcodec": "h264", "acodec": "aac"}],
}


def _fake_fb_ytdlp(tmp_path, impersonated):
    """yt-dlp giả: không giả dạng thì "Cannot parse data"; với `--impersonate firefox` thì
    `impersonated` = "ok" (đọc được video), "missing" (thiếu curl_cffi), "broken" (vẫn lỗi)."""
    calls = tmp_path / "yt-dlp.calls"
    script = tmp_path / "yt-dlp"
    script.write_text(
        "#!/usr/bin/env python3\nimport sys\n"
        "if '--help' in sys.argv:\n    print('  --cookies FILE'); sys.exit(0)\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "args = sys.argv[1:]\n"
        "firefox = '--impersonate' in args and args[args.index('--impersonate') + 1] == 'firefox'\n"
        f"mode = {impersonated!r} if firefox else 'broken'\n"
        f"if mode == 'ok':\n    print({json.dumps(FB_INFO)!r}); sys.exit(0)\n"
        f"if mode == 'missing':\n    sys.stderr.write({IMPERSONATE_MISSING_STDERR!r}); sys.exit(1)\n"
        f"sys.stderr.write({FB_CANNOT_PARSE_STDERR!r}); sys.exit(1)\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script), calls


def _ytdlp_at(binary):
    ext = YtDlpExtractor()
    ext.binary_path = binary
    return ext


def test_only_facebook_cannot_parse_data_is_retried_as_firefox():
    for url in (FB_REEL, "https://m.facebook.com/watch/?v=1", "https://fb.watch/abc/", "facebook.com/reel/1"):
        assert impersonation_target_for(url, FB_CANNOT_PARSE_STDERR) == "firefox", url
    assert impersonation_target_for(FB_REEL, "ERROR: [facebook] 1: This video is private") is None
    assert impersonation_target_for("https://notfacebook.com/reel/1", FB_CANNOT_PARSE_STDERR) is None
    assert impersonation_target_for("https://www.youtube.com/watch?v=x", FB_CANNOT_PARSE_STDERR) is None


def test_facebook_is_read_as_firefox_with_the_same_login_cookies(tmp_path, browsers):
    browsers["firefox"] = [_row(".facebook.com", "c_user", "1000")]
    binary, calls = _fake_fb_ytdlp(tmp_path, "ok")
    meta = _ytdlp_at(binary).extract_metadata(FB_REEL, browser="firefox")
    assert meta.id == "1515445133963008" and meta.streams
    runs = calls.read_text().splitlines()
    assert len(runs) == 2
    assert "--impersonate" not in runs[0], "lượt đầu chạy như cũ — Facebook chưa đổi ở mọi nơi"
    assert "--impersonate firefox" in runs[1] and "--cookies" in runs[1], "giả dạng mà vẫn giữ phiên đăng nhập"


def test_missing_curl_cffi_stops_with_the_original_page_error(tmp_path, browsers):
    browsers["firefox"] = [_row(".facebook.com", "c_user", "1000")]
    binary, calls = _fake_fb_ytdlp(tmp_path, "missing")
    with pytest.raises(ImpersonationUnavailable) as info:
        _ytdlp_at(binary).extract_metadata(FB_REEL, browser="firefox")
    assert "Cannot parse data" in str(info.value), "Chi tiết là lỗi của trang, không phải traceback"
    assert len(calls.read_text().splitlines()) == 2, "lượt chạy lại không cookie chỉ ra đúng lỗi cũ"


def test_impersonation_that_still_fails_is_not_retried_again(tmp_path, browsers):
    browsers["firefox"] = [_row(".facebook.com", "c_user", "1000")]
    binary, calls = _fake_fb_ytdlp(tmp_path, "broken")
    with pytest.raises(RuntimeError) as info:
        _ytdlp_at(binary).extract_metadata(FB_REEL, browser="firefox")
    assert not isinstance(info.value, ImpersonationUnavailable)
    runs = calls.read_text().splitlines()
    # có cookie → có cookie + Firefox → không cookie + Firefox
    assert len(runs) == 3 and all("--impersonate firefox" in r for r in runs[1:])
    assert "--cookies" in runs[1] and "--cookies" not in runs[2]


def test_other_sites_are_never_impersonated(tmp_path, browsers):
    binary, calls = _fake_fb_ytdlp(tmp_path, "ok")
    with pytest.raises(RuntimeError):
        _ytdlp_at(binary).extract_metadata("https://www.bilibili.com/video/BV13x41117TL", browser="none")
    assert "--impersonate" not in calls.read_text()


def test_dispatcher_asks_to_install_curl_cffi_not_to_log_in_or_update(tmp_path, monkeypatch, browsers):
    binary, _ = _fake_fb_ytdlp(tmp_path, "missing")
    d = MediaDispatcher()
    d.ytdlp.binary_path = binary
    monkeypatch.setattr(d.resolver, "resolve_url", lambda url, expected_platform=None: type(
        "R", (), {"is_shortened": False, "resolved_url": url})())
    monkeypatch.setattr(d.gallery, "extract_gallery", lambda *a, **k: (_ for _ in ()).throw(
        RuntimeError("gallery-dl extract thất bại: Unsupported URL")))
    monkeypatch.setattr(d.web_scraper, "extract", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("không có video")))
    # Khách (chưa đăng nhập): trước đây "Cannot parse data" luôn bị báo là cần đăng nhập
    with pytest.raises(RuntimeError) as info:
        d.extract(FB_REEL, browser="none")
    msg = str(info.value)
    assert msg.startswith("Facebook vừa thay đổi") and "thiếu thư viện curl_cffi" in msg
    assert "pip install --upgrade curl_cffi" in msg
    assert "yêu cầu đăng nhập" not in msg and "Bản mới nhất" not in msg
