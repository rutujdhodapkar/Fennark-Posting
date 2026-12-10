from __future__ import annotations

import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/pages.json").read_text(encoding="utf-8"))
ASSETS = ROOT / "assets"
LOGS = ROOT / "logs"
ASSETS.mkdir(exist_ok=True)
LOGS.mkdir(exist_ok=True)

TZ = ZoneInfo("Asia/Kolkata")
BUFFER_ENDPOINT = "https://api.buffer.com"
OPENAI_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-4.1-mini")
IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required GitHub Actions variable/secret: {name}")
    return value


def buffer_graphql(query: str, variables: dict) -> dict:
    response = requests.post(
        BUFFER_ENDPOINT,
        headers={
            "Authorization": f"Bearer {required_env('BUFFER_API_KEY')}",
            "Content-Type": "application/json",
        },
        json={"query": query, "variables": variables},
        timeout=90,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError("Buffer GraphQL error: " + json.dumps(payload["errors"]))
    return payload.get("data") or {}


def generate_post(page: dict, today: str) -> dict:
    prompt = f"""
You write high-quality LinkedIn content for {page['name']}.
Brand positioning: {page['voice']}
Website that MUST appear exactly once in the post: {page['website']}
Date: {today}

Create one original, useful LinkedIn post for this brand. Avoid generic motivational filler,
fake claims, invented statistics, engagement bait, and repetitive hooks. Give readers a
specific insight or useful takeaway. Sound like a credible technology company, not an AI bot.
Include a natural CTA and 3-5 relevant hashtags. Include the website URL exactly once.
Return valid JSON only with keys: topic, post, image_prompt, alt_text.
image_prompt must describe a single standalone landscape LinkedIn visual (1536x1024 style):
strong art direction, high-end editorial/photojournalistic or clean design, legible composition,
no logos, no watermarks, no fabricated UI text, and visually distinct from the other brands'
generic tech graphics. Do not put any text in the image.
"""
    result = client.chat.completions.create(
        model=OPENAI_MODEL,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are an expert brand editor and LinkedIn strategist. Return only valid JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.9,
    )
    content = result.choices[0].message.content
    if not content:
        raise RuntimeError(f"Empty content response for {page['key']}")
    data = json.loads(content)
    post = data.get("post", "").strip()
    if page["website"] not in post:
        post = post.rstrip() + "\n\n" + page["website"]
    if not post or len(post) > 3000:
        raise RuntimeError(f"Invalid LinkedIn post length for {page['key']}")
    return data


def generate_image(page: dict, image_prompt: str, today: str) -> Path:
    # Separate image generation call per brand. No combined collage.
    response = client.images.generate(
        model=IMAGE_MODEL,
        prompt=image_prompt,
        size="1536x1024",
        quality="high",
        output_format="png",
    )
    b64 = response.data[0].b64_json
    if not b64:
        raise RuntimeError(f"Image model returned no image for {page['key']}")
    output = ASSETS / f"{today}-{page['key']}.png"
    output.write_bytes(base64.b64decode(b64))
    return output


def upload_buffer_asset(path: Path) -> str:
    # Buffer accepts a public URL or a local-file upload session. For local files,
    # request an upload URL and PUT the exact bytes; no credential is needed on the PUT.
    data = buffer_graphql(
        """
        mutation CreateUpload($input: CreateUploadInput!) {
          createUpload(input: $input) {
            ... on Upload { id uploadUrl status }
          }
        }
        """,
        {"input": {"organizationId": required_env("BUFFER_ORGANIZATION_ID"),
                   "fileName": path.name, "fileSize": path.stat().st_size,
                   "mimeType": "image/png"}},
    )
    upload = data.get("createUpload")
    if not upload or not upload.get("uploadUrl") or not upload.get("id"):
        raise RuntimeError("Buffer did not return a usable upload URL and asset ID: " + json.dumps(data))
    with path.open("rb") as f:
        put = requests.put(upload["uploadUrl"], data=f, headers={"Content-Type": "image/png"}, timeout=180)
    put.raise_for_status()
    asset_id = upload["id"]
    # Wait briefly for Buffer to process the uploaded asset.
    for _ in range(12):
        details = buffer_graphql(
            "query Asset($id: ID!) { asset(id: $id) { id status } }",
            {"id": asset_id},
        ).get("asset") or {}
        if details.get("status") == "ready":
            return asset_id
        if details.get("status") == "failed":
            raise RuntimeError(f"Buffer asset processing failed: {asset_id}")
        time.sleep(5)
    raise RuntimeError(f"Buffer asset still not ready after waiting: {asset_id}")


def schedule_post(channel_id: str, post: dict, asset_id: str, due_at: str) -> dict:
    mutation = """
    mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on Post { id status dueAt text }
      }
    }
    """
    variables = {
        "input": {
            "channelId": channel_id,
            "text": post["post"],
            "mode": "customScheduled",
            "dueAt": due_at,
            "schedulingType": "automatic",
            "assets": [{"image": {"id": asset_id, "metadata": {"altText": post.get("alt_text", "")}}}],
        }
    }
    result = buffer_graphql(mutation, variables).get("createPost")
    if not result or not result.get("id"):
        raise RuntimeError("Buffer did not confirm post creation: " + json.dumps(result))
    return result


def main() -> None:
    for secret in ("OPENAI_API_KEY", "BUFFER_API_KEY", "BUFFER_ORGANIZATION_ID"):
        required_env(secret)
    for page in CONFIG["pages"]:
        required_env(page["channelEnv"])

    now = datetime.now(TZ)
    today = now.date().isoformat()
    # The generation job runs at 01:00 IST. Schedule for 10:00 IST to give the
    # three individual media uploads and Buffer scheduling a comfortable margin.
    due_at = (now.replace(hour=10, minute=0, second=0, microsecond=0)
              + (timedelta(days=1) if now.hour >= 10 else timedelta())).isoformat()
    report = {"date": today, "timezone": "Asia/Kolkata", "dueAt": due_at, "posts": []}
    errors = []

    for page in CONFIG["pages"]:
        try:
            generated = generate_post(page, today)
            image_path = generate_image(page, generated["image_prompt"], today)
            asset_id = upload_buffer_asset(image_path)
            scheduled = schedule_post(required_env(page["channelEnv"]), generated, asset_id, due_at)
            report["posts"].append({
                "page": page["name"], "topic": generated.get("topic"),
                "status": scheduled.get("status"), "postId": scheduled["id"],
                "dueAt": scheduled.get("dueAt"), "image": str(image_path.relative_to(ROOT)),
                "assetId": asset_id,
            })
        except Exception as exc:
            errors.append({"page": page["name"], "error": str(exc)})
            print(f"ERROR {page['key']}: {exc}", file=sys.stderr)

    report["errors"] = errors
    report_path = LOGS / f"{today}-report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if errors:
        raise RuntimeError(f"{len(errors)} page(s) failed. See {report_path}")


if __name__ == "__main__":
    main()
