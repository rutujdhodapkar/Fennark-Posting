from __future__ import annotations
import argparse, json, os, pathlib, sys
from publish_package import required_env, upload_public_image, create_buffer_post
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--storage",required=True)
 p.add_argument("--slot",choices=["morning","evening"],required=True)
 a=p.parse_args()
 root=pathlib.Path(a.storage)/"fennark-posts"
 candidates=sorted(root.glob("*/"+("090000" if a.slot=="morning" else "170000")+"-page-*"))
 if not candidates: raise RuntimeError("No generated package found for selected slot.")
 folder=candidates[-1]
 meta=json.loads((folder/"post.json").read_text(encoding="utf-8"))
 caption=(folder/"caption.txt").read_text(encoding="utf-8").strip()
 if not caption: raise RuntimeError("Generated caption is empty.")
 if len(caption)>3000: raise RuntimeError("Caption exceeds LinkedIn's 3000-character limit.")
 website=meta["website"]
 if website not in caption: raise RuntimeError("Caption does not include its brand URL.")
 page=int(meta["page"])
 channel_var={1:"BUFFER_CHANNEL_DEVCRAFT",2:"BUFFER_CHANNEL_WORKS",3:"BUFFER_CHANNEL_SOURCEYARD"}.get(page)
 if not channel_var: raise RuntimeError(f"Unexpected page number: {page}")
 os.environ["BUFFER_CHANNEL_ID"]=required_env(channel_var)
 org=required_env("BUFFER_ORGANIZATION_ID")
 relative=(folder/"image.png").relative_to(pathlib.Path(a.storage)).as_posix()
 image_url="https://raw.githubusercontent.com/rutujdhodapkar/Storage/main/"+relative
 asset=upload_public_image(image_url,org)
 post=create_buffer_post(os.environ["BUFFER_CHANNEL_ID"],caption,asset)
 print(json.dumps({"queued":True,"postId":post["id"],"status":post.get("status"),"dueAt":post.get("dueAt"),"brand":meta["brand"],"topic":meta["topic"],"assetId":asset,"imageUrl":image_url},indent=2))
if __name__=="__main__":
 try: main()
 except Exception as e: print("ERROR: "+str(e),file=sys.stderr); sys.exit(1)
