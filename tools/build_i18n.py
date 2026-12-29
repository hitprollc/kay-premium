"""Turns tools/i18n.txt (creole|fr|en|es|pap|nl) into the file the panel and the server read."""
import json,pathlib
here=pathlib.Path(__file__).parent;out={}
for n,line in enumerate((here/'i18n.txt').read_text(encoding='utf-8').splitlines(),1):
    p=line.split('|');assert len(p)==6,(n,line);assert p[0] not in out,('twice',n,p[0]);assert all(x.count('{}')==p[0].count('{}') and not set(x)&set('<>"') for x in p),('gap or sign',n,line)
    out[p[0]]=dict(zip(('fr','en','es','pap','nl'),p[1:]))
(here.parent/'custom_components/kay_premium/frontend/i18n.json').write_text(json.dumps(out,ensure_ascii=False,indent=0),encoding='utf-8');print(len(out))
