"""Generate a dated, standalone evidence review. No daemon, database or API credentials."""
import argparse
import premium
import reputation
import json
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
import tempfile

from sources import (BASE, CST, EXPECTED, FEEDS, WATCH, check, collect_columns, download,
                     fetch_group, now, reason, short_hash, supported)
from extract import page_info, agrees
from selection import classify, enrich, unify, PARENTS
from sources import COLUMNS, SUPPORT, BY_FEED, norm
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import time
import re

ROOT=BASE.parent
REPORT=ROOT/'寻鲜.html'
JSON=ROOT/'本轮结果.json'
BY_KEY={f.key:f.name for f in FEEDS}

def measure(data):
    items=data['items']
    auto=[i for i in items if i['via']!='回查']
    auto_urls={i['url'] for i in auto}
    passed=[i for i in items if i['status']=='lead']
    ref=set(data['references'])
    return {
        'links':len(data['catalog']),'matched':sum(bool(i['via']) for i in data['catalog']),
        'checked':len(auto),'read':sum(i['status']!='error' for i in auto),
        'unique':sum(i['status']=='lead' for i in auto),
        'extra':sum(i['via']=='回查' for i in passed),'failed':sum(i['status']=='error' for i in items),
        'duplicates':sum(i['status']=='duplicate' for i in items),
        'excluded':sum(i['status']=='exclude' for i in items),
        'fresh':sum(i['id'] in data['new'] for i in passed),
        'refhit':len(auto_urls & ref),
        'refread':sum(i['status']!='error' and i['url'] in ref for i in items),
        'goodpages':sum(not p['error'] for p in data['pages'])
    }

def inspect(task,raw,today):
    out=dict(task)
    info,paras=page_info(raw,task,today)
    out.update(info)
    if premium.excluded(info['title']):
        return dict(out,status='exclude',error=premium.OUT)
    out['sellingPoints']=reputation.from_paragraphs(dict(out,status='lead'),dict(enumerate(paras,1)),today=today)
    days=(today-date.fromisoformat(info['published'])).days
    if days>out.get('window',30):
        return dict(out,status='exclude',error=f"超过{out.get('window',30)}天的资料期限")
    lead,exclusion=classify(out,paras)
    if lead:
        out.update(lead,status='lead',regionText=','.join(k for k in PARENTS if any(k in p for p in paras[:2])))
        enrich(out,paras)
        # A few shared long literal phrases indicate possible reprints, never independent confirmations.
        phrases=re.split(r'[。！？；\n]', '\n'.join(paras))
        out['phrases']=list(dict.fromkeys(short_hash(norm(p)) for p in phrases if len(norm(p))>=20))[:90]
        for p in [*out['facts'],*(q for x in out['segments'] for q in x['proofs'])]:
            check(p['text'] in paras[p['paragraph']-1] and p['literal'] in p['text'],'证据段落错位')
        check(out['excerpt'] in paras[out['paragraph']-1],'摘录与原段不符')
    else:
        out.update(status='exclude',error=exclusion)
    return out


def version():
    return short_hash(''.join((BASE/n).read_text(encoding='utf8') for n in
                               ('sources.py','run.py','extract.py','selection.py','locations.py','premium.py','discovery.py','reputation.py','卖点标签.json','evidence.json','watch.json')))

def references():
    return dict(WATCH)

