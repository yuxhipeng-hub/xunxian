"""Materialize discoveries without turning a research lead into verified batches or wholesale quotes."""
from copy import deepcopy
from collections import Counter,defaultdict
from datetime import datetime
import json,csv,re,sys
from harvest import Pass,stamp,D,OUT,now,Vault,ApiError
from harvest_bind import build,period,clean,PROVINCES
from layer_evidence import prepare
from layer_project import assemble
from layer_verify import global_request

def score(r):
    f=r['fields']
    return 10*('origin'in f)+8*('season'in f)+6*('taste'in f)+5*r['latest']+4*('event'in f)+2*('org'in f)+int(r['mode']=='区域商品名')
def convert(i,n,records,h,previous=None):
    seq=sorted(records,key=lambda r:(score(r),r['evidence']['date']),reverse=True)
    head=seq[0];raw=head['name'];label=re.sub(r'\s+(?=\d|号)','',raw)
    cat,sub,goods=path=D[i]['path']
    uid='lead-'+stamp([path,n])
    fields=head['fields'];layers={};evidence=[];seen=set()
    def attach(r):
        ev=r['evidence'];finger=ev['url'],ev['text']
        if finger not in seen:
            seen.add(finger);evidence.append(ev)
        return next(j for j,e in enumerate(evidence) if (e['url'],e['text'])==finger)
    def link(k,v,r=head):layers[k]={'value':v,'index':attach(r)}
    link('variety',label)
    # Choose evidence per attribute, never let a strong origin hide an independent taste or date.
    for k in ('origin','taste','season'):
        record=next((z for z in seq if z['fields'].get(k)),None)
        if record:link(k,('时令 · ' if k=='season' else '')+record['fields'][k],record)
    season=layers.get('season',{}).get('value','')
    event=next((z for z in seq if z['latest']),next((z for z in seq if z['fields'].get('event')),None))
    if event:link('event',event['fields']['event'],event)
    org=next((z for z in seq if z['fields'].get('org')),None)
    if org:link('organisation',org['fields']['role']+' · '+org['fields']['org'],org)
    for z in seq:attach(z)
    hist=any(r['cycle']=='历史' for r in seq)
    recent=bool(event and event['latest'])
    origin=layers.get('origin',{}).get('value','')
    area={}
    prov=next((p for p in PROVINCES if origin.startswith(p)),'')
    if prov:area['province']=prov
    stage='区域商品' if any(r['fields'].get('regional') for r in seq) else ('新品线索' if recent else '产地线索' if origin else '名单线索' if org else '时令线索' if season else '风味线索' if 'taste' in layers else '名称待核')
    months=period(season) if season else []
    info=dict(stage=stage,latest=recent,first=(previous or {}).get('lead',{}).get('first') or h.tag,
              archive=hist and not previous,updated=bool(previous),date=event['evidence']['date'] if event else evidence[0]['date'],
              source=event['channel'] if event else head['channel'],count=len(set(e['url'] for e in evidence)),
              value=score(head)+4*recent+int(bool(org)),rows=len(seq))
    aliases=list(dict.fromkeys([x['fields']['org'] for x in seq if x['fields'].get('org')]))
    return dict(id=uid,name=label,category=cat,sub=sub,goods=goods,origin=origin,province=prov,
        varieties=[label],alias=' '.join(aliases),owner='',ref=evidence[0]['url'],stage=stage,
        advice='公开资料线索，尚未验样。供应和产季需核实。',evidence=evidence,
        quality=dict(textures=[layers['taste']['value']] if 'taste' in layers else []),lead=info,
        selection=dict(path=path,area=area,sources=[],cultivar=label,aliases=aliases),
        layers=layers,referenceMonths=months,market={})

