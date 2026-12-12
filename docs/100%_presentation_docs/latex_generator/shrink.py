"""Convert the copied diagrams to JPEG (max 2800 px on the long side).

pdfLaTeX embeds a JPEG file as it is, but has to decode and re-encode every PNG on each compile,
so JPEG diagrams make the Overleaf compile much faster.
"""
import glob, os, sys
from PIL import Image

folder = sys.argv[1]
before = after = 0
for f in sorted(glob.glob(os.path.join(folder, "*.png"))):
    before += os.path.getsize(f)
    im = Image.open(f)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    w, h = im.size
    s = min(1.0, 2800 / max(w, h))
    if s < 1.0:
        im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
    out = os.path.splitext(f)[0] + ".jpg"
    im.save(out, "JPEG", quality=88, optimize=True, progressive=False)
    after += os.path.getsize(out)
    os.remove(f)
    print(os.path.basename(out), (w, h), "->", im.size)
print("total KB", before // 1024, "->", after // 1024)