def acquire(task,reader,today,old,progress):
    item=dict(task,id=short_hash(task['url']),checked=now(),error='')
    prior=old.get(item['id'])
    try:
        raw=None
        validators={}
        if reader is download:
            headers={}
            if prior and prior['status']=='lead' and prior.get('lane')==task['lane'] and prior['url']==task['url']:
                for tag,header in (('ETag','If-None-Match'),('Last-Modified','If-Modified-Since')):
                    value=prior.get('validators',{}).get(tag,'')
                    if value and re.fullmatch(r'[\x20-\x7e]{1,250}',value):headers[header]=value
            raw=download(task['url'],headers,validators)
            if raw is None:
                check(headers and prior,'收到无对应版本的 304')
                check(not task['title'] or agrees(task['title'],prior['title']),'旧正文与新标题不符')
                check(not task['stamp'] or task['stamp']==prior['published'],'旧正文与新栏目日期不符')
                check(task.get('eventStart')==prior.get('eventStart'),'展期有变需重读')
                gap=(today-date.fromisoformat(prior['published'])).days
                check(0<=gap<=task['window'],'原文已超时')
                current={**prior,**item,'title':prior['title'],'confirmed304':True}
                for key in ('changed','similar','sameAs'):current.pop(key,None)
                return current
        else:
            raw=reader(task['url'])
        result=inspect(item,raw,today)
        result.update(validators=validators,bodyRead=now())
    except EXPECTED as exc:
        result=dict(item,status='error',error=reason(exc))
    progress(('  未能复核 · ' if result['status']=='error' else '  已检查 · ')+
             (result['title'] or result['site'])[:38])
    return result

def run(reader=download,delay=.65,previous=None,today=None,progress=print,watch=True):
    today=today or datetime.now(CST).date()
    started=time.perf_counter()
    ver=version()
    old={i['id']:i for i in (previous or {}).get('items',[]) if i.get('fingerprint')}
    valid=old if previous and previous.get('extractor')==ver else {}
    progress('1/3  分站点读取公开栏目，核对标题、日期及正文…')
    watch_urls=references() if watch else {}
    hosts={}
    for url,feed in COLUMNS.items():
        hosts.setdefault(feed.host,dict(cols={},watch=[]))['cols'][url]=feed
    for url in watch_urls:hosts.setdefault(urlsplit(url).netloc,dict(cols={},watch=[]))['watch'].append(url)
    def worker(entry):
        # Each host finishes its own index before it sees its watchlist. Different hosts can progress independently.
        key,work=entry
        t=time.perf_counter()
        last=0
        def start():
            nonlocal last
            wait=last+delay-time.monotonic()
            if wait>0:time.sleep(wait)
            last=time.monotonic()
        def read(u):
            start()
            return reader(u)
        pages,catalog,tasks=collect_columns(today,read=read,delay=0,columns=work['cols']) if work['cols'] else ([],[],[])
        discovered={task['url'] for task in tasks}
        for task in tasks:
            f=BY_FEED[task['feed']]
            days=f.window if f.lane in ('研究','会展') else (100 if task['via']=='展评' else 30)
            task.update(site=f.name.split(' · ')[0],lane=f.lane,window=days)
        for url in work['watch']:
            if url not in discovered:
                lane=SUPPORT.get(url,{}).get('lane','时令')
                tasks.append(dict(url=url,feed='watch',site=watch_urls[url],title='',stamp='',via='回查',page='',
                    lane=lane,window={'地点':730,'名录':540,'评比':100,'会展':100}.get(lane,30)))
        results=[]
        for task in tasks:
            start()
            results.append(acquire(task,reader,today,valid,progress))
        return pages,catalog,results,dict(host=key,seconds=round(time.perf_counter()-t,2),requests=len(pages)+len(results))
    with ThreadPoolExecutor(max_workers=min(18,len(hosts))) as pool:
        parts=list(pool.map(worker,hosts.items()))
    elapsed=round(time.perf_counter()-started,2)
    progress('2/3  核实果园与产地，检查评比成绩、检测分级与供货限制…')
    pages=[p for part in parts for p in part[0]]
    catalog=[p for part in parts for p in part[1]]
    items=[p for part in parts for p in part[2]]
    items.sort(key=lambda x:x['via']=='回查')
    auto_urls={i['url'] for i in items if i['via']!='回查'}
    progress(f'  发现 {len(catalog)} 个网址，自动选读 {len(auto_urls)} 篇，补充回查 {len(items)-len(auto_urls)} 篇。')
    new=[]
    first={}
    phrases={}
    for item in items:
        if item['status']!='lead':continue
        sig=item['fingerprint']
        if sig in first:
            item.update(status='duplicate',sameAs=first[sig],error='正文去重后仅保留首条')
        else:
            first[sig]=item['id']
            words=set(item.get('phrases',[]))
            for doc,priorwords in phrases.items():
                shared=len(priorwords & words)
                if shared>=2 and (shared>=4 or shared>=min(len(words),len(priorwords))*.35):
                    item['similar']=doc
                    break
            phrases[item['id']]=words
            prior=old.get(item['id'])
            if prior and prior['fingerprint']!=sig:item['changed']=True
            elif previous and not prior:new.append(item['id'])
    targets=unify(items,today)
    data=dict(schema=2,generated=now(),referenceDate=today.isoformat(),prior=(previous or {}).get('generated',''),
              references=list(watch_urls),new=new,pages=pages,catalog=catalog,items=items,targets=targets,extractor=ver,
              performance=dict(network=elapsed,seconds=round(time.perf_counter()-started,2),hosts=[part[3] for part in parts]),
              feeds=[dict(key=f.key,name=f.name,url=f.url,limit=f.cap,lane=f.lane) for f in FEEDS])
    data=premium.screen(data,today)
    data['sellingPoints']=reputation.unique([p for item in items if item['status'] in ('lead','exclude')
                   for p in item.get('sellingPoints',[])])
    data['stats']=measure(data)
    audit(data)
    return data

