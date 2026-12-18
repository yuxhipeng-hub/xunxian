"""On-demand new product discovery. Uses only the three services selected in Settings."""
from collections import Counter
from copy import deepcopy
from datetime import date,timedelta
import re

from harvest import Pass, D, QUALIFY, stamp, ApiError, now
from harvest_extract import clean, extract
from harvest_bind import build
from harvest_publish import convert
from harvest_details import summarize, enrich
from harvest_target import details_queries, review, apply_review

CHANNELS=('新品种 发布 试种 首次挂果','农博会 推介 新品 首次上市','研究所 品种审定 成果转化','品鉴会 获奖 新品种 示范基地')
SIGNAL=re.compile('新品种|育成|选育|审定|新上市|首发|首次|首批|首秀|新品发布|试种|新品推介|首次挂果|首季|亮相|获奖|品鉴会')
BATCH=8

def next_partitions(path,stats):
    ids=[i for i,d in enumerate(D) if d['path'][:len(path)]==path]
    if not ids or len(path)>3:raise ApiError('请选择一个商品分区或上级目录。')
    counts=stats.get('arrivalVisits',{})
    return sorted(ids,key=lambda i:(counts.get(str(i),0),i))[:BATCH]

def recent_docs(row,old,day):
    cutoff=(day-timedelta(days=90)).isoformat()
    seen=set()
    docs=[]
    for d in row['docs']:
        key=stamp(d['text'])
        if (not cutoff<=d['date']<=day.isoformat() or key in old or key in seen
            or not SIGNAL.search(d['title']+' '+d['text'])):continue
        seen.add(key)
        docs.append(d)
    return dict(row,docs=docs)

def new_only(matches,known):
    for (i,n),records in matches.items():
        if (i,clean(n)) in known:continue
        hits=[r for r in records if r['latest'] and SIGNAL.search(r['fields'].get('event',''))]
        if hits:yield i,n,hits

def refresh(settings,api,path,progress,expected=None):
    old=next((r for r in reversed(settings.history) if r.get('catalogue',{}).get('discovery')),None)
    if not old:raise ApiError('尚未载入品种资料。')
    report=deepcopy(old)
    c=report['catalogue']
    stats=c['discovery']
    ids=next_partitions(path,stats)
    if expected is not None and expected!=ids:
        raise ApiError('新品轮查进度已更新，请重新确认分区。')
    visits=stats.setdefault('arrivalVisits',{})
    h=Pass.start(settings,ids,api,progress)
    h.save(prior=[],base=None,scope=path,incremental=True)
    api.limits={'search':len(ids)+8,'chat':18,'fetch':0}
    jobs=[]
    for i in ids:
        g=D[i]['path'][2]
        ch=CHANNELS[visits.get(str(i),0)%len(CHANNELS)]
        jobs.append(dict(ids=[i],layer='查新品',query=f'{QUALIFY.get(g,g)} {ch} after:{h.day-timedelta(days=90)}'))
    h.v.write('plan',jobs)
    progress('查新品 · '+'、'.join(D[i]['path'][2] for i in ids))
    # Keep the unfiltered response in a separate encrypted checkpoint.
    h.pool([('raw'+stamp(j),j) for j in jobs],h.query,4)
    oldtext=set(stats.get('arrivalDigests',[]))
    accepted=[];done=[];terms=[]
    for job in jobs:
        row=h.v.read('raw'+stamp(job))
        if 'docs' not in row:raise ApiError('新品检索返回异常，已保留原资料。')
        if not row.get('error'):done.append(job['ids'][0])
        i=job['ids'][0]
        result=recent_docs(row,{k[4:] for k in oldtext if k.startswith(f'{i:03}:')},h.day)
        h.v.write('q'+stamp(job),result)
        accepted.extend(f'{i:03}:'+stamp(d['text']) for d in result['docs'])
        terms.append({k:row[k] for k in ('layer','query','hits','error')})
    if not done:raise ApiError('本次新品查询未成功，保留上次结果。')
    by_path={tuple(x['path']):i for i,x in enumerate(D)}
    known={(by_path[tuple(p['selection']['path'][:3])],clean(p['name'])) for p in c['discoveries']}
    new=[];pending=[]
    if accepted:
        extract(h)
        matches,_,_,pending=build(h)
        if not h.state.get('validBatches'):raise ApiError('本轮原文提取未完成，未移动检索进度。')
        for i,n,rows in new_only(matches,known):
            p=convert(i,n,rows,h)
            if p['id'] in {v['id'] for v in c['discoveries']}:continue
            p['lead']['arrival']=h.tag
            new.append(p)
        c['discoveries'].extend(new)
        if new:
            enrich(c,h.entries(),scope={p['id'] for p in new})
            todo=sorted(new,key=lambda p:(p['lead']['dimensions'],-p['lead']['count']))
            room=max(0,min(8,api.limits['search']-sum(r['kind']=='search' for r in api.calls),
                         4*(api.limits['chat']-sum(r['kind']=='chat' for r in api.calls))))
            if room:
                more=details_queries(h,c,todo,limit=2,max_search=room)
                uids=list(dict.fromkeys(j['uid'] for j in more if not j['error']))
                if uids:
                    review(h,c,more,uids)
                    apply_review(h,c,more,uids)
                terms.extend({k:j[k] for k in ('layer','query','hits','error')} for j in more)
    if not pending:
        for i in done:visits[str(i)]=visits.get(str(i),0)+1
        stats['arrivalDigests']=list(dict.fromkeys([*stats.get('arrivalDigests',[]),*accepted]))[-5000:]
    selected={D[i]['path'][2] for i in ids}
    for v in c['discoveries']:
        if v['goods'] not in selected:continue
        lead=v['lead']
        if lead.get('latest') and lead.get('date','') < (h.day-timedelta(days=365)).isoformat():lead['latest']=False
    summarize(c,scope={p['id'] for p in new})
    counts=Counter(tuple(p['selection']['path']) for p in c['discoveries'])
    for cov in c['coverage']:cov['candidates']=counts[tuple(cov['path'])]
    pages={d['url']:d for d in c['pages']}
    for p in new:
        for e in p['evidence']:
            if e['url'] not in pages:
                pages[e['url']]=dict(id=len(pages)+1,title=e['title'],url=e['url'],date=e['date'],site=e['source'],
                    status='新品资料',error='',reasons=[],dateOk=bool(e['date']),titleOk=True)
    c['pages']=list(pages.values())
    c['counts']['pagesWithText']=len(pages)
    usage=h.ledger(True)['usage']
    stats.update(total=len(c['discoveries']),first=len(new),latest=sum(p['lead']['latest'] for p in c['discoveries']),
                 arrivalTag=h.tag,pages=len(pages))
    stats.setdefault('arrivalRuns',[]).append(dict(date=h.state['started'],queries=terms,found=len(new),read=len(accepted),
        pending=len(pending),usage=usage,model=api.model,completed=len(done),parts=[D[i]['path'][2] for i in ids]))
    if 'scope' in report:
        report['scope'].update(path=path,query=(path[-1] if path else '全部食材')+' · 查新品')
    report.update(generated=now(),asOf=h.day.isoformat())
    h.v.write('report',report)
    return report
