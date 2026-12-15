"""Generate the small original, mask-safe HelpMap icon PNG assets using Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw
root = Path(__file__).resolve().parents[1] / "web" / "helpmap" / "icons"
root.mkdir(parents=True, exist_ok=True)
res = 1536
canvas = Image.new("RGB", (res,res), "#0d1624")
d = ImageDraw.Draw(canvas)
def coord(*items):
    return tuple(round(i*res/512) for i in items)
d.ellipse(coord(82,82,430,430), fill="#203955")
d.ellipse(coord(103,103,409,409), outline="#7b9abf", width=res//64)
d.line([coord(127,261),coord(385,261)], fill="#42617f", width=res//92)
d.arc(coord(185,103,327,409),0,360,fill="#42617f",width=res//92)
d.polygon([coord(175,252),coord(256,377),coord(337,252)], fill="#83dfd5")
d.ellipse(coord(169,139,343,313),fill="#83dfd5")
d.ellipse(coord(212,181,300,269),fill="#142a45")
d.line([coord(239,225),coord(273,225)],fill="#fff",width=res//54)
d.line([coord(256,208),coord(256,242)],fill="#fff",width=res//54)
for width in (192,512):
    canvas.resize((width,width),Image.Resampling.LANCZOS).save(root/f"helpmap-{width}.png",optimize=True)
