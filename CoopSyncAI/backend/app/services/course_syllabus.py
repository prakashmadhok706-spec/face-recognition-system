"""Import public YouTube playlist metadata without downloading media."""
import json
import re
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException
from database import CourseSyllabus, CourseModuleProgress


def playlist_id(url):
    parsed = urlsplit(url or "")
    params = parse_qs(parsed.query, keep_blank_values=True)
    if "list" not in params and parsed.path.rstrip("/") != "/playlist":
        return None
    key = params.get("list", [""])[0]
    if (parsed.scheme not in ("http", "https") or
            parsed.hostname not in {"www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com"} or
            not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", key)):
        raise HTTPException(422, "Enter a valid YouTube playlist link.")
    return key


def fetch_playlist(key):
    from yt_dlp import YoutubeDL
    options = dict(extract_flat=True, skip_download=True, quiet=True, no_warnings=True,
                   socket_timeout=12, retries=1, extractor_retries=1, ignoreerrors=False)
    videos = []
    try:
        with YoutubeDL(options) as client:
            data = client.extract_info(f"https://www.youtube.com/playlist?list={key}", download=False)
            for index, item in enumerate(data["entries"], 1):
                if not item or item.get("availability") in ("private", "premium_only", "subscriber_only"):
                    continue
                vid = item.get("id", "")
                title = item.get("title")
                if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) or not title or title in ("[Private video]", "[Deleted video]"):
                    continue
                videos.append(dict(video_id=vid, title=title, duration=item.get("duration"),
                                   thumbnail=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                                   url=f"https://www.youtube.com/watch?v={vid}&list={key}&index={index}"))
    except Exception as exc:
        raise HTTPException(502, "Could not read the YouTube playlist. Check access and try again.") from exc
    if not videos:
        raise HTTPException(422, "No accessible videos found. Use a public or unlisted playlist.")
    return videos


def syllabus(db, course):
    cached = db.get(CourseSyllabus, course.id)
    if cached:
        return json.loads(cached.payload)
    key = playlist_id(course.youtube_url)
    if not key:
        return [dict(module_id=i+1, title=course.title if course.modules_count == 1 else f"Module {i+1}",
                     url=course.youtube_url, thumbnail=course.thumbnail, duration=None)
                for i in range(course.modules_count or 0)]
    videos = fetch_playlist(key)
    for position, video in enumerate(videos, 1):
        video["module_id"] = position
    # Only replace untouched legacy template rows. Never guess which videos were completed.
    for enrollment in course.enrollments:
        rows = db.query(CourseModuleProgress).filter_by(enrollment_id=enrollment.id).all()
        if enrollment.completed_modules or any(r.is_completed or r.score is not None or r.time_spent_minutes for r in rows):
            raise HTTPException(409, "Existing module progress needs review before playlist import.")
        existing = {row.module_id: row for row in rows}
        for video in videos:
            mid = video["module_id"]
            row = existing.pop(mid, None)
            if row is None:
                row = CourseModuleProgress(enrollment_id=enrollment.id, module_id=mid)
                db.add(row)
            row.module_title = video["title"]
        for row in existing.values():
            db.delete(row)
        enrollment.total_modules = len(videos)
    course.modules_count = len(videos)
    db.add(CourseSyllabus(course_id=course.id, payload=json.dumps(videos, ensure_ascii=False)))
    db.flush()
    return videos
