"""Trim the white border off each diagram so that it can be printed larger on the page."""
import os, sys
from PIL import Image, ImageChops

SRC = "d:/COMSATS/FYP/khojlo/docs/requirements/diagrams"
DST = sys.argv[1]
os.makedirs(DST, exist_ok=True)
NAMES = ["activity_diagram", "architecture_conceptual", "architecture_layered", "class_diagram",
         "component_diagram", "deployment_diagram", "erd_core", "gantt_chart",
         "package_backend", "package_flutter", "sequence_customer", "sequence_owner", "sequence_admin", "sequence_ssd",
         "ssd_customer", "ssd_owner", "ssd_admin", "use_case"]
for n in NAMES:
    im = Image.open(f"{SRC}/{n}.png").convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 14 else 0)
    bb = diff.getbbox()
    m = 24
    box = (max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m))
    out = im.crop(box)
    out.save(f"{DST}/{n}.png", optimize=True)
    print(n, im.size, "->", out.size, f"{out.width * out.height / (im.width * im.height):.0%} of area")
