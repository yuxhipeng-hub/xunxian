"""Bounded checks of public directories. No secrets, redirects or transfers from the buyer workspace."""
import json
import re
import time
import ssl
from urllib.error import URLError
from datetime import date,datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from urllib.request import Request,build_opener
import reputation as rep
from sources import CST,SIZE,NoRedirect,parse,clean,reason,EXPECTED
import premium

INDEX=Path(__file__).with_name('卖点来源.json')
ORIGINS={
    'film':r'https://tv\.cctv\.com/\d{4}/\d{2}/\d{2}/VIDE[a-zA-Z0-9]+\.shtml',
    'agriculture':r'https://shsys\.moa\.gov\.cn/gzdt/\d{6}/t\d{8}_\d+\.htm',
    'heritage':r'https://www\.ihchina\.cn/project_details/\d+(?:\.html|/?)',
    'registry':r'https://www\.cnipa\.gov\.cn/art/\d{4}/\d+/\d+/art_575_\d+\.html',
    'guide':r'https://guide\.michelin\.com/(?:sg|cn|hk|tw)/zh_CN/[\w-]+/[\w-]+/restaurant/[\w-]+',
    'press':r'https://nynct\.hlj\.gov\.cn/nynct/c\d+/\d+/c\d+_\d+\.shtml'
}

def directory(url):
    return next((kind for kind,rx in ORIGINS.items() if re.fullmatch(rx,url)),None)

def read(url):
    if not directory(url):raise ValueError('未登记的公开目录')
    req=Request(url,headers={'User-Agent':'SeasonalFoodResearch/0.3 (public sources check)','Accept-Encoding':'gzip'})
    with build_opener(NoRedirect()).open(req,timeout=7) as resp:
        if resp.status!=200:raise ValueError(f'HTTP {resp.status}，未取得正文')
        if resp.headers.get_content_type()!='text/html':raise ValueError('格式不是 HTML')
        raw=resp.read(SIZE+1)
        if not 0<len(raw)<=SIZE:raise ValueError('响应为空或过大')
        return raw

def guide_points(url,restaurant,lines,day,status=rep.PUBLIC):
    # Explicit ingredient + region in a restaurant entry supports sourcing leads only.
    result=[]
    for line in lines:
        if rep.NEG.search(line) or premium.excluded(line):continue
        for clause in re.split(r'[。！？；]',line):
            foods=list(dict.fromkeys(rep.FOODS.findall(clause)))
            if not foods:continue
            origins=re.findall(r'(?:来自|取自|产自|选自|从)([\u4e00-\u9fff]{2,12}?)(?=的|直接引入|采购|运抵|直送|运来|进口|空运)',clause)
            if len(origins)!=1:continue
            origin=origins[0]
            if re.search('各地|世界|不同|当地|全国|一带以外|餐厅|国外|市场|厨房',origin):continue
            linked=[]
            for food in foods:
                if re.search(r'(?:来自|取自|产自|选自)'+re.escape(origin)+'的'+re.escape(food),clause):
                    linked.append(food)
                elif re.search(re.escape(food)+r'(?:、[\u4e00-\u9fff]{1,6})*(?:等)?(?:每日|每天)?从'+re.escape(origin),clause):
                    linked.append(food)
            if not linked or len(linked)>4:continue
            name='、'.join(linked)
            result.append(rep.point('米其林溯源',name,restaurant,
                  f'米其林指南介绍{restaurant}时提到{origin}的{name}。',clause,url,'','餐厅介绍',status,
                  scope='餐厅选材',checked=day,kind='米其林指南'))
    return result