def audit(data):
    check(data.get('schema') in (1,2),'结果版本不兼容')
    check(data['stats']==measure(data),'统计口径不一致')
    check(len({x['url'] for x in data['items']})==len(data['items']),'文章链接重复')
    index={x['url']:x for x in data['catalog']}
    for row in [*data['pages'],*data['items'],*data['catalog']]:
        check(supported(row['url']),'未登记链接')
    for item in data['items']:
        if item['via']!='回查':
            inp=index[item['url']]
            check(inp['via']==item['via'] and item['page']==inp['page'],'自动发现缺少栏目来源')
        else:
            check(item['url'] in data['references'],'回查来源缺失')
        if item['status']=='lead':
            check(item['paragraph']>0 and item['clue'] in item['excerpt'],'段落或证据无效')
            check(item['published']<=data['referenceDate'],'未来日期')
    if data['schema']==2:
        ids={x['id'] for x in data['items'] if x['status']=='lead'}
        check(len({x['id'] for x in data['targets']})==len(data['targets']),'主体未去重')
        for t in data['targets']:
            check(all(p['source'] in ids and p['literal'] in p['text'] and p['paragraph']>0 for p in t['proofs']),'主体引用不完整')
            if t['rank']<2:
                check(t['geo']['ok'],'乡镇区划未能核对')
                check(t['basis']!='缺品质证据' and t['location'] and t['level']!='待查果园','缺品质或地址')
                check(not any(p['role']=='供货限制' for p in t['proofs']),'已订完仍入选')
    st=data['stats']
    check(len(data['items'])==st['unique']+st['extra']+st['duplicates']+st['failed']+st['excluded'],'文章数对不上')

def render(data):
    audit(data)
    data=premium.screen(data)
    template=(BASE/'view.html').read_text(encoding='utf-8')
    content=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return template.replace('<!--ICONS-->',(BASE/'icons.svg').read_text(encoding='utf-8')).replace('/*PAYLOAD*/null',content)

def save(path,content):
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False,suffix='.part',encoding='utf-8') as temp:
        temp.write(content)
    os.replace(temp.name,path)

def public_board(data,*,open_points=False):
    from buyer_data import render_board
    # A local snapshot of the public feeds only, with the original collection date.
    return render_board(data,today=date.fromisoformat(data['referenceDate']),open_points=open_points)