def base_report(h):
    prior=next((r for r in reversed(h.s.history) if r.get('catalogue')),None)
    if prior and (len(h.ids)<len(D) or prior['catalogue'].get('localFeed')):
        return deepcopy(prior)
    if h.state['base']:
        v=Vault(h.s.vault.path/h.state['base']);meta=v.read('run')
        if meta and v.read('predictions') is not None:
            entries=[v.read(str(j)) for j in range(meta['jobs'])]+(v.read('extra') or [])
            saved={int(i):x for i,x in v.read('selected').items()}
            pred={int(i):x for i,x in v.read('predictions').items()}
            return assemble(entries,saved,pred,v.read('premium'),meta['started'])
    if prior:return deepcopy(prior)
    # New installations can use discovery without an old catalogue.
    return dict(schema='web-1',model=h.api.model,asOf=h.day.isoformat(),generated=now(),
                docs=[],queries=[],targets=[],rejected=[],errors=[],calls=[],sellingPoints=[],citations=[],
                stats=dict(read=0,seconds=0),scope=global_request(h.day)['scope'] if 'scope' in global_request(h.day) else global_request(h.day),
                catalogue=dict(products=[],counts={},audience=[],pages=[],terms=[],coverage=[dict(path=p['path'],query='',hits=0,error='',selected=0,id='',fields=[],sources=0) for p in D]))

