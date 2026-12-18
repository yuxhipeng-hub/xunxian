"""Public columns only. No accounts, web drivers, database, or model calls."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import premium
import discovery
import reputation
import threading
import gzip
import io
import zlib
import http.client
import json
from pathlib import Path
import re
import ssl
import time
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request, getproxies
from urllib.error import HTTPError, URLError
from lxml import html, etree

BASE = Path(__file__).resolve().parent
CST = timezone(timedelta(hours=8))
SIZE = 3_000_000
def now():
    return datetime.now(CST).isoformat(timespec='seconds')

def check(value, err):
    if not value:
        raise ValueError(err)
    return value

def short_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:20]

def clean(text):
    return re.sub(r'\s+', ' ', text.replace('\u200b','').replace('\ufeff','')).strip()

def norm(text):
    return re.sub(r'[\s\W_]+','', text)

def parse(raw, url):
    if raw.startswith(b'\x1f\x8b'):
        # A few public servers use gzip even when Content-Encoding is absent.
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as g:
            raw=g.read(SIZE+1)
        check(len(raw)<=SIZE,'解压后超过网页限制')
    src = raw.replace(b'\0',b'')
    try:
        text = src.decode('utf-8-sig')
    except UnicodeDecodeError:
        if urlsplit(url).hostname != 'www.66wz.com':
            raise ValueError('网页编码已变，需复核')
        text = src.decode('gb18030')
    doc = html.fromstring(text.encode('utf-8'), parser=html.HTMLParser(encoding='utf-8',no_network=True))
    for node in doc.xpath('//script|//style|//iframe|//noscript'):
        node.drop_tree()
    return doc

def visible_date(text):
    found = {date(*map(int, t)).isoformat() for t in re.findall(
        r'(?<!\d)(20\d\d)[-年./](\d{1,2})[-月./](\d{1,2})(?!\d)', text)}
    check(len(found)<=1,'日期不唯一')
    return next(iter(found),'')

@dataclass(frozen=True)
class Feed:
    key: str
    name: str
    url: str
    path: str
    pages: int=1
    cap: int=6
    window: int=30
    lane: str='时令'
    suffix: str=''

    @property
    def host(self):
        return urlsplit(self.url).netloc

    def pages_for(self):
        if self.suffix:
            return [self.url]+[urljoin(self.url,self.suffix.format(n=n)) for n in range(2,self.pages+1)]
        ext='shtml' if self.key=='zj' else 'htm'
        return [self.url]+[self.url+f'index_{n}.{ext}' for n in range(1,self.pages)]

    def accepts(self, url):
        p=urlsplit(url)
        return (p.scheme=='https' and p.netloc==self.host and not p.query and
                not p.fragment and bool(re.fullmatch(self.path,p.path)))

FEEDS = [
    Feed('gz','赣州市政府 · 政务动态','https://www.ganzhou.gov.cn/gzszf/c100022/list.shtml',r'/gzszf/c100022/\d{6}/[a-f0-9]{32}\.shtml'),
    Feed('xf','赣州市政府 · 区县动态','https://www.ganzhou.gov.cn/gzszf/c100025/list_bmqx.shtml',r'/gzszf/c100025/\d{6}/[a-f0-9]{32}\.shtml'),
    Feed('ny','赣州市农业农村局','https://ny.ganzhou.gov.cn/',r'/(?:gznw/)?c10099[45]/\d{6}/[a-f0-9]{32}\.shtml'),
    Feed('sh','上海市农业农村委 · 媒体报道','https://nyncw.sh.gov.cn/mtbd/',r'/mtbd/\d{8}/[a-f0-9]{32}\.html'),
    Feed('sht','上海市农业农村委 · 图片新闻','https://nyncw.sh.gov.cn/tpxw/',r'/tpxw/\d{8}/[a-f0-9]{32}\.html'),
    Feed('sc','四川省农业农村厅 · 市县联播','https://nynct.sc.gov.cn/nynct/c100632/nav_list.shtml',r'/nynct/c100632/20\d\d/\d{1,2}/\d{1,2}/[a-f0-9]{32}\.shtml'),
    Feed('gd','广东省农业农村厅 · 省内联播','https://dara.gd.gov.cn/ywdt/snxxlb/index.html',r'/ywdt/snxxlb/content/post_\d+\.html'),
    Feed('ma','农业农村部 · 全国信息联播','https://www.moa.gov.cn/xw/qg/',r'/xw/qg/\d{6}/t\d{8}_\d+\.htm',4,8),
    Feed('ms','农业农村部 · 市场流通','https://scs.moa.gov.cn/sclt/',r'/sclt/\d{6}/t\d{8}_\d+\.htm'),
    Feed('zj','浙江在线 · 浙江纵横','https://zjnews.zjol.com.cn/zjnews/',r'/zjnews/\d{6}/t\d{8}_\d+\.shtml',17,24),
    Feed('gx','中国天气网 · 广西站','https://gx.weather.com.cn/tqxw/',r'/tqxw/\d+\.shtml',1,3),
    Feed('hz','杭州网 · 社会新闻','https://hznews.hangzhou.com.cn/shehui/',r'/shehui/content/20\d\d-\d\d/\d\d/content_\d+\.htm',4,9,30,'时令','index_{n}.htm'),
    Feed('jd','建德新闻网 · 新闻及时报','https://www.jdnews.com.cn/xwjsb/',r'/xwjsb/content/20\d\d-\d\d/\d\d/content_\d+\.html',1,5),
    Feed('gdfruit','广东省农科院 · 果树所新品种','https://www.gdaas.cn/gdfruit/kycg/xpz/',r'/gdfruit/kycg/xpz/content/post_\d+\.html',2,14,730,'研究','index_{n}.html'),
    Feed('gdservice','广东省农科院 · 科技服务','https://www.gdaas.cn/ysdtn/kjfw/',r'/ysdtn/kjfw/content/post_\d+\.html',1,6,180,'研究'),
    Feed('jaas','江苏省农科院 · 果树所','https://newhort.jaas.ac.cn/',r'/(?:xww/xwzx|kxyj/xshd)/art/20\d\d/art_[0-9a-f]{32}\.html',1,6,365,'研究'),
    Feed('zfri','中国农科院 · 郑州果树所','https://zfri.caas.cn/xwzx/snxw/',r'/xwzx/snxw/[a-f0-9]{32}\.htm',1,5,180,'研究'),
    Feed('fair','全国农业展览馆 · 展览安排','https://www.ciae.com.cn/nzg/zh/index_nzg.html',r'/plandetail/zh/\d+\.html',1,5,150,'会展'),
    Feed('my','麻阳县政府 · 部门工作','https://www.mayang.gov.cn/mayang/c105461/tylist.shtml',r'/mayang/c105461/\d{6}/[0-9a-f]{32}\.shtml',3,9,100,'产区','tylist_{n}.shtml'),
    Feed('yz','永州市政府 · 永州要闻','https://www.yzcity.gov.cn/cnyz/yzyw/list.shtml',r'/cnyz/yzyw/\d{6}/[a-f0-9]{32}\.shtml',4,6,100,'产区','list_{n}.shtml'),
    Feed('ay','安远县政府 · 头条推荐','https://www.ay.gov.cn/ayzf/c111948/list.shtml',r'/ayzf/c111948/\d{6}/[0-9a-f]{32}\.shtml',1,6,100,'产区'),
    Feed('xfgy','信丰县果业发展服务中心 · 动态要闻','https://www.jxxf.gov.cn/xfxxxgk/c100948/list.shtml',r'/xfxxxgk/c100948/\d{6}/[a-f0-9]{32}\.shtml',1,5,30,'产区'),
]
WATCH = {item['url']:item['site'] for item in json.loads((BASE/'watch.json').read_text(encoding='utf-8'))}
SUPPORT = {i['url']:i for i in json.loads((BASE/'evidence.json').read_text(encoding='utf-8'))}
WATCH.update({url:r['site'] for url,r in SUPPORT.items()})
BY_FEED={f.key:f for f in FEEDS}
WATCH_HOSTS = {'gx.people.com.cn','www.66wz.com','www.ganzhou.gov.cn','zjnews.zjol.com.cn',
 'www.chinanews.com','www.yn.news.cn','huacheng.gz-cmc.com','gx.weather.com.cn','www.cnxsg.cn','epaper.cnnb.com.cn'}
COLUMNS = {url:feed for feed in FEEDS for url in feed.pages_for()}
def supported(url):
    part=urlsplit(url)
    return (url in COLUMNS or any(f.accepts(url) for f in FEEDS) or
            (url in SUPPORT and part.scheme=='https' and not part.query and not part.fragment and
             part.netloc in {'www.jxxf.gov.cn','www.ay.gov.cn','www.shanghai.gov.cn','www.songjiang.gov.cn',
                              'www.mayang.gov.cn','cbgc.scol.com.cn'} and '..' not in part.path) or
            (url in WATCH and part.scheme=='https' and part.netloc in WATCH_HOSTS and
             not part.query and not part.fragment and not '..' in part.path))

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

_ctx=ssl.create_default_context()
_thread=threading.local()
_proxy=bool(getproxies().get('https'))

def connection(url,headers):
    # One persistent HTTPS connection per worker. Preserve the OS proxy when configured.
    if _proxy:
        return _thread.opener.open(Request(url,headers=headers),timeout=7)
    dest=urlsplit(url)
    c=getattr(_thread,'connection',None)
    if c is None or c.host!=dest.hostname:
        if c:c.close()
        c=_thread.connection=http.client.HTTPSConnection(dest.hostname,timeout=7,context=_ctx)
    try:
        c.request('GET',dest.path or '/',headers=headers)
        response=c.getresponse()
        if response.status!=200:
            c.close()
            raise HTTPError(url,response.status,response.reason,response.headers,response)
        return response
    except Exception:
        c.close()
        raise

def download(url, headers=None, response=None):
    check(supported(url),'站点或路径未登记')
    if not hasattr(_thread,'opener'):
        from urllib.request import HTTPSHandler
        _thread.opener=build_opener(NoRedirect(),HTTPSHandler(context=_ctx))
    for attempt in range(2):
        request_headers={'User-Agent':'SeasonalFoodResearch/0.3 (public sources check)','Accept-Encoding':'gzip',**(headers or {})}
        try:
            with connection(url,request_headers) as res:
                check(res.status==200 and res.headers.get_content_type() in ('text/html','application/xhtml+xml'),'未返回正文网页')
                data=res.read(SIZE+1)
                check(0<len(data)<=SIZE,'正文大小异常')
                if response is not None:
                    for tag in ['ETag','Last-Modified']:
                        value=res.headers.get(tag,'')
                        if value and re.fullmatch(r'[\x20-\x7e]{1,250}',value):response[tag]=value
                return data
        except HTTPError as exc:
            if exc.code==304 and headers:
                exc.close()
                return None
            # This CMS sometimes canonicalizes a single prefix. Only accept that exact same-host path.
            dest=urljoin(url,exc.headers.get('Location',''))
            exc.close()
            if (not attempt and exc.code in (301,302) and url.startswith('https://ny.ganzhou.gov.cn/gznw/')
                    and dest==url.replace('/gznw/','/') and supported(dest)):
                url=dest
            else:raise
        except (OSError,http.client.HTTPException) as exc:
            if getattr(_thread,'connection',None):_thread.connection.close()
            if attempt or isinstance(getattr(exc,'reason',exc),(ssl.SSLError,TimeoutError)):raise
        time.sleep(0.7)

def reason(exc):
    if isinstance(exc,HTTPError):return f'HTTP {exc.code}，未读到正文'
    if isinstance(exc,URLError):exc=exc.reason
    if isinstance(exc,ssl.SSLCertVerificationError):return 'HTTPS 证书校验未通过'
    if isinstance(exc,ssl.SSLError):return '未能建立安全连接'
    if isinstance(exc,TimeoutError) or 'timed out' in str(exc):return '连接超时'
    if isinstance(exc,(OSError,http.client.HTTPException)):return '网络访问失败'
    if isinstance(exc,(etree.Error,UnicodeError)):return '网页格式或编码无法解析'
    return str(exc)[:90]

EXPECTED = (OSError,ValueError,EOFError,zlib.error,http.client.HTTPException,etree.Error)
# Narrow and wide discovery are intentionally independent of watch.json.
FRUIT = re.compile('草莓|西梅|枇杷|蓝莓|树莓|桑葚|橘|脐橙|甜橙|红橙|血橙|蜜橙|冰糖橙|红美人|柑|柚|金桔|蜜桔|糖桔|橙子|沃柑|爱媛|耙耙柑|春见|柠檬|杨梅|荔枝|龙眼|桂圆|莲雾|释迦|番荔枝|番石榴|芭乐|猕猴桃|奇异果|火龙果|百香果|菠萝|凤梨|芒果|榴莲|牛油果|木瓜|杨桃|香蕉|苹果|山楂|无花果|石榴|葡萄|提子|车厘子|樱桃|柿子|甜柿|脆柿|冬枣|青枣|鲜枣|水蜜桃|冬桃|油桃|雪梨|香梨|秋月梨|酥梨|梨园|蜜瓜|哈密瓜|西瓜|甜瓜')
WIDE = re.compile('鲜果|水果|果树|果园|果农|果业|果品|果香|果王|橙|桔|莓|头茬|尝鲜|开摘|开园采摘|甜蜜上市|首批采收|抢鲜上市|丰收果')
EXPO=re.compile('农业博览会|农博会|农产品.{0,6}交易会|农交会|绿色食品博览会|果品博览会|水果展|展销会|果业博览会|果品评|采摘季|农产品展|品鉴评优|果王|果品质量|品鉴活动|果品金奖|品质品鉴|果品大赛|金奖名单|品质评比|(?:脐橙|草莓|葡萄|猕猴桃|柑橘|苹果|蜜桃|蜜柚|金桔)王')
RESEARCH=re.compile('桃产业|桃资源|苹果|草莓|水蜜桃|桃种质|果实硬度|鲜食葡萄|蓝莓|果实品质|柑橘|柑桔|柚|番石榴|柠檬|香蕉|荔枝|火龙果|猕猴桃')
def pass_title(name,feed=None):
    if premium.excluded(name):return ''
    if reputation.tags(name) and (reputation.FOODS.search(name) or FRUIT.search(name)):return '知名卖点'
    if feed and feed.lane=='会展':return '展会' if EXPO.search(name) else ''
    if feed and feed.lane=='研究':
        if feed.key=='gdfruit' and FRUIT.search(name):return '品种'
        return '研究' if RESEARCH.search(name) else ''
    if re.search('橙香园.{0,9}(?:越野|机车|音乐)|机车|越野赛道|执法检查',name) and '冰糖橙' not in name:return ''
    if EXPO.search(name) or (premium.AWARD.search(name) and (FRUIT.search(name) or WIDE.search(name))):return '展评'
    if discovery.lanes(name) and (FRUIT.search(name) or WIDE.search(name)):return '特色'
    if re.search('果二代|果商|果农|种植大户|果香|果篮|当季鲜|名特优新|优质果|品鉴评选|采摘地图|采摘攻略',name):return '宽搜'
    return '品名' if FRUIT.search(name) else ('宽搜' if WIDE.search(name) else '')

def read_column(feed, url, raw):
    items={}
    for a in parse(raw,url).xpath('//a[@href]'):
        link=urljoin(url,a.get('href').strip())
        if link.startswith('http://www.gdaas.cn/'):link='https://'+link[7:]
        if not feed.accepts(link):continue
        title=clean(a.get('title') or a.text_content())
        if feed.key in ('hz','jd'):
            title=re.sub(r'\s*20\d\d-\d\d-\d\d\s+\d\d:\d\d$','',title.lstrip(' ·'))
        if feed.key=='fair':
            title=re.split('20[0-9]{2}年[0-9]{1,2}月',title)[0].strip()
        title=re.sub(r'^\[.+?\]\s*','',title)
        title=re.sub(r'\s*(?:20\d\d-)?\d{2}-\d{2}$','',title)
        if not title or title in ('进入页面分享','分享','详情'):continue
        # List dates are hints. Never use dates from a URL as the publication date.
        container=a.getparent()
        dates=container.xpath('./span|./a/span[contains(@class,"time") or @class="sj_gztzri"]')
        stamp=''
        for x in dates:
            if (stamp:=visible_date(clean(x.text_content()))):break
        if link not in items or (stamp and not items[link]['stamp']) or (bool(stamp)==bool(items[link]['stamp']) and len(title)>len(items[link]['title'])):
            row=dict(url=link,title=title,stamp=stamp,feed=feed.key,via=pass_title(title,feed),page=url)
            if feed.key=='fair':
                row.update(eventStart=stamp,stamp='')
            items[link]=row
    check(items,'页面没有可识别的文章链接')
    return list(items.values())

def fetch_group(tasks,fn,limit=15,delay=0.65):
    by_host={}
    for item in tasks:
        by_host.setdefault(urlsplit(item['url']).hostname,[]).append(item)
    def worker(items):
        results=[]
        start=0
        for item in items:
            wait=start+delay-time.monotonic()
            if wait>0:time.sleep(wait)
            start=time.monotonic()
            results.append(fn(item))
        return results
    with ThreadPoolExecutor(max_workers=limit) as workers:
        return [x for batch in workers.map(worker,by_host.values()) for x in batch]

def collect_columns(today,read=download,delay=0.65,columns=None):
    columns=COLUMNS if columns is None else columns
    def one(task):
        url=task['url']
        info=dict(**task,checked=now(),error='',count=0)
        try:
            entries=read_column(COLUMNS[url],url,read(url))
            info['count']=len(entries)
        except EXPECTED as exc:
            info['error']=reason(exc)
            entries=[]
        return info,entries
    jobs=[dict(url=url,feed=f.key) for url,f in columns.items()]
    parts=[one(job) for job in jobs] if not delay else fetch_group(jobs,one,delay=delay)
    pages=[p for p,_ in parts]
    catalog={}
    for _,items in parts:
        for i in items:catalog.setdefault(i['url'],i)
    candidates=[]
    for f in FEEDS:
        matches=[item for item in catalog.values() if item['feed']==f.key and item['via']]
        # Preserve room for fair results and differentiated fruit even with many routine stories.
        matches.sort(key=lambda x:(x['via']!='知名卖点',-premium.priority(x['title']),x['via']!='展评'))
        left=f.cap
        for item in discovery.diversify(matches,lambda t:discovery.route_for(t['title'])):
            days=f.window if f.lane in ('会展','研究') else (100 if item['via']=='展评' else 30)
            if item['stamp'] and item['stamp']<(today-timedelta(days=days)).isoformat():
                item['skip']=f'栏目发文日超过 {days} 天'
            elif not left:
                item['skip']='超出本轮篇数上限'
            else:
                candidates.append(item.copy())
                left-=1
    return pages,list(catalog.values()),candidates
