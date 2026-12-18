"""Resident local collector. One writer per installation. No model, vault or private API access."""
from __future__ import annotations
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sys,os,time,traceback
from local_feeds import HOME,CST,atomic,save,load,clock,cached_articles,run_feeds
from local_cards import PUBLIC_INDEX,INDEX_URL,STATE,PAUSE,read,public_index,step,available,plan,card_fact
from local_merge import publish,AUDIT,BASE,store_csv,validate,UPDATE

FJ=HOME/'福建审定'/'有效摘项.json.gz'
NETWORK=HOME/'网络状态.json'
STATUS=HOME/'运行进度.json'
STATS=HOME/'更新统计.json'
LOCK=HOME/'采集.lock'
ACTIVE=HOME/'启用.flag'
RETRY=HOME/'下次刷新.json'
def due(path,interval):
    return not path.is_file() or time.time()-path.stat().st_mtime>interval
@contextmanager
def exclusive():
    HOME.mkdir(parents=True,exist_ok=True)
    with LOCK.open('a+b') as f:
        if not f.tell():f.write(b' ');f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True

def log(e):
    file=HOME/'运行异常.log'
    tail=file.read_bytes()[-128000:] if file.exists() else b''
    atomic(file,tail+(clock()+' '+type(e).__name__+' '+str(e)[:240]+'\n').encode('utf-8','replace'))

def rest(seconds):
    until=time.monotonic()+seconds
    while not PAUSE.exists() and time.monotonic()<until:
        time.sleep(min(1,max(0,until-time.monotonic())))
    return PAUSE.exists()

def refresh(force=False):
    retries=load(RETRY,{})
    def update_index():
        data=public_index(read(INDEX_URL,timeout=300))
        if len(data)<.96*len(load(PUBLIC_INDEX,[])):raise ValueError('单品目录缩水，保留原目录')
        save(PUBLIC_INDEX,data)
    def update_fj():
        from fj_monitor import fetch_updates
        data=fetch_updates(FJ.parent)
        if not data:raise ValueError('审定公告为空')
        save(FJ,data)
    for f,hours,fn in ((NETWORK,6,run_feeds),(FJ,6,update_fj),(PUBLIC_INDEX,168,update_index)):
        if PAUSE.exists():return
        if not force and (not due(f,3600*hours) or retries.get(f.name,0)>time.time()):continue
        try:fn();retries.pop(f.name,None)
        except Exception as e:log(e);retries[f.name]=time.time()+3600
        save(RETRY,retries)

def merge(articles,state):
    from card_inbox import verified_from_cache
    if verified_from_cache(state,articles):save(STATE,state)
    cards=list(available(state,articles))
    sources=load(NETWORK,{})
    sources.update(confirmedProducts=len(cards),fujian=len(load(FJ,[])))
    result=publish(articles,[*load(FJ,[]),*cards],sources)
    if (HOME/'同步到桌面.flag').is_file():
        from catalog_db import release
        from local_merge import amend_projection
        catalogue=load(BASE)['catalogue']
        amend_projection(catalogue,load(UPDATE))
        edition=release(catalogue,HOME)
        save(HOME/'同步状态.json',dict(更新=clock(),批次=edition,详情=result['details'],档案=result['total']))
    tmp=AUDIT/'单品核对.tmp'
    store_csv(tmp,['商品','证书编号','检查日期','核对结果','原因','来源地址','公开索引'],
           ([v['name'],k,v['checked'],'待判定' if v.get('card') and not card_fact(v['card']) else v['status'],v.get('error',''),v.get('ref',''),v['link']]
             for k,v in state.items()))
    try:os.replace(tmp,AUDIT/'单品核对.csv')
    except PermissionError:os.replace(tmp,AUDIT/'单品核对-最新.csv')
    return result
def stamp(run,phase,**kw):
    run.update(kw)
    run.update(状态=phase,最近心跳=clock(),进程=os.getpid())
    save(STATUS,run)

