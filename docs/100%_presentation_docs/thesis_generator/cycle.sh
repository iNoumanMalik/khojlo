set -e
cd "$(dirname "$0")"
rm -f thesis/pages.json
(cd thesis && node build.js ../out/t_A.docx)
powershell -NoProfile -ExecutionPolicy Bypass -File topdf.ps1 -docx "$(cygpath -w $PWD/out/t_A.docx)" -pdf "$(cygpath -w $PWD/out/t_A.pdf)"
python findpages.py out/t_A.pdf out/t_A.docx.meta.json thesis/pages.json 2>/dev/null
(cd thesis && node build.js ../out/t_B.docx pages.json)
powershell -NoProfile -ExecutionPolicy Bypass -File topdf.ps1 -docx "$(cygpath -w $PWD/out/t_B.docx)" -pdf "$(cygpath -w $PWD/out/t_B.pdf)"
python findpages.py out/t_B.pdf out/t_B.docx.meta.json out/pages_B.json 2>/dev/null
python - <<'PY'
import json
a=json.load(open('thesis/pages.json')); b=json.load(open('out/pages_B.json'))
print('diff:', {k:(a[k],b.get(k)) for k in a if a[k]!=b.get(k)})
PY
