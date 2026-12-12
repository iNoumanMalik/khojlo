import fitz, json, re, sys
pdf, meta, out = sys.argv[1:4]
m = json.load(open(meta, encoding='utf-8'))
doc = fitz.open(pdf)
norm = lambda s: re.sub(r'\s+', ' ', s.replace('\u00a0', ' '))
texts = [norm(p.get_text()) for p in doc]
# first page of the list of tables
lot = next(i for i, t in enumerate(texts) if 'LIST OF TABLES' in t)
ch1 = next(i for i in range(lot + 1, len(texts)) if 'Chapter 1: Introduction and Problem Definition' in texts[i])
pages, missing = {}, []
def seq(items, key):
    p = ch1
    for it in items:
        k = key(it)
        j = next((i for i in range(p, len(texts)) if norm(k) in texts[i]), None)
        if j is None: missing.append(k); continue
        pages[k if isinstance(it, str) else k] = j - ch1 + 1
        p = j
seq([e['text'] for e in m['toc']], lambda x: x)
seq([f['label'] + ':' for f in m['figs']], lambda x: x)
seq([t['label'] + ':' for t in m['tabs']], lambda x: x)
# keys for figs/tabs without the colon
pages = {(k[:-1] if k.endswith(':') else k): v for k, v in pages.items()}
json.dump(pages, open(out, 'w', encoding='utf-8'), indent=1)
print('front pages:', ch1, 'total pages:', len(texts), 'entries:', len(pages), 'missing:', missing)
