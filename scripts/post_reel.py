"""Post the next unposted episode from the spreadsheet as an Instagram Reel."""
import json, os, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import openpyxl
import requests
import subprocess

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT / "science_series_all_46_episodes_captions_keywords_hashtags.xlsx"
STATE = ROOT / "state" / "posted.json"
VIDEOS = ROOT / "videos"
VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
IST = ZoneInfo("Asia/Kolkata")


def episodes():
    rows = list(openpyxl.load_workbook(SHEET, read_only=True)["All Episodes"].iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if r and r[0] == "Ep #")
    for row in rows[head + 1:]:
        ep = dict(zip(rows[head], row))
        if ep.get("Ep #"):
            yield ep


def caption_of(ep):
    text = (f"{ep['Post Caption'].strip()}\n\n"
            f"Keywords: {ep['Keywords'].strip()}\n\n"
            f"{ep['All 5 Hashtags [Auto]'].strip()}")
    if len(text) > 2200:
        sys.exit(f"Episode {ep['Ep #']}: caption is over 2200 characters")
    return text


def api(method, url, token, **kwargs):
    headers = {"Authorization": f"OAuth {token}", **kwargs.pop("headers", {})}
    res = requests.request(method, url, headers=headers, timeout=600, **kwargs)
    if not res.ok:
        raise RuntimeError(f"Instagram API error {res.status_code}: {res.text}")
    return res.json()


def record(posted, ep, media_id):
    posted.append({"ep": ep["Ep #"], "media_id": media_id,
                   "date": datetime.now(IST).date().isoformat()})
    STATE.write_text(json.dumps(posted, indent=2) + "\n")


def publish(user, token, video, caption):
    box = api("POST", f"{GRAPH}/{user}/media", token, data={
        "media_type": "REELS", "upload_type": "resumable",
        "caption": caption, "share_to_feed": "true"})["id"]

    with video.open("rb") as f:
        api("POST", f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{box}", token,
            data=f, headers={"offset": "0", "file_size": str(video.stat().st_size)})

    for _ in range(60):  # up to 15 minutes of processing
        status = api("GET", f"{GRAPH}/{box}", token, params={"fields": "status_code,status"})
        if status["status_code"] == "FINISHED":
            break
        if status["status_code"] in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Video rejected: {status}")
        time.sleep(15)
    else:
        raise RuntimeError("Timed out waiting for Instagram to process the video")

    return api("POST", f"{GRAPH}/{user}/media_publish", token, data={"creation_id": box})["id"]

def prepare(video):
    print(f"Original file size: {video.stat().st_size / 1e6:.2f} MB")
    out = Path("/tmp/reel.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
               "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1",
        "-c:v", "libx264", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(out)
    ], check=True)
    return out

def main():
    dry = os.getenv("DRY_RUN") == "true"
    scheduled = os.getenv("EVENT") == "schedule"
    posted = json.loads(STATE.read_text())
    today = datetime.now(IST).date().isoformat()

    if scheduled and any(p["date"] == today for p in posted):
        print("Already posted today.")
        return

    done = {p["ep"] for p in posted}
    queue = [e for e in episodes()
             if e["Ep #"] not in done and str(e["Status"]).strip().lower() != "complete"]
    if not queue:
        print("All episodes are posted. Add more rows and videos.")
        return

    user, token = os.getenv("IG_USER_ID"), os.getenv("IG_ACCESS_TOKEN")
    if not dry and not (user and token):
        sys.exit("Add the IG_USER_ID and IG_ACCESS_TOKEN repository secrets")

    recent = []
    if user and token:  # also checks that the token works during a dry run
        recent = api("GET", f"{GRAPH}/{user}/media", token,
                     params={"fields": "id,caption", "limit": 50}).get("data", [])

    for ep in queue:
        # Guard against double posts (manual upload, or a run that failed to save)
        match = next((m for m in recent
                      if (m.get("caption") or "").startswith(ep["Post Caption"].strip())), None)
        if not match:
            break
        print(f"Episode {ep['Ep #']} is already on Instagram, skipping.")
        if not dry:
            record(posted, ep, match["id"])
    else:
        print("Nothing left to post.")
        return

    video = VIDEOS / ep["Video File"].strip()
    if not video.is_file():
        sys.exit(f"Missing video: videos/{video.name}")
    caption = caption_of(ep)
    print(f"Episode {ep['Ep #']}: {ep['Episode Title']}\nFile: {video.name}\n\n{caption}\n")
    if dry:
        print("DRY RUN: nothing was posted.")
        return

    if scheduled:
        now = datetime.now(IST)
        wait = (now.replace(hour=10, minute=0, second=0, microsecond=0) - now).total_seconds()
        if wait > 0:
            time.sleep(wait)

    media_id = publish(user, token, prepare(video), caption)
    record(posted, ep, media_id)
    print(f"Posted. Media ID: {media_id}")


if __name__ == "__main__":
    main()
