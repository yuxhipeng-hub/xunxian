"""Full catalogue run. One search per leaf. Checkpoints are private to this Windows user."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime,timedelta
from pathlib import Path
from collections import defaultdict
import json,re,time
from urllib.parse import urlsplit
from buyer_evidence import DIRECTORY
from explore import CST,clean,url_ok,pub_date
from providers import ApiError,SENSITIVE
from vault import Vault
from usage import estimate

LIMITS=dict(search=490,fetch=45,chat=100)
QUERIES={
'水果':'产区 品种 口感 成熟上市月份',
'蔬菜':'主产地 品种 口感 采收上市时间',
'食用菌':'产地 风味 品质 上市季节',
'水产海鲜':'产区 口感 捕捞 上市季节',
'肉禽蛋':'产地 品种 特色 风味 品质',
'粮油杂豆':'主产区 品种 口感 品质',
'乳品豆品':'产地 加工工艺 口感 特色',
'坚果干果':'主产区 品质 口感 收获季节',
'茶饮':'产区 特色 香气 风味 采制',
'滋补食材':'主产区 品质 特点 采收季节',
'调味品':'产地 特色 风味 制作工艺',
'地方风物':'地方特产 起源 特色 口感 制作工艺'}
QUALIFY={'姜':'生姜','葱':'大葱','蒜':'大蒜','盐':'食盐','糖':'食糖','醋':'食醋','桃':'桃子','梨':'梨子','杏':'杏子',
         '苹果':'苹果 水果','小米':'小米 谷子','黑莓':'黑莓 水果','白牡丹':'白牡丹 白茶','寿眉':'寿眉 白茶',
         '单丛':'单丛 茶','毛峰':'毛峰 绿茶','黄精':'黄精 农产品','人参':'人参 产地','百合':'食用百合','佛手':'佛手柑'}
def plan(today):
    jobs=[]
    groups=defaultdict(list)
    for i,row in enumerate(DIRECTORY):
        cat,sub,name=row['path']
        groups[cat,sub].append(i)
        q=QUALIFY.get(name,name)+' '+QUERIES[cat]
        jobs.append(dict(layer='基础',ids=[i],query=q))
    for (cat,sub),ids in groups.items():
        goods=' '.join(DIRECTORY[i]['path'][2] for i in ids[:4])
        q=f'{goods} 批发 价格 行情 元 after:{today-timedelta(days=45)}'
        jobs.append(dict(layer='行情',ids=ids,query=q))
    for market in ['江浙沪','北京','上海','广州']:
        for cats,subject in [(['水果'],'水果'),(['水产海鲜','肉禽蛋'],'水产 肉禽'),(['蔬菜','食用菌'],'蔬菜'),(['乳品豆品','茶饮','地方风物','粮油杂豆','坚果干果','滋补食材','调味品'],'食品')]:
            ids=[i for i,r in enumerate(DIRECTORY) if r['path'][0] in cats]
            jobs.append(dict(layer='客群',ids=ids,query=f'{market} {subject} 消费者 偏好 调研 数据 after:{today-timedelta(days=730)}'))
    return jobs

def keep(hit,today):
    url=clean(hit.get('url')).split('#')[0]
    title=clean(hit.get('title'))[:140]
    if not url_ok(url) or not title or SENSITIVE.search(url+title):
        return
    stamp=pub_date(hit.get('date'))
    if stamp and stamp>today:return
    body=hit.get('content')
    snippet=hit.get('snippet') or hit.get('summary')
    text=str(body or snippet or '')[:26000]
    text=re.sub(r'!?\[([^\]]{0,160})\]\([^\)]*\)',r'\1',text)
    text=SENSITIVE.sub('〔隐去〕',text)
    return dict(title=title,url=url,site=clean(hit.get('site_name'))[:45] or urlsplit(url).hostname,
                date=str(stamp or ''),authority=hit.get('authority'),text=text,
                kind='搜索正文' if body and len(text)>110 else '搜索摘要')

def run_search(api,jobs,today,progress,checkpoint=None):
    api.limits=LIMITS.copy()
    def task(job):
        err=''
        hits=[]
        for attempt in range(2):
            try:
                hits=api.search(job['query'])
                err=''
                break
            except ApiError as exc:
                err=str(exc)
                if api.blocked or '上限' in err or 'HTTP 4' in err and '429' not in err:break
                time.sleep(2)
        docs={}
        for hit in hits:
            entry=keep(hit,today)
            if entry:docs[entry['url']]=entry
        return dict(**job,error=err,hits=len(hits),docs=list(docs.values()))
    entries=[None]*len(jobs)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures={pool.submit(task,job):i for i,job in enumerate(jobs)}
        for n,f in enumerate(as_completed(futures),1):
            i=futures[f]
            entries[i]=f.result()
            if checkpoint:checkpoint(i,entries[i])
            if n%10==0 or n==len(jobs) or n==1:
                progress(f'查询 {n}/{len(jobs)} · 返回 {sum(len(j["docs"]) for j in entries if j)} 条 · 异常 {sum(bool(j["error"]) for j in entries if j)}')
    return entries

def full_api(s):
    profiles={p['id']:p for p in s.config['profiles']}
    routes={r:profiles[pid] for r,pid in s.config['routes'].items()}
    if any(p['kind']!='deepseek' for p in routes.values()) or routes['chat']['model']!='deepseek-flash' or len(set(s.config['routes'].values()))!=1:
        raise ApiError('全目录检索需要将三项服务绑定至同一 DeepSeek Flash 连接。')
    api=s._gateway(routes)
    api.limits=LIMITS.copy()
    return api

def now():return datetime.now(CST).isoformat(timespec='seconds')
def log(msg): print(now(),msg,flush=True)
def begin():
    from settings import Settings
    from global_run import balance,OUT
    s=Settings()
    api=full_api(s)
    start=datetime.now(CST)
    jobs=plan(start.date())
    assert len(set(tuple(r['path']) for r in DIRECTORY))==327 and len(jobs)<445
    tag=start.strftime('%Y%m%d-%H%M%S')
    folder=OUT/tag
    folder.mkdir(parents=True,exist_ok=False)
    log(tag)
    private=Vault(s.vault.path/tag)
    state=dict(started=now(),jobs=len(jobs),tag=tag,revision=s.config['revision'])
    initial=balance(api.bindings['chat'])['CNY']
    private.write('baseline',str(initial))
    private.write('run',state)
    def save(i,entry):
        private.write(str(i),entry)
        if i%12==0:private.write('calls',api.calls)
    run_search(api,jobs,start.date(),log,save)
    private.write('calls',api.calls)
    state['searched']=now()
    private.write('run',state)
    log('搜索阶段结束')
if __name__=='__main__':begin()
