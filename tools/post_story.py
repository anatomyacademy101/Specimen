"""Make today's Specimen Story image and schedule it as an Instagram Story in Buffer.

Run by .github/workflows/daily-story.yml. Needs:
  BUFFER_API_KEY     (GitHub secret)  Buffer API key with posts and assets access
  BUFFER_CHANNEL_ID  (optional)       Buffer channel id of the Instagram account.
                                      If missing, the first Instagram channel found is used.
  POST_TIME          (optional)       Local time to publish, "HH:MM", default 07:00
  POST_TZ            (optional)       Time zone, default America/Chicago
  DRY_RUN            (optional)       "true" = only make the image, don't touch Buffer
"""
import base64, datetime as dt, json, os, pathlib, sys, time, urllib.request, urllib.error
from zoneinfo import ZoneInfo

API = "https://api.buffer.com"
UPLOAD = "https://uploads.buffer.com/uploads"
FIRST_DAY = dt.date(2026, 11, 28)  # Specimen No. 1 (must match the game)
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out"


def log(msg):
    print(msg, flush=True)


def render(n):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((ROOT / "index.html").as_uri())
        page.wait_for_function("typeof window.__specimenStory === 'function'", timeout=20000)
        res = page.evaluate("n => window.__specimenStory(n)", n)
        browser.close()
    if errors:
        raise SystemExit("Game page errors: " + "; ".join(errors))
    data = base64.b64decode(res["jpeg"].split(",", 1)[1])
    OUT.mkdir(exist_ok=True)
    path = OUT / f"specimen-story-no-{n}.jpg"
    path.write_bytes(data)
    return path, res["answer"]


def gql(key, query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Buffer API HTTP {e.code}: {e.read().decode()[:500]}")
    if out.get("errors"):
        raise SystemExit("Buffer API error: " + json.dumps(out["errors"])[:800])
    return out["data"]


def find_channel(key):
    orgs = gql(key, "query { account { organizations { id name } } }")["account"]["organizations"]
    for org in orgs:
        chans = gql(key, "query { channels(input: {organizationId: %s}) { id name service } }" % json.dumps(org["id"]))["channels"]
        for c in chans:
            if c["service"].lower() == "instagram":
                return org["id"], c["id"], c["name"]
    raise SystemExit("No Instagram channel found in Buffer. Connect the Instagram account in Buffer first.")


def org_for_channel(key, channel_id):
    orgs = gql(key, "query { account { organizations { id } } }")["account"]["organizations"]
    for org in orgs:
        chans = gql(key, "query { channels(input: {organizationId: %s}) { id name } }" % json.dumps(org["id"]))["channels"]
        for c in chans:
            if c["id"] == channel_id:
                return org["id"], c["name"]
    raise SystemExit(f"Channel {channel_id} not found in your Buffer organizations.")


def upload(key, org_id, path):
    data = path.read_bytes()
    meta = ",".join(f"{k} {base64.b64encode(v.encode()).decode()}" for k, v in
                    {"filename": path.name, "organizationId": org_id}.items())
    req = urllib.request.Request(UPLOAD, data=data, method="POST", headers={
        "Authorization": f"Bearer {key}", "Tus-Resumable": "1.0.0",
        "Content-Type": "application/offset+octet-stream",
        "Upload-Length": str(len(data)), "Upload-Metadata": meta})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                asset = json.load(r)
                return asset["id"]
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(int(e.headers.get("Retry-After", "10")))
                continue
            raise SystemExit(f"Image upload failed, HTTP {e.code}: {e.read().decode()[:500]}")


CREATE = """mutation($input: CreatePostInput!) {
  createPost(input: $input) {
    __typename
    ... on PostActionSuccess { post { id } }
    ... on MutationError { message }
  }
}"""


def main():
    tz = ZoneInfo(os.environ.get("POST_TZ") or "America/Chicago")
    now = dt.datetime.now(tz)
    n = (now.date() - FIRST_DAY).days + 1
    path, answer = render(n)
    log(f"Made {path.name} (Specimen No. {n}, answer: {answer})")

    key = os.environ.get("BUFFER_API_KEY", "").strip()
    if os.environ.get("DRY_RUN", "").lower() == "true" or not key:
        log("Dry run (or no BUFFER_API_KEY set): image made, nothing sent to Buffer.")
        return

    channel_id = os.environ.get("BUFFER_CHANNEL_ID", "").strip()
    if channel_id:
        org_id, name = org_for_channel(key, channel_id)
    else:
        org_id, channel_id, name = find_channel(key)
    log(f"Posting to Buffer channel: {name}")

    asset_id = upload(key, org_id, path)
    hh, mm = (os.environ.get("POST_TIME") or "07:00").split(":")
    due = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    post = {
        "channelId": channel_id,
        "text": "",
        "schedulingType": "automatic",
        "assets": [{"image": {"id": asset_id}}],
        "metadata": {"instagram": {"type": "story", "shouldShareToFeed": False}},
    }
    if due > now + dt.timedelta(minutes=5):
        post.update(mode="customScheduled", dueAt=due.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z"))
        when = due.strftime("%-I:%M %p %Z")
    else:
        post.update(mode="shareNow")
        when = "now"
    res = gql(key, CREATE, {"input": post})["createPost"]
    if res["__typename"] != "PostActionSuccess":
        raise SystemExit(f"Buffer refused the post ({res['__typename']}): {res.get('message')}")
    log(f"Scheduled Story for {when}. Buffer post id: {res['post']['id']}")


if __name__ == "__main__":
    main()
