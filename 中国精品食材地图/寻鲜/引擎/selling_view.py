"""Attach the buyer's source explorer without duplicating the frontend or exporting local notes."""
import json
from datetime import date
from pathlib import Path
from collections import defaultdict
import reputation as rep

PANEL=Path(__file__).with_name('selling_panel.html')
FIELDS='id tag food subject scope statement quote url source published checked locator status note'.split()


def prepare(data,web=None,products=(),day=None):
    from explore import url_ok
    index=(data or {}).get('recognition',{})
    rows=[*index.get('records',[]),*rep.from_products(products)]
    for result in (web,data):
        if result:rows.extend(result.get('sellingPoints',[]))
    checks=[{k:str(c.get(k,'') or '') for k in ['url','checked','mode','error','count']}
            for c in index.get('checks',[]) if url_ok(c.get('url'))]
    groups=defaultdict(list)
    expired=set()
    for p in rep.unique(rows):
        if not url_ok(p.get('url')):continue
        if p.get('status')==rep.MANUAL and day:
            try:
                if not 0<=(day-date.fromisoformat(p['checked'])).days<=30:
                    expired.add(p['url'])
                    continue
            except (ValueError,KeyError):continue
        groups[p['tag']].append({key:str(p.get(key) or '') for key in FIELDS})
    for c in checks:
        if c['url'] in expired:
            c.update(mode='摘录已到期',count='0')
    # Interleave tags so a long administrative list cannot monopolize the first screen.
    order=[rep.PUBLIC,rep.MANUAL,rep.ARCHIVE,rep.CHECK]
    priority=lambda p:order.index(p['status']) if p['status'] in order else len(order)
    for group in groups.values():group.sort(key=priority)
    ordered=sorted(groups.values(),key=lambda group:priority(group[0]))
    records=[group[i] for i in range(max(map(len,ordered),default=0)) for group in ordered if i<len(group)]
    return dict(records=records,checks=checks,date=index.get('date',''))


def attach(html,payload,auto=False):
    raw=json.dumps(dict(payload,auto=bool(auto)),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return html.replace('</body>',PANEL.read_text(encoding='utf8').replace('/*SELL_DATA*/null',raw)+'</body>',1)
