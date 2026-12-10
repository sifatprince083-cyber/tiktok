import json
import logging
import os
import re
import time
from urllib.parse import quote, unquote, urlparse
from flask import Flask, jsonify, request
import requests

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

CREATE_CREDIT = os.environ.get("CREATE_CREDIT", "@SHOFI_CODEX").strip()
CUSTOM_UPSTREAM = os.environ.get("UPSTREAM_API_URL", "").strip()
USER_UPSTREAM = os.environ.get("USER_UPSTREAM_API_URL", "").strip()

DEFAULT_UPSTREAMS = [
    "https://www.tikwm.com/api/",
    "https://tikwm.com/api/",
    "https://api.tiklydown.eu.org/api/download",
    "https://api.tiklydown.eu.org/api/download/v3",
]

CACHE_TTL_SECONDS = 300
_CACHE: dict[str, tuple[float, dict]] = {}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, application/xhtml+xml, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.tiktok.com/",
}

TIKTOK_HOSTS = ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com", "m.tiktok.com")


def clean_tiktok_url(raw_url: str) -> str | None:
    if not raw_url:
        return None
    u = unquote(raw_url).strip().strip("<>\"'")
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    try:
        parsed = urlparse(u)
        host = (parsed.netloc or "").lower()
        if parsed.scheme in ("http", "https") and any(h in host for h in TIKTOK_HOSTS):
            return u
    except Exception:
        return None
    return None


def resolve_tiktok_url(url: str) -> str:
    try:
        resp = requests.get(
            url,
            headers=HEADERS,
            allow_redirects=True,
            timeout=(6, 12),
        )
        final_url = resp.url or url
        if final_url and any(h in (urlparse(final_url).netloc or "").lower() for h in TIKTOK_HOSTS):
            return final_url
    except Exception as exc:
        logging.warning("URL resolve fallback: %s", exc)
    return url


def clean_username(raw_user: str) -> str | None:
    if not raw_user:
        return None
    u = raw_user.strip()
    if "tiktok.com/@" in u:
        u = u.split("tiktok.com/@", 1)[1].split("?", 1)[0].split("/", 1)[0]
    u = u.lstrip("@").strip()
    if re.fullmatch(r"[A-Za-z0-9._]{2,30}", u):
        return u
    return None


def get_upstream_list() -> list[str]:
    urls = []
    if CUSTOM_UPSTREAM:
        urls.append(CUSTOM_UPSTREAM)
    for item in os.environ.get("EXTRA_UPSTREAMS", "").split(","):
        item = item.strip()
        if item and item not in urls:
            urls.append(item)
    for item in DEFAULT_UPSTREAMS:
        if item not in urls:
            urls.append(item)
    return urls


def pick_str(obj: dict, keys: list[str]) -> str | None:
    for k in keys:
        val = obj.get(k)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def pick_int(obj: dict, keys: list[str]) -> int | None:
    for k in keys:
        val = obj.get(k)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.strip().isdigit():
            return int(val.strip())
    return None


def normalize_url(maybe_url: str | None, base: str = "https://www.tikwm.com") -> str | None:
    if not maybe_url:
        return None
    if maybe_url.startswith(("http://", "https://")):
        return maybe_url
    if maybe_url.startswith("/"):
        return base.rstrip("/") + maybe_url
    return None


