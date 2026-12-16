import os, glob, time, html
items = sorted(glob.glob("videos/*.mp4")) + sorted(glob.glob("slides/slide-*.jpg"))
def tag(p):
    v = f"{p}?{int(os.path.getmtime(p))}"
    m = f'<video src="{v}" autoplay loop muted playsinline></video>' if p.endswith(".mp4") else f'<img src="{v}">'
    return f'<figure>{m}<figcaption>{html.escape(os.path.basename(p))}</figcaption></figure>'
cards = "".join(tag(p) for p in items)
status = open("status.txt").read() if os.path.exists("status.txt") else "working..."
open("preview.html", "w").write(f"""<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=45>
<title>SDV deck - live build</title><style>body{{font-family:Arial,sans-serif;background:#0f2a4a;color:#fff;margin:20px}}
h1{{font-size:20px}}#s{{color:#7ee0df;margin-bottom:14px}}div{{display:grid;grid-template-columns:repeat(auto-fill,minmax(560px,1fr));gap:16px}}
figure{{margin:0;background:#fff;border-radius:10px;padding:8px}}img,video{{width:100%;border-radius:6px}}figcaption{{color:#1b2430;font-size:12px;margin-top:6px}}</style>
<h1>Eclipse SDV deck - live build preview</h1><p id=s>{html.escape(status)} &nbsp;|&nbsp; updated {time.strftime('%H:%M:%S')}</p><div>{cards}</div>""")