def review_notes(data):
    # Public column data only. The desktop's encrypted API records never reach this writer.
    rows=['# 高端水果待查记录','',f"公开栏目采集日 {data['referenceDate']}。以下记录尚缺足够证据，均未进入核样清单。",'']
    for r in data.get('investigations',[]):
        name=' · '.join(filter(None,[r['owner'],r['variety'] or r['product']]))
        rows.extend([f"## {name}",'',f"{r['check']}。[查看{r['published']}原文第 {r['paragraph']} 段]({r['url']})",''])
    if not data.get('investigations'):
        rows.append('本轮没有需要追查的记录。')
    return '\n'.join(rows)

def publish(data,*,backup=True):
    data=premium.screen(data)
    html=render(data)
    board=public_board(data)
    # Keep the previous usable page separately, never merge older hits into a fresh run.
    if backup and REPORT.is_file() and JSON.is_file():
        try:
            last=json.loads(JSON.read_text(encoding='utf-8'))
        except (ValueError,OSError):
            last={}
        if last.get('stats',{}).get('unique'):
            shutil.copyfile(REPORT,ROOT/'上轮快照.html')
    save(JSON,json.dumps(data,ensure_ascii=False,indent=2))
    save(REPORT,html)
    save(REPORT.with_name('高端选品.html'),board)
    save(REPORT.with_name('知名卖点.html'),public_board(data,open_points=True))
    save(REPORT.with_name('待查记录.md'),review_notes(data))

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--render',action='store_true',help='重建页面，不联网，不改变采集时间')
    cli.add_argument('--auto-only',action='store_true',help='只读栏目，不执行固定链接回查')
    cli.add_argument('--points-only',action='store_true',help='单独核对公开卖点来源，保留已有的产地采集时间')
    options=cli.parse_args()
    if options.render:
        stored=json.loads(JSON.read_text(encoding='utf-8'))
        if stored.get('schema')!=2:
            print('旧版结果缺少主体证据，请重新采集。')
            return 1
        save(REPORT,render(stored))
        save(REPORT.with_name('高端选品.html'),public_board(stored))
        save(REPORT.with_name('知名卖点.html'),public_board(stored,open_points=True))
        save(REPORT.with_name('待查记录.md'),review_notes(stored))
        return 0
    try:
        old=json.loads(JSON.read_text(encoding='utf-8')) if JSON.is_file() else None
        if old:audit(old)
    except (OSError,ValueError,KeyError,TypeError):
        old=None
    if options.points_only:
        if not old:raise ValueError('请先采集公开栏目。')
        from recognition_sources import collect
        snapshot=collect()
        if not any(not c['error'] for c in snapshot['checks']):
            print('本轮未读到有效卖点原文，保留上次可用快照。')
            return 2
        data=dict(old,recognition=snapshot)
    elif options.auto_only:
        data=run(previous=old,progress=lambda s:print(s,flush=True),watch=False)
    else:
        from recognition_sources import collect
        with ThreadPoolExecutor(max_workers=1) as pool:
            extra=pool.submit(collect)
            data=run(previous=old,progress=lambda s:print(s,flush=True),watch=True)
            data['recognition']=extra.result()
    print('3/3  记录来源与未通过的原因，生成页面…')
    publish(data,backup=not options.points_only)
    if 'recognition' in data:
        logs=data['recognition']['checks']
        print('公开卖点来源直读有结果',sum(not c['error'] for c in logs),'/',len(logs),
              '页，预存摘录',sum(c['mode']=='预存摘录' for c in logs),'页。')
        if options.points_only:
            print('页面',REPORT.with_name('知名卖点.html'))
            return 0 if any(not c['error'] for c in logs) else 2
    stat=data['stats']
    print(f"自动线索 {stat['unique']}，额外回查线索 {stat['extra']}，未能核验 {stat['failed']} 篇。")
    print("原始主体",data['screening']['reviewed'],"高端核样候选",len(data['targets']),"采集秒数",data['performance']['seconds'])
    print('页面',REPORT)
    if not stat['goodpages']:
        print('所有栏目失联，请查看网络。本轮不会沿用旧线索。')
        return 2
    return 0

if __name__=='__main__':
    sys.exit(main())
