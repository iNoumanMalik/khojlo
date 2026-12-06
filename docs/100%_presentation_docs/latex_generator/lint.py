import re, glob, sys
BS = "\\"
bad = 0
for f in sorted(glob.glob("sections/chapter[1-6].tex")):
    t = open(f, encoding="utf8").read()
    pat = re.compile(re.escape(BS + "begin{longtable}{") + r"([^\n]*)\}\n(.*?)" + re.escape(BS + "end{longtable}"), re.S)
    for m in pat.finditer(t):
        spec = m.group(1)
        n = len(re.findall(r"(?:L|p)\{[\d.]+cm\}", spec))
        for line in m.group(2).split("\n"):
            if line.endswith(BS + BS + " " + BS + "hline") and not line.startswith(BS + "caption"):
                k = len(re.findall(r"(?<!" + re.escape(BS) + r")&", line))
                if k != n - 1:
                    bad += 1
                    print(f, "cols", n, "amps", k, line[:90])
print("bad rows:", bad)
for f in sorted(glob.glob("sections/chapter[1-6].tex")):
    t = open(f, encoding="utf8").read()
    for pat in [re.escape(BS + BS) + r"\[", re.escape(BS + "textbf{}"), r"\?\?"]:
        for m in re.finditer(pat, t):
            print(f, pat, t[max(0, m.start() - 40):m.start() + 40].replace("\n", " "))