def cycle(run,watch):
    state=load(STATE,{})
    stamp(run,'巡查公告与行情')
    refresh()
    if PAUSE.exists():return
    articles=list(cached_articles())
    index=load(PUBLIC_INDEX,[])
    old={(p['goods'],p['name']) for p in load(BASE)['catalogue']['discoveries'] if p['lead']['dimensions']}
    old.update((r['goods'],r['name']) for r in load(UPDATE,{}).get('facts',[]))
    stats=merge(articles,state)
    gaps=None
    if (HOME/'同步到桌面.flag').is_file():
        from catalog_db import LIVE
        import sqlite3
        from contextlib import closing
        if LIVE.is_file():
            with closing(sqlite3.connect(LIVE.as_uri()+'?mode=ro',uri=True)) as db:
                gaps={(g,n):5-mask.bit_count() for g,n,mask in db.execute(
                    "SELECT c.goods,c.name,q.mask FROM catalogue c JOIN completeness q USING(id) WHERE c.hold=''")}
    queue,c=plan(index,state,articles,old,gaps=gaps)
    errors=0
    next_poll=time.monotonic()+1800
    last=time.monotonic()
    ready=stats['network']['confirmedProducts']
    def progress(phase,n=0,**kw):
        stamp(run,phase,目录条目=len(index),匹配可查=c['eligible'],分区待核=c['unassigned'],冲突或注销=c['conflict'],
              已尝试=len(state),可用单品=ready,本轮待查=max(0,len(queue)-n),已发布=stats['checked'],
              已增补分区=stats['partitions'],有详情=stats['details'],读取失败=sum(v.get('status')=='读取失败' for v in state.values()),**kw)
    progress('准备轮查')
    # A parallel district batch only writes verified cards into the existing
    # inbox. Keep publishing them here while avoiding a second download.
    worker_file=HOME/'县域队列.json'
    if watch and not due(worker_file,105):
        worker=load(worker_file,{})
        if worker.get('status') in ('running','cooldown'):
            progress('县域核对中' if worker['status']=='running' else '等待站点恢复',
                     县域待查=worker.get('remaining'),核验入队=worker.get('staged',0))
            rest(90)
            return
    dirty=False;processed=0
    for i,item in enumerate(queue,1):
        if PAUSE.exists() or (not watch and i>10) or time.monotonic()>next_poll:break
        progress('逐个核对单品',i-1,当前商品=item[0])
        info=step(item,state);dirty=True;processed=i
        errors=errors+1 if info.get('status')=='读取失败' else 0
        if errors>=4 or any(x in info.get('error','') for x in ('429','403')):
            progress('网站暂不可用，稍后重试',i);break
        if i%20==0 or time.monotonic()-last>120:
            stats=merge(articles,state);dirty=False;ready=stats['network']['confirmedProducts'];last=time.monotonic()
        if rest(2):break
    if dirty:
        stats=merge(articles,state);ready=stats['network']['confirmedProducts']
    remaining=len(queue)-processed
    progress('等待复查' if watch else '单次完成',processed,当前商品='')
    if watch and not PAUSE.exists():
        if errors:rest(900)
        elif remaining<=0:rest(900)
        else:rest(2)

def main(args):
    if '--pause' in args:
        atomic(PAUSE,b'pause');print('已请求暂停。等待当前请求结束后保存进度。');return
    if '--status' in args:
        with exclusive() as free:
            print('已暂停' if PAUSE.exists() else ('当前未运行' if free else '采集器运行中'))
        for k,v in load(STATUS,{}).items():print(k,v)
        return
    if '--resume' in args:
        atomic(ACTIVE,b'enabled');PAUSE.unlink(missing_ok=True)
    elif '--watch' in args and (PAUSE.exists() or not ACTIVE.exists()):return
    with exclusive() as own:
        if not own:
            print('已有采集任务。');return
        if '--publish' in args:
            print(merge(list(cached_articles()),load(STATE,{})));return
        watch='--watch' in args or '--resume' in args
        run=dict(本次启动=clock())
        while not PAUSE.exists():
            try:cycle(run,watch)
            except Exception as e:
                log(e);stamp(run,'暂时异常，5 分钟后重试',异常=str(e)[:130])
                if not watch:raise
                rest(300)
            if not watch:break
        if PAUSE.exists():stamp(run,'已暂停',当前商品='')
if __name__=='__main__':main(sys.argv[1:])