def details(kind,url,doc,today):
    day=str(today)
    if kind=='film':
        title=clean(doc.findtext('.//title') or '')
        dates=doc.xpath('//div[@class="gongneng"]//span[@class="time"]/text()')
        shown=[clean(n.text_content()) for n in doc.xpath('//div[@class="tit"]')]
        intro=clean(' '.join(doc.xpath('//div[@class="nrjianjie_shadow"]//p//text()')))
        if not dates or title not in shown or not intro:return []
        pub=clean(dates[0])[:10]
        if date.fromisoformat(pub)>today:return []
        return rep.film_points(title,url,pub,day,intro)
    if kind=='guide':
        title=next((clean(n.text_content()) for n in doc.xpath('//h1') if clean(n.text_content())),None)
        if not title: return []
        return guide_points(url,title,[clean(p.text_content()) for p in doc.xpath('//p|//div[not(div) and not(p)]')],day)
    if kind=='heritage':
        fields={}
        for el in doc.xpath('//td/div[@class="p"]'):
            key,_,value=clean(el.text_content()).partition('：')
            fields[key]=value
        name=next((clean(e.text_content()) for e in doc.xpath('//div[@class="t_head"]/div[@class="h30"]')),'')
        owner=fields.get('保护单位','')
        code=fields.get('项目编号','')
        region=fields.get('申报地区或单位','')
        if not (code and owner and region and fields.get('类别')=='传统技艺' and rep.FOODS.search(name)):return []
        item=re.search('（([^）]+)）',name)
        product=re.sub(r'(?:酿造|酿制|制作|加工|腌制|生产)?(?:技艺|工艺)$','',item[1] if item else name)
        if premium.excluded(product):return []
        quote=f'{name} · 项目编号：{code} · 申报地区或单位：{region} · 保护单位：{owner}'
        lines=[clean(el.text_content()) for el in doc.xpath('//div[@class="text"]//p')]
        extra=next((q for body in lines for q in body.split('。') if product in q and '发酵' in q and len(q)<102),'')
        if extra:quote+='。'+extra+'。'
        return [rep.point('非遗味道',product,owner,f'{region}申报的{item[1] if item else name}列入国家级非遗代表性项目名录。',
            quote,url,fields.get('公布时间',''),'项目基本信息',rep.PUBLIC,checked=day,kind='中国非物质文化遗产网')]
    metadata={e.get('name').lower():e.get('content','') for e in doc.xpath('//meta[@name]')}
    pub=metadata.get('pubdate','')[:10]
    if not pub or date.fromisoformat(pub)>today:return []
    if kind=='agriculture':
        batch=re.fullmatch(r'农业农村部关于公布(第[一二三四五六七八九十]+批)中国重要农业文化遗产名单的通知',
                           metadata.get('articletitle',''))
        if not batch:return []
        # Only projects with a named crop or livestock. Do not infer a food from irrigation or a farm system.
        out=[]
        for el in doc.xpath('//p'):
            line=clean(el.text_content())
            row=re.fullmatch(r'(\d+)[.．、]\s*([^（]+系统)(?:（[^）]+）)?',line)
            if not row or premium.excluded(line):continue
            no,name=row.groups()
            food=re.sub(r'(?:复合栽培|栽培文化|栽培|种植|养殖|旱作|文化)系统$','',name)
            if not rep.safe(food) or not re.search(r'(?:板栗|白梨|葡萄|荞麦|蟠桃|番薯|岩茶|大豆|大梨|柑橘|香稻|丝苗米|单丛茶|罗汉果|六堡茶|花椒|荣昌猪|苔子茶|薏仁米|藏猪|海红果|核桃|草莓|荔枝|龙井|红茶|苹果|香梨)$',food):continue
            out.append(rep.point('农业文化遗产',food,name,f'{name}入选{batch[1]}中国重要农业文化遗产。',
                line,url,pub,f'附件第 {no} 项',rep.PUBLIC,checked=day,kind='农业农村部'))
        return out
    if kind=='registry':
        out=[]
        if not re.search('核准.+使用地理标志专用标志',metadata.get('articletitle','')):return []
        for table in doc.xpath('//table'):
            head=[clean(c.text_content()) for c in table.xpath('./tr[1]/*|./tbody/tr[1]/*')]
            if head[:3]!=['序号','地理标志产品名称','企业名称']:continue
            for tr in table.xpath('./tr|./tbody/tr'):
                cells=[clean(c.text_content()) for c in tr.xpath('./td')]
                if len(cells)<3 or not cells[0].isdigit():continue
                no,food,company=cells[:3]
                if not rep.FOODS.search(food) or premium.excluded(food) or not rep.safe(company):continue
                out.append(rep.point('地理标志',food,company,
                    f'{pub} 公告将{company}列入{food}专用标志用标企业名单。',
                    f'{no} · {food} · {company}',url,pub,f'附件第 {no} 项',rep.ARCHIVE,checked=day,kind='国家知识产权局'))
        return out
    if kind=='press':
        parts={n:clean(el.text_content()) for n,el in enumerate(doc.xpath('//p'),1)}
        return rep.from_paragraphs(dict(id=url,status='lead',url=url,published=pub),parts,today=today)
    return []

def collect(today=None,reader=read,entries=None,delay=.7):
    today=today or datetime.now(CST).date()
    if entries is None:entries=json.loads(INDEX.read_text(encoding='utf8'))
    hosts={}
    for e in entries:
        if directory(e['url'])!=e['kind'] or not e['kind']:raise ValueError('来源与解析方式不符')
        hosts.setdefault(urlsplit(e['url']).hostname,[]).append(e)
    def worker(queue):
        points=[];logs=[];seen=set()
        for entry in queue:
            url,kind=entry['url'],entry['kind']
            if url in seen:continue
            if seen:time.sleep(delay)
            seen.add(url)
            log=dict(kind=kind,url=url,checked=str(today),error='',count=0,mode='直读')
            try:
                try:
                    raw=reader(url)
                except (URLError,TimeoutError,ssl.SSLError) as transient:
                    cause=getattr(transient,'reason',transient)
                    if not isinstance(cause,(TimeoutError,ssl.SSLError)) or isinstance(cause,ssl.SSLCertVerificationError):
                        raise
                    time.sleep(delay)
                    raw=reader(url)
                doc=parse(raw,url)
                items=details(kind,url,doc,today)
                if not items:log['error']='正文未匹配可核实关系'
                if kind=='heritage':
                    for a in doc.xpath('//a[@href]'):
                        href=urljoin(url,a.get('href'))
                        if directory(href)==kind and href not in seen and len(queue)<6 and rep.FOODS.search(clean(a.text_content())):
                            queue.append(dict(kind=kind,url=href))
            except EXPECTED as ex:
                items=[]
                log['error']=reason(ex)
                saved=entry.get('record')
                if kind=='guide' and saved and 0<=(today-date.fromisoformat(saved['checked'])).days<=30:
                    items=guide_points(url,saved['restaurant'],[saved['excerpt']],saved['checked'],rep.MANUAL)
                    log['mode']='预存摘录'
            log['count']=len(items)
            points.extend(items)
            logs.append(log)
        return points,logs
    with ThreadPoolExecutor(max_workers=4) as pool:
        parts=list(pool.map(worker,hosts.values()))
    return dict(records=rep.unique([p for part in parts for p in part[0]]),
                checks=[log for part in parts for log in part[1]],date=str(today))