def store_csv(p,headers,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(headers)
        for r in rows:w.writerow(["'"+x if isinstance(x,str) and x.startswith(('=','+','-','@','\t','\r')) else x for x in r])

def finish(h,with_details=False):
    if not h.state.get('extracted'):raise ApiError('分区提取尚未完成。')
    report=base_report(h)
    c=report['catalogue'];started=h.state['started']
    prior=next((r['catalogue'] for r in reversed(h.s.history) if r.get('catalogue')),{})
    selected={D[i]['path'][2] for i in h.ids}
    previous={p['id']:p for p in prior.get('discoveries',[])}
    if prior.get('discovery',{}).get('tag')==h.tag:
        earlier=next((r['catalogue'] for r in reversed(h.v.read('previous') or []) if r.get('catalogue')),{})
        previous={p['id']:p for p in earlier.get('discoveries',[])}
    matches,tables,decisions,pending=build(h)
    already={(p['goods'],clean(x)) for p in c.get('products',[]) for x in p['varieties']}
    items={};delta=[];queries=h.entries()+[h.v.read('q'+stamp(j)) for j in h.v.read('follow') or []]
    if not matches and not previous:raise ApiError('未得到可追溯候选，保留上次结果。')
    for (i,n),seq in matches.items():
        uid='lead-'+stamp([D[i]['path'],n])
        old=previous.get(uid)
        x=convert(i,n,seq,h,old)
        if (x['goods'],n) in already:x['lead']['archive']=False
        if old:
            before={(e['url'],e['text']) for e in old['evidence']}
            after={(e['url'],e['text']) for e in x['evidence']}
            other=old
            if old['lead']['value']>x['lead']['value']:other,x=x,deepcopy(old)
            seen={(e['url'],e['text']) for e in x['evidence']}
            for e in [*old['evidence'],*(a['evidence'] for a in seq)]:
                if (e['url'],e['text']) not in seen:
                    x['evidence'].append(e);seen.add((e['url'],e['text']))
            refs={(e['url'],e['text']):j for j,e in enumerate(x['evidence'])}
            for k,field in other['layers'].items():
                if k in x['layers'] and not (k=='event' and other['lead']['latest'] and not x['lead']['latest']):continue
                ev=other['evidence'][field['index']]
                x['layers'][k]=dict(field,index=refs[ev['url'],ev['text']])
            if other['lead']['latest'] and not x['lead']['latest']:
                x['lead'].update(latest=True,date=other['lead']['date'],stage='新品线索')
                x['stage']='新品线索'
            x['lead'].update(updated=bool(after-before),archive=False,count=len({e['url'] for e in x['evidence']}))
        items[x['id']]=x
        delta.append(x)
    for uid,old in previous.items():
        if uid not in items:
            v=deepcopy(old)
            if v['goods'] in selected:v['lead'].update(updated=False,archive=False)
            items[uid]=v
    # A regional label links to names explicitly mentioned together in the same evidence.
    regional=[p for p in items.values() if p['goods'] in selected and p['stage']=='区域商品']
    for umbrella in regional:
        for x in items.values():
            if x['goods']!=umbrella['goods'] or x['id']==umbrella['id']:continue
            if any(umbrella['name'] in e['text'] and x['name'] in e['text'] for e in x['evidence']):
                x['selection']['aliases']=list(dict.fromkeys(x['selection']['aliases']+[umbrella['name']]))
    found=sorted(items.values(),key=lambda x:(x['lead']['value'],x['lead']['date'],x['lead']['count']),reverse=True)
    c['discoveries']=found
    pages={d['url']:deepcopy(d) for d in prior.get('pages',[])} if len(h.ids)<len(D) else {}
    new=set();terms=[]
    for j in [*h.prior_docs(),*queries]:
        for d in j['docs']:
            if d['url'] not in pages:pages[d['url']]=dict(id=len(pages)+1,title=d['title'],url=d['url'],date=d['date'],site=d['site'],status=d['kind'],error='',reasons=[],dateOk=False,titleOk=False)
    for j in queries:
        new.update(d['url'] for d in j['docs'])
        terms.append({k:j[k] for k in ('query','hits','error','layer')})
    for p in found:
        for e in p['evidence']:
            if e['url'] not in pages:pages[e['url']]=dict(id=len(pages)+1,title=e['title'],url=e['url'],site=e['source'],date=e['date'],status='历史摘录',error='',reasons=[],dateOk=False,titleOk=False)
    scope=h.state.get('scope',[] if len(h.ids)==len(D) else [D[h.ids[0]]['path'][0]])
    report['scope'].update(query='全部食材' if not scope else scope[-1]+' · 深度检索',path=scope)
    report.update(generated=now(),asOf=h.day.isoformat(),calls=h.api.calls,model=h.api.model,task=report['scope']['query'])
    usage=h.ledger()
    stats=dict(tag=h.tag,tags=list(dict.fromkeys([*h.state['prior'],h.tag])),base=h.state['base'],
               scanned=len(h.ids),total=len(found),newPages=len(new),pages=len(pages),tasks=len(queries),
               first=sum(p['lead']['first']==h.tag for p in delta),archive=sum(p['lead']['archive'] for p in delta),
               latest=sum(p['lead']['latest'] for p in found),pending=len(pending),
               toCheck=sum(p['lead']['stage']=='名称待核' for p in found),updates=sum(p['lead']['updated'] for p in delta),
               incompleteUsage=usage['incompleteUsage'],chargeSegments=usage['chargeSegments'],
               quotes=sum(len(p['evidence']) for p in found),regions=sum(bool(p['origin']) for p in found),
               dates=sum(bool(p['referenceMonths']) for p in found),rejected=sum(j['error']!='' for j in queries))
    for key in ('detailRuns','foundation','monitor','arrivalVisits','arrivalDigests','arrivalRuns','arrivalTag'):
        if key in prior.get('discovery',{}):stats[key]=deepcopy(prior['discovery'][key])
    for p in found:
        if p['id'] not in previous:continue
        for k in ('seed','arrival','detailTag','detailDate','supplemented','issue','ambiguous','otherCard','otherName'):
            if k in previous[p['id']]['lead']:p['lead'].setdefault(k,previous[p['id']]['lead'][k])
    c.update(discovery=stats,pages=list(pages.values()),terms=terms,usage=usage['usage'],balanceChangeCNY=usage['balanceChangeCNY'],started=started)
    from harvest_details import enrich,doc_source
    enrich(c,doc_source(h),scope={p['id'] for p in found if p['goods'] in selected})
    if with_details:
        from harvest_target import automatic
        automatic(h,c)
        usage=h.ledger(True)
        stats.update(chargeSegments=usage['chargeSegments'],incompleteUsage=usage['incompleteUsage'])
        c.update(usage=usage['usage'],balanceChangeCNY=usage['balanceChangeCNY'])
        pages=c['pages']
        report.update(generated=now(),calls=h.api.calls)
    counts=Counter(tuple(p['selection']['path']) for p in found)
    for i,cov in enumerate(c['coverage']):
        cov['candidates']=counts[tuple(cov['path'])]
        if i in h.ids:
            jobs=[j for j in queries if i in j['ids']]
            cov.update(query=' '.join(j['query'] for j in jobs),hits=sum(j['hits'] for j in jobs),error=' / '.join(j['error'] for j in jobs if j['error']))
    c['counts'].update(pagesWithText=len(pages),searched=sum(bool(x['id'] or x.get('candidates')) for x in c['coverage']))
    report['stats'].update(read=len(pages),seconds=round((datetime.fromisoformat(now())-datetime.fromisoformat(started)).total_seconds()))
    path=OUT/h.tag
    export_details(c,path)
    (path/'发现统计.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    store_csv(path/'候选明细.csv',['标识','大类','细分','商品','发现名称','识别阶段','产地原文','风味','时令','动态','单位及角色','资料日期','来源数量','原文网址','原文摘录'],
       [[p['id'],*p['selection']['path'],p['name'],p['stage'],p['origin'],*(p['layers'].get(k,{}).get('value','') for k in ('taste','season','event','organisation')),p['evidence'][0]['date'],p['lead']['count'],p['evidence'][0]['url'],p['evidence'][0]['text']] for p in found])
    store_csv(path/'分区覆盖.csv',['大类','子类','分区','本轮深查','名称候选','分区时令','分区行情'],[[*r['path'],int(i in h.ids),r['candidates'],int('season' in r['fields']),int('price'in r['fields'])]for i,r in enumerate(c['coverage'])])
    store_csv(path/'表格逐行核对.csv',['分区','原始行号','品种','单位角色','单位','待核原因','网址'],[[D[r['i']]['path'][2],r['line'],r['name'],r['role'],r['org'],r['reason'],r['url']] for r in tables])
    store_csv(path/'候选去向.csv',['分区标识','候选','去向','网址','行号','来源'],[r+['']*(6-len(r)) for r in decisions])
    store_csv(path/'搜索记录.csv',['方向','查询','返回条数','失败原因'],[[r['layer'],r['query'],r['hits'],r['error']] for r in terms])
    if not any('未完成' in r[2] for r in pending):
        from harvest_extract import documents
        h.v.write('indexed',[[i,d['url'],stamp(d['text'])] for i,dd in documents(h).items() for d in dd])
    c['reviewQueue']=[r for r in prior.get('reviewQueue',[]) if r['goods'] not in selected]
    c['reviewQueue'].extend({'goods':D[row['i']]['path'][2],'line':row['line'],'name':row['name'],'org':row['org'],'url':row['url'],'reason':row['reason'] or '序号不连续'} for row in tables if row['reason'] or row['gap'])
    c['reviewQueue'].extend(dict(goods=D[r[0]]['path'][2],line=r[4],name=r[1],org='',url=r[3],reason=r[2])
                            for r in decisions if r[2].startswith('超出本轮范围'))
    c['reviewQueue'].extend(dict(goods=D[i]['path'][2],line=0,name='整页待核',org='',url=u,reason=reason) for i,u,reason in pending if '未完成' in reason)
    h.v.write('pending',pending)
    h.v.write('report',report)
    h.progress(f"累计 {stats['total']} 条，{stats['details']} 条有选品详情。")
    return report

def export_details(c,path):
    from harvest_details import TITLES
    keys=[k for k in TITLES if k!='variety']
    store_csv(path/'品种档案.csv',['标识','商品','品种名称','选品信息项数',*[TITLES[k] for k in keys],'来源网址数'],
        [[p['id'],p['goods'],p['name'],p['lead']['dimensions'],*(p['layers'].get(k,{}).get('value','') for k in keys),p['lead']['count']] for p in c['discoveries']])
    store_csv(path/'详情依据.csv',['标识','商品','品种名称','字段','展示内容','原文摘录','来源','日期','行号','网址'],
        ([p['id'],p['goods'],p['name'],TITLES.get(k,k),f['value'],e['text'],e['title'],e['date'],e['paragraph'],e['url']]
        for p in c['discoveries'] for k,f in p['layers'].items() if k!='variety' for e in [p['evidence'][f['index']]]))

def publish(h):
    from desktop import columns_snapshot
    from buyer_data import payload
    report=finish(h,with_details=not h.state.get('published'))
    if any(k in json.dumps(report,ensure_ascii=False) for k in h.api._keys):raise ApiError('敏感信息校验未通过')
    history=h.s.merged(report)
    board=payload(columns_snapshot(),h.s.last,h.day,history=history)
    assert len(board['products'])==len({x['id'] for x in board['products']})
    assert sum('lead' in x for x in board['products'])==len(report['catalogue']['discoveries'])
    if h.s.vault.read('board')!=h.s.history:raise ApiError('工作台已被其他窗口更新，请重新合并。')
    if h.v.read('previous') is None:h.v.write('previous',h.s.history)
    h.s.vault.write('board',history)
    h.save(published=now())
