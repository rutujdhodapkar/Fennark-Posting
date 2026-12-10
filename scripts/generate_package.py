from __future__ import annotations
import argparse, base64, datetime as dt, json, os, pathlib, re, sys, time
import requests
TZ=dt.timezone(dt.timedelta(hours=5, minutes=30))
BRANDS=[
 {"page":1,"slug":"devcraft","name":"DevCraft by Fennark","url":"https://devcraft.fennark.xyz","purpose":"hands-on coding internships, practical engineering projects, structured learning paths and portfolio-ready work for students"},
 {"page":2,"slug":"works","name":"Works by Fennark","url":"https://works.fennark.xyz","purpose":"a place for engineering and coding students to discover practical developer opportunities, collaborate with builders and get real project experience"},
 {"page":3,"slug":"sourceyard","name":"SourceYard by Fennark","url":"https://sourceyard.fennark.xyz","purpose":"a marketplace and directory for discovering, showcasing and buying or selling real software projects, source code and developer-built products"}
]
def env(k):
 v=os.getenv(k,"").strip()
 if not v: raise RuntimeError(f"Missing GitHub secret/variable: {k}")
 return v
def gemini(model,payload):
 r=requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={env('GEMINI_API_KEY')}",json=payload,timeout=180)
 if not r.ok: raise RuntimeError(f"Gemini {model} failed {r.status_code}: {r.text[:1200]}")
 return r.json()
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--slot",choices=["morning","evening"],required=True)
 p.add_argument("--out",default="storage")
 p.add_argument("--dry-run",action="store_true")
 a=p.parse_args()
 now=dt.datetime.now(TZ); day=now.day
 slot_index=0 if a.slot=="morning" else 1
 brand=BRANDS[((day-1)*2+slot_index)%3]
 stamp="090000" if a.slot=="morning" else "170000"
 folder=pathlib.Path(a.out)/"fennark-posts"/now.strftime("%Y-%m-%d")/f"{stamp}-page-{brand['page']}-{brand['slug']}"
 folder.mkdir(parents=True,exist_ok=True)
 topic_prompt=f"""Create one high-value LinkedIn campaign concept for {brand['name']}. Audience: Indian engineering students, BTech/B.E./BSc CS students, aspiring developers and coding learners. Main website purpose: {brand['purpose']}. Goal: attract relevant students, earn saves/comments/shares and convert qualified visitors. Avoid generic motivation, fake claims, fake statistics, engagement bait and corporate jargon. Pick a specific useful angle: project idea, practical skill, debugging lesson, internship readiness, developer workflow, portfolio advice or a real product use case. Return JSON with topic, image_prompt, caption, hashtags (array of 4-6), alt_text. Caption must be natural US English, relevant to India, include the exact website URL {brand['url']} and a clear CTA. Image prompt: art-directed editorial campaign visual, visually distinctive, not generic AI art, no purple, no logos, no tiny illegible text, 16:9 LinkedIn landscape, one standalone image."""
 data=gemini("gemini-3.5-flash-lite",{"contents":[{"parts":[{"text":topic_prompt}]}],"generationConfig":{"responseMimeType":"application/json","temperature":0.8}})
 candidates=data.get("candidates") or []
 if not candidates:
  raise RuntimeError("Gemini text model returned no candidates: "+json.dumps(data)[:1200])
 parts=candidates[0].get("content",{}).get("parts",[])
 raw=next((x.get("text","") for x in parts if x.get("text")), "")
 if not raw:
  raise RuntimeError("Gemini text model returned no text: "+json.dumps(data)[:1200])
 raw=raw.strip()
 if raw.startswith("```"):
  raw=re.sub(r"^```(?:json)?\\s*|\\s*```$","",raw,flags=re.I)
 try:
  post=json.loads(raw)
 except json.JSONDecodeError as exc:
  raise RuntimeError(f"Gemini returned invalid JSON: {exc}; response={raw[:1000]}") from exc
 image_prompt=post["image_prompt"]+" Render as a polished 16:9 LinkedIn campaign image, clean typography hierarchy, strong composition, no watermark."
 image=gemini("gemini-3-pro-image",{"contents":[{"parts":[{"text":image_prompt}]}],"generationConfig":{"responseModalities":["TEXT","IMAGE"],"imageConfig":{"aspectRatio":"16:9","imageSize":"2K"}}})
 parts=image["candidates"][0]["content"]["parts"]
 img=next((x.get("inlineData") or x.get("inline_data") for x in parts if x.get("inlineData") or x.get("inline_data")),None)
 if not img: raise RuntimeError("Gemini returned no image payload.")
 image_bytes=base64.b64decode(img["data"])
 (folder/"image.png").write_bytes(image_bytes)
 tags=post.get("hashtags",[])
 caption=post["caption"].strip()
 if brand["url"] not in caption:
  caption += "\n\n" + brand["url"]
 tag_line=" ".join(t if str(t).startswith("#") else "#"+str(t) for t in tags)
 if tag_line:
  caption += "\n\n" + tag_line
 (folder/"caption.txt").write_text(caption,encoding="utf-8")
 metadata={"page":brand["page"],"page_number":brand["page"],"brand":brand["name"],"slot_ist":a.slot,"date_ist":now.strftime("%Y-%m-%d"),"topic":post["topic"],"caption":caption,"hashtags":tags,"website":brand["url"],"alt_text":post.get("alt_text",""),"image_path":str(folder/"image.png"),"status":"ready_for_buffer","audience":"Indian engineering and coding students","growth_goal":{"users":10000,"post_impressions":50000}}
 (folder/"post.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"package":str(folder),"brand":brand["name"],"topic":post["topic"],"image_bytes":len(image_bytes),"dry_run":a.dry_run}))
if __name__=="__main__":
 try: main()
 except Exception as e: print(f"ERROR: {e}",file=sys.stderr); sys.exit(1)
