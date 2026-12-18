"""Local public source monitor. No user accounts or paid gateways are needed."""
from __future__ import annotations
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from lxml import html
import os, re, json, gzip, time, threading, subprocess, tempfile, shutil

ROOT=Path(__file__).resolve().parent
HOME=ROOT.parent/'本地采集'
CACHE=HOME/'来源缓存'
CST=timezone(timedelta(hours=8))
AQ='http://www.aqsc.org/'
MOA='https://www.moa.gov.cn/'
CAAS='https://caas.cn/'
YN='https://nync.yn.gov.cn/'
# Only the public indexes below are queried. Never follow arbitrary external links.
INDEXES=[
 ('名特优新',AQ+'mtyx/tzgg/',5),('特质农品',AQ+'tznp/tzgg_10469/',3),
 ('展会与产销',AQ+'mtyxtest/mtyxdttest/',2),('特质农品动态',AQ+'mtyxtest/tznpdttest/',1),
 ('批发行情',MOA+'xw/zxfb/',2),('各省动态',MOA+'xw/qg/',4),('农业快讯',MOA,1),
 ('农科院',CAAS,1),('云南州市',YN+'yngk/zslb/',3),('产销动态',YN+'snfw/cxdj/',1),
 ('地理标志','https://www.cnipa.gov.cn/col/col2536/',1)]
ALLOWED={urlsplit(u).hostname for _,u,_ in INDEXES}
def clock():return datetime.now(CST).isoformat(timespec='seconds')
def norm(t):return ' '.join(str(t or '').split()).strip('· ')
def digest(v):return sha256(v if isinstance(v,bytes) else v.encode('utf8')).hexdigest()
def atomic(dest,content):
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix='.part') as fp:
        fp.write(content); fp.flush(); os.fsync(fp.fileno())
    try:
        for _ in range(8):
            try:os.replace(fp.name,dest);return
            except PermissionError:time.sleep(.12)
        os.replace(fp.name,dest)
    finally:Path(fp.name).unlink(missing_ok=True)
def save(dest,obj):
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode('utf8')
    atomic(dest,gzip.compress(data,5,mtime=0) if dest.suffix=='.gz' else data)
def load(p,default=None):
    if not p.exists():return default
    b=p.read_bytes()
    return json.loads(gzip.decompress(b) if p.suffix=='.gz' else b)
def checkurl(u):
    a=urlsplit(u)
    return (a.scheme in ('http','https') and a.hostname in ALLOWED and a.netloc==a.hostname
            and not a.query and not a.fragment and re.fullmatch(r'/[A-Za-z0-9_./-]*',a.path) and '..' not in a.path)
def decode(b):
    if b.startswith(b'\x1f\x8b'):b=gzip.decompress(b)
    try:return b.decode('utf-8-sig')
    except UnicodeDecodeError:return b.decode('gb18030','replace')
