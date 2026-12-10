from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

BUFFER_GRAPHQL = "https://api.buffer.com"
BUFFER_UPLOAD_URL = "https://uploads.buffer.com/uploads/url"


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required GitHub Actions secret/variable: {name}")
    return value


def graphql(query: str, variables: dict | None = None) -> dict:
    response = requests.post(
        BUFFER_GRAPHQL,
        headers={
            "Authorization": f"Bearer {required_env('BUFFER_API_KEY')}",
            "Content-Type": "application/json",
        },
        json={"query": query, "variables": variables or {}},
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError("Buffer GraphQL error: " + json.dumps(payload["errors"]))
    return payload.get("data") or {}


def upload_public_image(image_url: str, organization_id: str) -> str:
    response = requests.post(
        BUFFER_UPLOAD_URL,
        headers={
            "Authorization": f"Bearer {required_env('BUFFER_API_KEY')}",
            "Content-Type": "application/json",
            "Prefer": "wait=30",
        },
        json={
            "url": image_url,
            "metadata": {
                "name": "image.png",
                "organizationId": organization_id,
            },
        },
        timeout=75,
    )
    if response.status_code not in (200, 202):
        raise RuntimeError(
            f"Buffer media upload failed ({response.status_code}): {response.text[:1200]}"
        )

    asset = response.json()
    asset_id = asset.get("id")
    if not asset_id:
        raise RuntimeError("Buffer upload response did not include an asset ID.")

    if asset.get("status") == "ready" or response.status_code == 200:
        return asset_id

    query = """
    query GetAssets {
      assets(input: {
        organizationId: "%s"
        ids: ["%s"]
      }) {
        edges {
          node { id status }
        }
      }
    }
    """ % (organization_id, asset_id)

    delay = 5
    for _ in range(7):
        time.sleep(delay)
        data = graphql(query)
        edges = ((data.get("assets") or {}).get("edges") or [])
        node = next((edge.get("node") for edge in edges if edge.get("node", {}).get("id") == asset_id), None)
        if node and node.get("status") == "ready":
            return asset_id
        if node and node.get("status") == "failed":
            raise RuntimeError(f"Buffer could not process image asset {asset_id}.")
        delay = min(delay * 2, 60)

    raise RuntimeError(f"Buffer image asset {asset_id} did not become ready in time.")


def create_buffer_post(channel_id: str, caption: str, asset_id: str) -> dict:
    mutation = """
    mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess {
          post { id status dueAt text }
        }
        ... on MutationError {
          message
        }
      }
    }
    """
    data = graphql(mutation, {
        "input": {
            "channelId": channel_id,
            "text": caption,
            "schedulingType": "automatic",
            "mode": "addToQueue",
            "assets": [{"image": {"id": asset_id}}],
        }
    })
    result = data.get("createPost") or {}
    if result.get("message"):
        raise RuntimeError("Buffer rejected the post: " + result["message"])
    post = result.get("post")
    if not post or not post.get("id"):
        raise RuntimeError("Buffer did not confirm post creation: " + json.dumps(result))
    return post


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--package-dir", required=True)
    parser.add_argument("--image-url", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    package_dir = Path(args.package_dir)
    metadata_path = package_dir / "post.json"
    caption_path = package_dir / "caption.txt"
    image_path = package_dir / "image.png"

    for path in (metadata_path, caption_path, image_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required package file is missing: {path}")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    caption = caption_path.read_text(encoding="utf-8").strip()
    if not caption:
        caption = str(metadata.get("caption") or metadata.get("post") or metadata.get("text") or "").strip()
    if not caption:
        raise RuntimeError("Post caption is empty.")
    if len(caption) > 3000:
        raise RuntimeError(f"LinkedIn caption is too long ({len(caption)} characters).")

    website = str(metadata.get("website") or "").strip()
    if website and website not in caption:
        raise RuntimeError(f"Caption is missing the required brand link: {website}")

    channel_id = required_env("BUFFER_CHANNEL_ID")
    if args.dry_run:
        print(json.dumps({
            "dryRun": True,
            "package": str(package_dir),
            "topic": metadata.get("topic"),
            "captionCharacters": len(caption),
            "imageUrl": args.image_url,
            "channelConfigured": bool(channel_id),
            "message": "Package validation passed. No Buffer upload or post was created."
        }, indent=2))
        return 0

    organization_id = required_env("BUFFER_ORGANIZATION_ID")
    asset_id = upload_public_image(args.image_url, organization_id)
    post = create_buffer_post(channel_id, caption, asset_id)

    print(json.dumps({
        "status": post.get("status"),
        "postId": post["id"],
        "dueAt": post.get("dueAt"),
        "assetId": asset_id,
        "topic": metadata.get("topic"),
        "imageUrl": args.image_url,
    }, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