def parse_video_payload(raw_json: dict, source_url: str) -> dict | None:
    if not isinstance(raw_json, dict):
        return None

    data = raw_json.get("data")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        payload = data[0]
    elif isinstance(data, dict):
        payload = data
    elif isinstance(raw_json.get("result"), dict):
        payload = raw_json["result"]
    else:
        payload = raw_json

    if not isinstance(payload, dict):
        return None

    video_block = payload.get("video") if isinstance(payload.get("video"), dict) else {}

    no_wm = normalize_url(
        pick_str(payload, ["play", "no_watermark", "video_no_watermark", "watermark_free", "video_url", "url"])
        or pick_str(video_block, ["playAddr", "noWatermark", "url"]),
        source_url,
    )
    hd_wm = normalize_url(
        pick_str(payload, ["hdplay", "hd_url", "download_url"])
        or pick_str(video_block, ["hd", "hdPlayAddr"]),
        source_url,
    )
    wm_url = normalize_url(
        pick_str(payload, ["wmplay", "watermark_url", "watermark"]),
        source_url,
    )
    music_url = normalize_url(
        pick_str(payload, ["music", "music_url", "play_url"]),
        source_url,
    )
    cover_url = normalize_url(
        pick_str(payload, ["cover", "origin_cover", "ai_dynamic_cover", "thumbnail", "dynamic_cover"]),
        source_url,
    )

    video_url = no_wm or hd_wm or wm_url
    if not video_url:
        return None

    title = pick_str(payload, ["title", "desc", "description"]) or "TikTok Video"
    author_obj = payload.get("author") if isinstance(payload.get("author"), dict) else {}
    author = (
        pick_str(author_obj, ["nickname", "unique_id", "username"])
        or pick_str(payload, ["author", "nickname", "unique_id"])
        or "Unknown"
    )
    author_avatar = normalize_url(
        pick_str(author_obj, ["avatar", "avatarLarger", "avatarMedium", "avatarThumb"]),
        source_url,
    )

    stats = {
        "plays": pick_int(payload, ["play_count", "views", "view_count"]),
        "likes": pick_int(payload, ["digg_count", "likes", "like_count"]),
        "comments": pick_int(payload, ["comment_count", "comments"]),
        "shares": pick_int(payload, ["share_count", "shares"]),
        "duration_sec": pick_int(payload, ["duration"]),
    }

    caption = (
        f"✅ DOWNLOADED WITHOUT WATERMARK\n"
        f"📝 TITLE: {title}\n"
        f"👑 CREDIT: {CREATE_CREDIT}"
    )

    return {
        "error": False,
        "status": 200,
        "type": "video",
        "playable_in_bot": True,
        "watermark": False if (no_wm or hd_wm) else True,
        "title": title,
        "author": author,
        "author_avatar": author_avatar,
        "cover": cover_url,
        "video_url": video_url,
        "hd_video_url": hd_wm,
        "music_url": music_url,
        "stats": stats,
        "caption": caption,
        "create": CREATE_CREDIT,
    }


def query_video_upstreams(tiktok_url: str) -> tuple[dict | None, list[str]]:
    errors = []
    candidates = [tiktok_url]
    resolved = resolve_tiktok_url(tiktok_url)
    if resolved and resolved != tiktok_url:
        candidates.append(resolved)

    for target_url in candidates:
        for upstream in get_upstream_list():
            for method in ("GET", "POST"):
                try:
                    if method == "GET":
                        resp = requests.get(
                            upstream,
                            params={"url": target_url, "hd": 1},
                            headers=HEADERS,
                            timeout=(6, 15),
                        )
                    else:
                        resp = requests.post(
                            upstream,
                            data={"url": target_url, "hd": 1},
                            headers=HEADERS,
                            timeout=(6, 15),
                        )

                    if resp.status_code != 200:
                        errors.append(f"{upstream} [{method}] -> HTTP {resp.status_code}")
                        continue

                    parsed_json = resp.json()
                    normalized = parse_video_payload(parsed_json, upstream)
                    if normalized:
                        normalized["resolved_url"] = target_url
                        return normalized, errors

                    msg = parsed_json.get("msg") if isinstance(parsed_json, dict) else "no_video_field"
                    errors.append(f"{upstream} [{method}] -> {msg}")
                except Exception as exc:
                    errors.append(f"{upstream} [{method}] -> {str(exc)[:100]}")
    return None, errors


def build_user_caption(info: dict) -> str:
    stats = info.get("stats") or {}
    lines = [
        "👤 <b>TIKTOK USER INFO</b>",
        f"📛 <b>NAME:</b> {info.get('nickname') or info.get('username')}",
        f"🔹 <b>USERNAME:</b> @{info.get('username')}",
    ]
    if info.get("bio"):
        lines.append(f"📝 <b>BIO:</b> {info.get('bio')}")
    if stats.get("followers") is not None:
        lines.append(f"👥 <b>FOLLOWERS:</b> {stats.get('followers')}")
    if stats.get("following") is not None:
        lines.append(f"➕ <b>FOLLOWING:</b> {stats.get('following')}")
    if stats.get("likes") is not None:
        lines.append(f"❤️ <b>LIKES:</b> {stats.get('likes')}")
    if stats.get("videos") is not None:
        lines.append(f"🎬 <b>VIDEOS:</b> {stats.get('videos')}")
    lines.append(f"👑 <b>CREDIT:</b> {CREATE_CREDIT}")
    return "\n".join(lines)