def fetch(u,binary=False):
    if not checkurl(u):raise ValueError('超出公开信息源范围')
    curl=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/curl.exe'
    if not curl.exists():curl=shutil.which('curl') or 'curl'
    # No redirects, browser cookies, login, inherited curl configs or recursive downloads.
    r=subprocess.run([str(curl),'-q','--compressed','-fsS','--proto','=http,https','--connect-timeout','8',
           '--max-time','28','--max-filesize','14000000','--user-agent','Xunxian-Local/1.0 (public agriculture information)',
           '--url',u],capture_output=True,timeout=34,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode:raise OSError('读取失败 '+str(r.returncode)+' '+r.stderr.decode('utf8','ignore')[:90])
    if len(r.stdout)<230:raise ValueError('无有效内容')
    return r.stdout if binary else decode(r.stdout)

def document(text):
    if '访问验证' in text[:230] or '验证码' in text[:240]:raise ValueError('该页面需要人工验证')
    doc=html.fromstring(text)
    for x in doc.xpath('//style|//script|//noscript|//iframe'):x.drop_tree()
    return doc
def links(src,u,s):
    if 'cnipa.gov.cn/' in u:s=s.replace('<![CDATA[','').replace(']]>','').replace('<script','<div').replace('</script>','</div>')
    pages={}
    for a in document(s).xpath('//a[@href]'):
        t=norm(a.get('title') or a.text_content())
        link=urljoin(u,a.get('href').strip())
        if not (len(t)>3 and checkurl(link) and urlsplit(link).hostname==urlsplit(u).hostname):continue
        if not re.search(r'(?:/t\d{8}_\d+|/[a-f0-9]{25,}|/art_2536_\d+)\.html?$',link):continue
        if src in ('名特优新','特质农品'):
            ok=re.search('农产品质量安全中心公告|全国名特优新农产品公示|特质农品公示|农产品名录|注销.*(特质农品|名特优新)',t)
        elif src=='批发行情':ok='批发价格200指数' in t
        elif src=='地理标志':ok=re.search('初步认定|地理标志产品保护',t) and '企业使用' not in t
        else:ok=re.search('品种|新品|获奖|新品系|试种|首发|种业|农交会|产销|农博会|博览会|品鉴|评比|大赛|推介|上市|首批|采摘|丰收|香菇|菌菇|特色|风味|优质|口感|品评|地理标志|保鲜|名特优新|研究|育成|选育|育种|果蔬|收获|采收|名优|春茶|水产|海鲜|鲜果|农产品品牌|新品类',t)
        if ok and not re.search(r'招标|公开招聘|采购公告|预算|录用人员|禽流感|病害|病原|农药',t):
            pages[link]=t[:146]
    return pages

def table_rows(doc):
    rows=[]
    for table in doc.xpath('//table[not(.//table)]'):
        ix={}
        for tr in table.xpath('.//tr'):
            fields=[norm(td.text_content()) for td in tr.xpath('./td|./th')]
            if not fields:continue
            if any(h in fields for h in ['产品全称','产品名称','农产品名称']) and '序号' in fields:
                ix={h:i for i,h in enumerate(fields)}
                continue
            if not ix or not fields[0].isdigit():continue
            def col(*keys):
                return next((fields[ix[k]] for k in keys if k in ix and ix[k]<len(fields)),'')
            n=col('产品全称','产品名称','农产品名称')
            province=col('省份','省（区、市）','省（自治区、直辖市）','省区市','省（市、区）','省（区市）')
            county=col('县域','县（市、区）','县（区、市）','所属县域')
            cert=col('证书编号','编号','产品编号')
            # No personal contact or company contact data is retained.
            if n:rows.append([fields[0],province,county,cert,n])
    return rows

def article(src,u,title,s):
    doc=document(s)
    head=doc.xpath('//meta[translate(@name,"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz")="publishdate"]/@content')
    date=next(iter(head),'')[:10]
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):
        m=re.search(r'/t(20\d\d)(\d\d)(\d\d)_',u) or re.search(r'/(20\d\d)/(\d{1,2})/(\d{1,2})/',u)
        date='-'.join(x.zfill(2) for x in m.groups()) if m else ''
    if not date:
        m=re.search(r'20\d{2}-[01]\d-[0-3]\d',' '.join(doc.xpath('//meta/@content'))+' '+norm(doc.text_content())[:700])
        if m:date=m[0]
    trs=table_rows(doc) if u.startswith(AQ) else []
    body=doc.xpath('//*[contains(@class,"TRS_Editor") or contains(@class,"TRS_UEDITOR") or @id="zoom" or @id="nr"]')
    if body:txt=norm(body[0].text_content())
    else:txt=norm(' '.join(p.text_content() for p in doc.xpath('//p[not(ancestor::table)]')))
    if src in ('名特优新','特质农品'):txt=txt.split('联系电话')[0][:160]
    files=[urljoin(u,a) for a in doc.xpath('//a/@href') if re.search(r'\.(?:xlsx?|docx?|pdf)$',a,re.I)][:12]
    if not (trs or len(txt)>32 or files):raise ValueError('正文或名录解析失败')
    topic=('批发行情' if '批发价格200指数' in title else '注销' if '注销' in title else '公示' if '公示' in title else
           '名录' if trs else '展会' if re.search('展会|博览会|农博|农交|展示|产销|推介|种业',title) else
           '研究' if src=='农科院' or re.search('新品|育成|选育|试种|育种',title) else src)
    data=dict(source=src,url=u,title=title,date=date,topic=topic,rows=trs,attachments=files)
    # Save only the relevant paragraph for national price extraction, terse facts for other sources.
    if topic=='批发行情':
        data['prices']=[[n,v] for n,v in re.findall(r'(鸡蛋|白条鸡|鲫鱼|白鲢鱼|大带鱼|猪肉|牛肉|羊肉)(?:平均价格为)?([1-9][\d]{0,3}(?:\.\d{1,2})?)元/公斤',txt)]
        if not data['prices']:raise ValueError('未读到同口径报价')
    elif not trs and topic not in ('注销','公示','名录'):
        data['mentions']=list(dict.fromkeys(t for t in re.findall('[“‘「]([^”’」]{2,18})[”’」]',txt) if re.search(r'[\d号]|培育|桃|苹果|番茄|梨|柑|茶|牛|虾|鱼|蟹|瓜|橘|米|鸡|豆|莓|菇|椒',t)))[:12]
    return data

