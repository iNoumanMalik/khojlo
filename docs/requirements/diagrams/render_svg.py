"""Render one or more SVG files to 2x PNG with headless Chrome: python render_svg.py name1 name2 ... (no extension)."""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
CH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
for name in sys.argv[1:]:
    svg = open(os.path.join(HERE, name + ".svg"), encoding="utf-8").read()
    w, h = map(int, re.search(r'width="(\d+)" height="(\d+)"', svg).groups())
    html = os.path.join(tempfile.gettempdir(), name + "_wrap.html")
    open(html, "w", encoding="utf-8").write(f"<html><body style='margin:0'>{svg}</body></html>")
    out = os.path.join(HERE, name + ".png")
    subprocess.run([CH, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={w},{h}", "--virtual-time-budget=4000", f"--screenshot={out}", "file:///" + html.replace("\\", "/")],
                   capture_output=True)
    print(name, w, h, os.path.getsize(out))