def parse_tiktok_user_html(html_text: str, fallback_username: str) -> dict | None:
    if not html_text:
        return None

    script_match = re.search(
        r'<script[^>]*id=["\']__UNIVERSAL_DATA_FOR_RECEPTION__["\'][^>]*>(.*?)</script>',
        html_text,
        re.DOTALL | re.IGNORECASE,
    )
    if script_match:
        try:
            raw_data = json.loads(script_match.group(1).strip())
            default_scope = raw_data.get("__DEFAULT_SCOPE__", {}) if isinstance(raw_data, dict) else {}
            user_detail = default_scope.get("webapp.user-detail", {}) if isinstance(default_scope, dict) else {}
            user_info = user_detail.get("userInfo", {}) if isinstance(user_detail, dict) else {}
            user_obj = user_info.get("user", {}) if isinstance(user_info, dict) else {}
            stats_obj = user_info.get("stats", {}) if isinstance(user_info, dict) else {}

            if isinstance(user_obj, dict) and (user_obj.get("uniqueId") or user_obj.get("nickname")):
                username = pick_str(user_obj, ["uniqueId"]) or fallback_username
                nickname = pick_str(user_obj, ["nickname"]) or username
                avatar = pick_str(user_obj, ["avatarLarger", "avatarMedium", "avatarThumb"])
                bio = pick_str(user_obj, ["signature"]) or ""
                sec_uid = pick_str(user_obj, ["secUid"])
                user_id = pick_str(user_obj, ["id"])
                region = pick_str(user_obj, ["region"])
                verified = bool(user_obj.get("verified", False))
                private_account = bool(user_obj.get("privateAccount", False))

                data_obj = {
                    "error": False,
                    "status": 200,
                    "type": "user",
                    "username": username,
                    "nickname": nickname,
                    "user_id": user_id,
                    "sec_uid": sec_uid,
                    "bio": bio,
                    "region": region,
                    "verified": verified,
                    "private": private_account,
                    "profile_pic": avatar,
                    "photo_url": avatar,
                    "stats": {
                        "followers": pick_int(stats_obj, ["followerCount"]),
                        "following": pick_int(stats_obj, ["followingCount"]),
                        "likes": pick_int(stats_obj, ["heartCount", "heart"]),
                        "videos": pick_int(stats_obj, ["videoCount"]),
                    },
                    "create": CREATE_CREDIT,
                }
                data_obj["caption"] = build_user_caption(data_obj)
                return data_obj
        except Exception:
            pass

    og_image = None
    og_img_match = re.search(
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.IGNORECASE,
    )
    if og_img_match:
        og_image = og_img_match.group(1).strip()

    og_title = None
    og_title_match = re.search(
        r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.IGNORECASE,
    )
    if og_title_match:
        og_title = og_title_match.group(1).strip()

    og_desc = None
    og_desc_match = re.search(
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.IGNORECASE,
    )
    if og_desc_match:
        og_desc = og_desc_match.group(1).strip()

    if og_image or og_title:
        data_obj = {
            "error": False,
            "status": 200,
            "type": "user",
            "username": fallback_username,
            "nickname": og_title or fallback_username,
            "user_id": None,
            "sec_uid": None,
            "bio": og_desc or "",
            "region": None,
            "verified": False,
            "private": None,
            "profile_pic": og_image,
            "photo_url": og_image,
            "stats": None,
            "create": CREATE_CREDIT,
        }
        data_obj["caption"] = build_user_caption(data_obj)
        return data_obj

    return None


def fetch_tiktok_user(username: str) -> tuple[dict | None, str | None]:
    if USER_UPSTREAM:
        try:
            r = requests.get(
                USER_UPSTREAM,
                params={"username": username, "user": username},
                headers=HEADERS,
                timeout=(6, 15),
            )
            if r.status_code == 200:
                j = r.json()
                p = j.get("data") if isinstance(j.get("data"), dict) else j
                if isinstance(p, dict):
                    pic = pick_str(
                        p,
                        ["profile_pic", "avatar", "avatarLarger", "avatarMedium", "avatarThumb", "cover"],
                    )
                    nick = pick_str(p, ["nickname", "name", "username"]) or username
                    if pic or nick:
                        data_obj = {
                            "error": False,
                            "status": 200,
                            "type": "user",
                            "username": pick_str(p, ["username", "uniqueId"]) or username,
                            "nickname": nick,
                            "user_id": pick_str(p, ["user_id", "id"]),
                            "sec_uid": pick_str(p, ["sec_uid", "secUid"]),
                            "bio": pick_str(p, ["bio", "signature", "description"]) or "",
                            "region": pick_str(p, ["region"]),
                            "verified": bool(p.get("verified", False)),
                            "private": bool(p.get("private", False)),
                            "profile_pic": pic,
                            "photo_url": pic,
                            "stats": p.get("stats") if isinstance(p.get("stats"), dict) else None,
                            "create": CREATE_CREDIT,
                        }
                        data_obj["caption"] = build_user_caption(data_obj)
                        return data_obj, None
        except Exception as exc:
            logging.warning("USER_UPSTREAM failed: %s", exc)

    profile_url = f"https://www.tiktok.com/@{username}"
    try:
        resp = requests.get(profile_url, headers=HEADERS, timeout=(7, 18))
        if resp.status_code == 404:
            return None, "user_not_found"
        if resp.status_code != 200:
            return None, f"tiktok_http_{resp.status_code}"

        parsed = parse_tiktok_user_html(resp.text, username)
        if parsed:
            return parsed, None
        return None, "profile_data_not_found"
    except requests.RequestException as exc:
        return None, f"request_failed: {str(exc)[:120]}"


