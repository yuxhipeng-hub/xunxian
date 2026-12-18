"""Offline replay for previously collected product report tables. Never infer measurements from prose."""
from pathlib import Path
from collections import defaultdict,Counter
import re, json,sys
from html import escape
from local_feeds import load,atomic,document,cached_articles
from local_cards import PUBLIC_INDEX,CERT,exclusions
from local_merge import BASE,UPDATE,amend_projection
from food_measures import measure_tables

def recover(papers,catalogue,index,articles):
    certs={(n,k) for n,link,k in index}
    blocked=exclusions(articles)
    byname=defaultdict(list)
    for p in catalogue['discoveries']:
        if p['lead'].get('otherCard') or p['lead'].get('ambiguous'):continue
        byname[p['name']].append(p)
    for x in papers:
        doc=x['doc'];link=doc['url']
        if not CERT.fullmatch(link):continue
        t=doc['text']
        name=re.search(r'产品名称\s*\|\s*([^|\n]+)\|\s*产品类别',t)
        certificate=re.search(r'证书编号\s*\|\s*(CAQS-MTYX-\d{7,12})\s',t)
        if not (name and certificate):continue
        n,k=name[1].strip(),certificate[1]
        if n in blocked or k in blocked or (n,k) not in certs:continue
        ps=[p for p in byname[n] if p['goods'] in x['goods'] or any(e.get('url')==link for e in p['evidence'])]
        if len(ps)!=1:continue
        p=ps[0]
        lines=[]
        for text in t.splitlines():
            if '|' not in text:continue
            cells=[a.strip() for a in text.split('|')]
            if len(cells)>1 and '实测值' in cells and '类比参照值' in cells and not cells[0]:
                cells[0]='产品独特性营养品质'
            lines.append('<tr>'+''.join('<td>'+escape(s)+'</td>' for s in cells)+'</tr>')
        result=measure_tables(document('<table>'+''.join(lines)+'</table>'),n)
        seen=set()
        for panel in result:
            items=[pair for pair in panel['items'] if tuple(pair) not in seen]
            if not items:continue
            seen.update(map(tuple,items))
            yield dict(panel,id=p['id'],name=n,goods=p['goods'],url=link,items=items,title='农产品质量安全中心 · '+n+' · '+k)
if __name__=='__main__':
    c=load(BASE)['catalogue'];amend_projection(c,load(UPDATE))
    rows=list(recover(load(Path(sys.argv[1])),c,load(PUBLIC_INDEX),list(cached_articles())))
    print(len(rows),len({r['id'] for r in rows}),sum(len(r['items']) for r in rows),Counter(r['goods'] for r in rows).most_common(6))
    atomic(Path(sys.argv[2]),(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)).encode('utf8'))
