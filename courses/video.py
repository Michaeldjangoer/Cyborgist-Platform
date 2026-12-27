"""Small allowlist helper for embedding lesson videos safely."""
from urllib.parse import parse_qs, urlsplit

ALLOWED_VIDEO_HOSTS = frozenset(
    {
        "youtube.com",
        "youtube-nocookie.com",
        "youtu.be",
        "vimeo.com",
        "player.vimeo.com",
    }
)


def _normalize_host(hostname):
    host = (hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def _is_allowed_host(host):
    if not host:
        return False
    return (
        host in ALLOWED_VIDEO_HOSTS
        or host.endswith(".youtube.com")
        or host.endswith(".youtube-nocookie.com")
        or host.endswith(".vimeo.com")
    )


def _build_embed_src(host, parts, original_url):
    """Convert common YouTube/Vimeo page URLs to embeddable player URLs."""
    path_parts = [part for part in parts.path.split("/") if part]

    if host == "youtu.be" or host.endswith(".youtu.be"):
        if path_parts:
            return f"https://www.youtube.com/embed/{path_parts[0]}"
        return original_url

    is_youtube = host == "youtube.com" or host.endswith(".youtube.com")
    is_youtube_nocookie = host == "youtube-nocookie.com" or host.endswith(
        ".youtube-nocookie.com"
    )
    if is_youtube or is_youtube_nocookie:
        video_id = None
        if parts.path.rstrip("/") == "/watch":
            video_id = parse_qs(parts.query).get("v", [None])[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"embed", "shorts"}:
            video_id = path_parts[1]
        if video_id:
            embed_host = (
                "www.youtube-nocookie.com" if is_youtube_nocookie else "www.youtube.com"
            )
            return f"https://{embed_host}/embed/{video_id}"
        return original_url

    if host == "vimeo.com" or host.endswith(".vimeo.com"):
        video_id = None
        if len(path_parts) >= 2 and path_parts[0] == "video":
            video_id = path_parts[1]
        elif path_parts and path_parts[0].isdigit():
            video_id = path_parts[0]
        if video_id and video_id.isdigit():
            return f"https://player.vimeo.com/video/{video_id}"
        return original_url

    return original_url


def get_video_embed(video_url):
    """Return embed details for an allowed video host, otherwise ``None``.

    Only YouTube and Vimeo hosts are embedded. Every other URL is left for
    the template to render as a plain, safely-attributed external link.
    """
    if not video_url:
        return None
    cleaned = video_url.strip()
    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in {"http", "https"}:
        return None
    host = _normalize_host(parts.hostname)
    if not _is_allowed_host(host):
        return None
    return {
        "src": _build_embed_src(host, parts, cleaned),
        "original_url": cleaned,
        "host": host,
    }