def cache_get(key: str) -> dict | None:
    item = _CACHE.get(key)
    if not item:
        return None
    expires_at, data = item
    if time.time() > expires_at:
        _CACHE.pop(key, None)
        return None
    return data


def cache_set(key: str, data: dict) -> None:
    if len(_CACHE) > 300:
        oldest_key = next(iter(_CACHE))
        _CACHE.pop(oldest_key, None)
    _CACHE[key] = (time.time() + CACHE_TTL_SECONDS, data)


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def index():
    return jsonify({
        "status": "alive",
        "service": "SHOFI CODEX TikTok API",
        "endpoints": {
            "video": "/tiktok?url=TIKTOK_LINK",
            "user_info": "/info?username=USERNAME",
            "profile": "/user?username=USERNAME",
        },
        "create": CREATE_CREDIT,
    }), 200


@app.route("/tiktok", methods=["GET", "POST"])
@app.route("/tt", methods=["GET", "POST"])
def tiktok_route():
    body = request.get_json(silent=True) or {}
    raw_url = (
        request.args.get("url")
        or request.args.get("link")
        or body.get("url")
        or body.get("link")
        or ""
    ).strip()

    tiktok_url = clean_tiktok_url(raw_url)
    if not tiktok_url:
        return jsonify({
            "error": True,
            "status": 400,
            "msg": "invalid_tiktok_url",
            "hint": "Pass a valid TikTok URL via ?url=https://vt.tiktok.com/...",
            "create": CREATE_CREDIT,
        }), 400

    cache_key = f"video:{tiktok_url}"
    cached = cache_get(cache_key)
    if cached:
        res = dict(cached)
        res["cached"] = True
        return jsonify(res), 200

    result, errors = query_video_upstreams(tiktok_url)
    if not result:
        return jsonify({
            "error": True,
            "status": 502,
            "msg": "all_upstreams_failed",
            "details": errors[-4:],
            "create": CREATE_CREDIT,
        }), 502

    result["cached"] = False
    cache_set(cache_key, result)
    return jsonify(result), 200


@app.route("/info", methods=["GET", "POST"])
@app.route("/user", methods=["GET", "POST"])
@app.route("/profile", methods=["GET", "POST"])
def tiktok_user_route():
    body = request.get_json(silent=True) or {}
    raw_user = (
        request.args.get("username")
        or request.args.get("user")
        or request.args.get("info")
        or request.args.get("id")
        or body.get("username")
        or body.get("user")
        or ""
    ).strip()

    username = clean_username(raw_user)
    if not username:
        return jsonify({
            "error": True,
            "status": 400,
            "msg": "invalid_username",
            "hint": "Pass a TikTok username via ?username=khaby.lame or @khaby.lame",
            "create": CREATE_CREDIT,
        }), 400

    cache_key = f"user:{username.lower()}"
    cached = cache_get(cache_key)
    if cached:
        res = dict(cached)
        res["cached"] = True
        return jsonify(res), 200

    user_data, err = fetch_tiktok_user(username)
    if not user_data:
        status_code = 404 if err == "user_not_found" else 502
        return jsonify({
            "error": True,
            "status": status_code,
            "msg": err or "user_fetch_failed",
            "username": username,
            "create": CREATE_CREDIT,
        }), status_code

    user_data["cached"] = False
    cache_set(cache_key, user_data)
    return jsonify(user_data), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