def run_feeds(priority=False):
    CACHE.mkdir(exist_ok=True,parents=True)
    start=time.time()
    stats=Counter()
    stop=HOME/'暂停.flag'
    groups={}
    for kind,base,num in INDEXES:
        groups.setdefault(urlsplit(base).hostname,[]).append((kind,base,num))
    def perhost(kv):
        host,roots=kv; statefile=CACHE/(host+'.json')
        state=load(statefile,{})
        counts=Counter()
        def get(url,kind,title='',age=6):
            key=digest(url); file=CACHE/(key+'.gz')
            row=state.get(key,{})
            if stop.exists():return
            if file.exists() and time.time()-row.get('ok',0)<age*3600:
                counts['cache']+=1;return load(file)
            if time.time()-row.get('fail',0)<3600:return
            if counts['requested']:time.sleep(1.4)
            if stop.exists():return
            counts['requested']+=1
            row.update(url=url,source=kind,checked=clock())
            try:
                raw=fetch(url)
                body=article(kind,url,title,raw) if title else links(kind,url,raw)
                if not title and not body and 'countPage' not in raw:raise ValueError('未读到公告链接')
                if not title:body={'links':body,'pages':int(next(iter(re.findall(r'var\s+countPage\s*=\s*(\d+)',raw)),1))}
                signature=digest(json.dumps(body,ensure_ascii=False))
                if row.get('hash')!=signature or not file.is_file():
                    save(file,body);counts['changed']+=1
                row.update(hash=signature,ok=time.time(),fail=0,error='',article=bool(title))
                counts['success']+=1
            except (ValueError,OSError,subprocess.SubprocessError,UnicodeError,TypeError) as e:
                row.update(fail=time.time(),error=str(e)[:110]);counts['errors']+=1
                body=None
            state[key]=row;save(statefile,state)
            return body
        for kind,base,num in roots:
            if stop.exists():break
            first=get(base,kind,age=5)
            if not first:continue
            found=dict(first['links'])
            if not priority:
                for j in range(1,min(num,first['pages'])):
                    other=get(urljoin(base,'index_'+str(j)+'.htm'),kind,age=24)
                    if other:found.update(other['links'])
            for target,title in found.items():
                if stop.exists():break
                if priority and '注销' not in title and '公示' not in title and kind in ('名特优新','特质农品') and not re.search('/2026',target):continue
                # Zero cost to re-evaluate unchanged pages, with periodic revalidation of old notices.
                get(target,kind,title,age=24*30)
        return counts
    with ThreadPoolExecutor(max_workers=5) as pool:
        for fut in as_completed([pool.submit(perhost,x) for x in groups.items()]):
            stats.update(fut.result())
    stats['seconds']=round(time.time()-start)
    save(HOME/'网络状态.json',dict(checked=clock(),**stats))
    return stats

def cached_articles():
    fresh={}
    for path in sorted(CACHE.glob('*.json')):
        for k,x in load(path,{}).items():
            if not x.get('article') or not x.get('ok'):continue
            d=load(CACHE/(k+'.gz'))
            if d and d.get('url')==x['url']:fresh[x['url']]=d
    # Keep the published article order and let newer parsed records replace old versions.
    for original in load(HOME/'公告摘项.json.gz',[]):
        yield fresh.pop(original['url'],original)
    yield from fresh.values()
if __name__=='__main__':
    import sys
    print(run_feeds('--recent' in sys.argv))
