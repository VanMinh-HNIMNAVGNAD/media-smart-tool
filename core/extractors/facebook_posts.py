"""
Thứ tự bài đăng cho lượt quét tài khoản Facebook.

gallery-dl đi theo album Ảnh của tài khoản: các bài đúng thứ tự mới → cũ, nhưng ảnh
TRONG một bài bị xáo (gần như ngược ID ảnh), và không cho biết ảnh nào cùng bài. Module
này nhận từng ảnh ngay lúc gallery-dl in ra, gom ảnh cùng thời điểm đăng thành một bài,
rồi đọc trang bộ ảnh của chính bài đó để lấy thứ tự thật. Việc đọc chạy nền song song
với lượt quét, tốn hai trang cho mỗi bài từ hai ảnh trở lên.
"""

import json
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Any, Dict, List, Optional, Tuple

from .base import BaseExtractor
from .page_media import MAX_HTML_BYTES, USER_AGENT, load_cookie_jar
from ..cancellation import attach_request, current_request_id, detach_request, raise_if_cancelled
from ..cookies.browser_cookies import get_browser_cookies_txt

ROOT = "https://www.facebook.com"

_POST_ID_RE = re.compile(r'"container_story":\{"post_id":"(\d+)"')
_NODE_ID_RE = re.compile(r'"id":"(\d+)"')


def post_key(meta: Dict[str, Any]) -> Optional[str]:
    """Ảnh cùng bài có cùng thời điểm đăng — dấu hiệu duy nhất gallery-dl đưa ra."""
    if str(meta.get("category") or "").lower() != "facebook" or not meta.get("date"):
        return None
    return f"facebook:{meta.get('user_id') or ''}:{meta['date']}"


class FacebookPosts:
    """Theo dõi các bài đăng của một lượt quét và xếp lại ảnh trong từng bài."""

    _WORKERS = 2
    _FETCH_TIMEOUT = 15
    # Lỗi liên tiếp chừng này lần thì coi như Facebook đang chặn: thôi hỏi thêm
    _MAX_FAILURES = 3

    def __init__(self, browser: Optional[str], last_post: int = 0):
        self._browser = browser
        self._last_post = last_post
        self._seen: Dict[str, int] = {}
        self._jobs: Dict[str, "Future[Optional[Tuple[str, Dict[str, int]]]]"] = {}
        self._pool = ThreadPoolExecutor(max_workers=self._WORKERS, thread_name_prefix="crwl-fb")
        self._parent_req = current_request_id()
        self._failures = 0
        self._opener: Optional[urllib.request.OpenerDirector] = None
        self._opener_lock = threading.Lock()

    # ── Trong lúc quét ───────────────────────────────────────────────────
    def feed(self, line: str) -> bool:
        """Nhận một dòng output.jsonl. True = đã đủ số bài, có thể dừng quét.

        Chỉ báo đủ khi thấy ảnh đầu tiên của bài KẾ TIẾP: lúc đó bài cuối mới trọn vẹn.
        """
        try:
            entry = json.loads(line)
        except ValueError:
            return False
        if not (isinstance(entry, list) and len(entry) > 2 and entry[0] == 3 and isinstance(entry[2], dict)):
            return False
        meta = entry[2]
        key = post_key(meta) or f"photo:{meta.get('id') or entry[1]}"
        self._seen[key] = count = self._seen.get(key, 0) + 1
        if 0 < self._last_post < len(self._seen):
            return True
        if count == 2 and meta.get("id"):
            self._jobs[key] = self._pool.submit(self._resolve, str(meta["id"]))
        return False

    # ── Sau khi quét ─────────────────────────────────────────────────────
    def arrange(self, groups: List[Dict[str, Any]], budget: float) -> None:
        """Xếp lại ảnh trong từng bài (tại chỗ), chờ các trang đang đọc tối đa `budget` giây."""
        wanted = [g for g in groups if g["key"] in self._jobs and len(g["entries"]) > 1]
        wait([self._jobs[g["key"]] for g in wanted], timeout=max(0.0, budget))
        raise_if_cancelled()
        unresolved = 0
        for group in wanted:
            job = self._jobs[group["key"]]
            found = job.result() if job.done() and not job.cancelled() and not job.exception() else None
            entries = group["entries"]
            rank = found[1] if found else {}
            # Trang phải chứa ít nhất hai ảnh của bài thì mới đúng là bộ ảnh của bài này
            if sum(str(e[2].get("id")) in rank for e in entries) < 2:
                unresolved += 1
                continue
            entries.sort(key=lambda e: rank.get(str(e[2].get("id")), len(rank)))
            post_id = found[0]
            user = entries[0][2].get("user_id")
            group["url"] = f"{ROOT}/{user}/posts/{post_id}" if user else None
            for entry in entries:
                entry[2]["post_id"] = post_id
        if unresolved:
            BaseExtractor.warn(f"{unresolved} bài Facebook chưa đọc được thứ tự ảnh — giữ thứ tự của album.")

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    # ── Đọc trang ────────────────────────────────────────────────────────
    def _resolve(self, photo_id: str) -> Optional[Tuple[str, Dict[str, int]]]:
        """(ID bài đăng, vị trí của từng ảnh trong bài), hoặc None."""
        if self._failures >= self._MAX_FAILURES:
            return None
        previous = attach_request(self._parent_req)
        try:
            raise_if_cancelled()
            match = _POST_ID_RE.search(self._fetch(f"{ROOT}/photo/?fbid={photo_id}"))
            if match:
                html = self._fetch(f"{ROOT}/media/set/?set=pcb.{match.group(1)}")
                ids = dict.fromkeys(_NODE_ID_RE.findall(html))
                if photo_id in ids:
                    self._failures = 0
                    return match.group(1), {pid: i for i, pid in enumerate(ids)}
        except Exception as err:  # chỉ mất thứ tự của bài này, không được hỏng lượt quét
            BaseExtractor.warn(f"Không đọc được bài Facebook chứa ảnh {photo_id}: {err}")
        finally:
            detach_request(previous)
        self._failures += 1
        return None

    def _fetch(self, url: str) -> str:
        with self._opener_lock:
            if self._opener is None:
                self._opener = self._build_opener()
        # Thiếu Sec-Fetch-* thì Facebook trả 400 cho trang bộ ảnh
        request = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
        })
        deadline = time.monotonic() + self._FETCH_TIMEOUT
        chunks: List[bytes] = []
        size = 0
        with self._opener.open(request, timeout=self._FETCH_TIMEOUT) as resp:
            while size < MAX_HTML_BYTES and time.monotonic() < deadline:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
        return b"".join(chunks).decode("utf-8", "replace")

    def _build_opener(self) -> urllib.request.OpenerDirector:
        """Đọc cookie một lần cho cả lượt quét (mở kho cookie của trình duyệt khá chậm)."""
        handlers: List[Any] = []
        if self._browser != "none":
            path = get_browser_cookies_txt(self._browser or "auto", domain="www.facebook.com")
            if path and os.path.exists(path):
                try:
                    jar = load_cookie_jar(path)
                finally:
                    os.remove(path)
                if jar is not None:
                    handlers.append(urllib.request.HTTPCookieProcessor(jar))
        return urllib.request.build_opener(*handlers)
