"""Uncredentialed discovery and bounded readers for public agricultural sources.

All responses are candidate material. A search hit is not a verified claim. This
module has no access to the settings store, model providers, or buyer records.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPSConnection
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlencode, urljoin, urlsplit, urldefrag, unquote, parse_qs
from zipfile import ZipFile
import gzip
import html as entities
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unicodedata

from lxml import etree, html
from local_feeds import HOME, save, load, digest

_CACHE = HOME / '深查缓存'
_MAX_BYTES = 16_000_000
_MAX_TEXT = 2_000_000
_LOCK = threading.Lock()
_READY = {}
# Synthetic addresses used by Windows tunnel clients are never accepted for
# arbitrary hosts. This exception requires an allowlisted name and verified TLS.
_SYNTHETIC = ipaddress.ip_network('198.18.0.0/15')
_PUBLIC_SUFFIXES = (
    'gov.cn', 'gov.tw', 'gov.hk', 'gov.mo', 'ac.cn', 'edu.cn', 'edu.tw',
    'org.cn', 'caas.cn', 'catas.cn', 'fao.org', 'cgiar.org', 'usda.gov',
    'nih.gov', 'edu', 'doi.org', 'openalex.org', 'crossref.org', 'agri.cn',
    'news.cn', 'chinanews.com.cn', 'chinanews.com', 'people.com.cn',
    'gdaas.cn', 'faas.cn', 'saas.sh.cn', 'chinaseed114.com', 'fruitsci.zzgss.cn',
    'spgykj.com.cn', 'cqvip.com', 'cnki.net', 'cnki.com.cn', 'wanfangdata.com.cn',
    'casb.org.cn', 'sinogi.cn', 'culturalheritage.mo', 'agriir.cn',
)
_PRIVATE = re.compile(
    r'(?i)(?:\b(?:sk|tvly|ak)-[a-z0-9_-]{10,}|bearer\s|(?:token|api[-_]?key|'
    r'password|secret|signature|sessionid|cookie|auth|credential|密钥|密码|令牌)'
    r'\s*[=:：]|[?&](?:key|sig|sid)=|[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d))'
)


def configure(cache_dir):
    """Redirect this module's cache, e.g. to a temporary directory for tests."""
    global _CACHE
    _CACHE = Path(cache_dir)
    _CACHE.mkdir(parents=True, exist_ok=True)


def _file(section, key):
    return _CACHE / section / (digest(key) + '.json.gz')


def _cached(section, key, ttl):
    path = _file(section, key)
    try:
        if time.time() - path.stat().st_mtime < ttl:
            return load(path)
    except (ValueError, OSError, EOFError):
        pass
    return None


def _validated(url):
    if not isinstance(url, str) or not url or len(url) > 1800 or re.search(r'[\s\\<>"\x00-\x1f]', url):
        raise ValueError('无效公开网址')
    u = urlsplit(url)
    h = u.hostname or ''
    if (u.scheme not in ('https', 'http') or u.netloc.lower() != h
            or not re.fullmatch(r'(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,24}', h)
            or h.endswith(('.internal', '.localhost', '.local', '.lan', '.test', '.home', '.invalid'))
            or _PRIVATE.search(unquote(url))
            or re.search(r'\.(?:exe|msi|bat|cmd|ps1|dll|jar|vbs|js|apk|7z|rar)$', unquote(u.path), re.I)):
        raise ValueError('仅限无凭据的公开资料网址')
    return u


def _public(url):
    try:
        _validated(url)
        return True
    except (ValueError, TypeError):
        return False


def _addresses(host, port):
    records = socket.getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_STREAM)
    trusted = port == 443 and any(host == s or host.endswith('.'+s) for s in _PUBLIC_SUFFIXES)
    ips = []
    for family, socktype, proto, _, target in records:
        address = ipaddress.ip_address(target[0])
        if not (address.is_global and not address.is_multicast) and not (trusted and address in _SYNTHETIC):
            raise ValueError('解析地址不属于允许的公开网络')
        ips.append((family, socktype, proto, target))
    if not ips:
        raise ValueError('无可用地址')
    return ips


def _connect(host, port, timeout):
    # Bind the connection to the checked IP. HTTPSConnection still checks
    # the DNS name, certificate and SNI, even if the resolver changes later.
    deadline = time.monotonic() + timeout
    for family, typ, proto, target in _addresses(host, port):
        if time.monotonic() >= deadline:
            break
        sock = socket.socket(family, typ, proto)
        try:
            sock.settimeout(max(.1, deadline-time.monotonic()))
            sock.connect(target)
            return sock
        except OSError:
            sock.close()
    raise OSError('连接失败或超时')


def _pace(host, interval):
    with _LOCK:
        now = time.monotonic()
        wait = _READY.get(host, 0) - now
        if wait > 1.25:
            raise TimeoutError('资料站点冷却中')
        _READY[host] = max(_READY.get(host, 0), now) + interval
    if wait > 0:
        time.sleep(wait)


def _fetch(url, *, timeout=10, max_bytes=_MAX_BYTES):
    deadline = time.monotonic() + timeout
    for _ in range(4):
        u = _validated(url)
        host = u.hostname
        tls = u.scheme == 'https'
        if not tls and any(host == s or host.endswith('.'+s) for s in _PUBLIC_SUFFIXES):
            url = u._replace(scheme='https').geturl()
            u = _validated(url)
            tls = True
        _pace(host, 1.1 if host.startswith(('api.', 'sou.')) else .7)
        left = deadline-time.monotonic()
        if left <= 0:
            raise TimeoutError('读取超时')
        conn = (HTTPSConnection if tls else HTTPConnection)(host, timeout=min(6, left))
        conn._create_connection = lambda addr, t, source_address=None: _connect(addr[0], addr[1], t)
        try:
            uri = quote((u.path or '/') + ('?' + u.query if u.query else ''), safe="/%?=&:;,$!()*+-_~@'")
            conn.request('GET', uri, headers={
                'User-Agent':'Xunxian-Local/1.0 (public agriculture research)',
                'Accept-Encoding':'gzip', 'Connection':'close',
            })
            with conn.getresponse() as res:
                if res.status in (301, 302, 303, 307, 308):
                    newurl = urljoin(url, res.getheader('Location', ''))
                    if newurl == url or (tls and _validated(newurl).scheme != 'https'):
                        raise ValueError('拒绝重定向')
                    url = newurl
                    continue
                if res.status in (429, 403, 503):
                    retry = res.getheader('Retry-After') or ''
                    delay = min(86400, max(900, int(retry))) if retry.isdigit() else 900
                    with _LOCK:
                        _READY[host] = time.monotonic()+delay
                if res.status != 200:
                    raise ValueError('公开站点 HTTP '+str(res.status))
                size = res.getheader('Content-Length') or ''
                if size.isdigit() and int(size) > max_bytes:
                    raise ValueError('文件过大')
                data = bytearray()
                while len(data) <= max_bytes:
                    if time.monotonic() > deadline:
                        raise TimeoutError('正文读取超时')
                    chunk = res.read1(65536)
                    if not chunk:
                        break
                    data.extend(chunk)
                if len(data)>max_bytes:
                    raise ValueError('文件过大')
                data = bytes(data)
                if data.startswith(b'\x1f\x8b'):
                    with gzip.GzipFile(fileobj=BytesIO(data)) as z:
                        data = z.read(max_bytes+1)
                if len(data)>max_bytes or not data:
                    raise ValueError('正文为空或解压后过大')
                return data, url, res.getheader('Content-Type') or ''
        finally:
            conn.close()
    raise ValueError('重定向次数过多')


def _compact(value):
    return '' if value is None else ' '.join(str(value).split())


def _plain(value):
    if isinstance(value, list):
        value = ' '.join(str(x) for x in value)
    return _compact(entities.unescape(re.sub(r'<[^>]{1,300}>', '', value or '')))


def _decode(raw):
    for encoding in ('utf-8-sig','gb18030','big5'):
        try:
            return raw.decode(encoding)
        except UnicodeError:
            pass
    return raw.decode('utf-8','replace')


def _table(rows):
    """Repeat headers alongside row values, without copying adjacent row values."""
    header = []
    seen = 0
    remaining = _MAX_TEXT
    for row in rows:
        row = [_compact(k)[:512] for k in row]
        while row and not row[-1]:
            row.pop()
        if not row:
            continue
        if not header and len(row)>1:
            header = row
        elif header and len(row)>1 and seen % 5 == 0:
            yield '【列名】'+' | '.join(header)
        line = ' | '.join(row)
        remaining -= len(line)+1
        if remaining<0:
            break
        yield line
        seen += 1


def _sheet_text(raw):
    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
    with ZipFile(BytesIO(raw)) as z:
        if len(z.filelist)>2000 or sum(i.file_size for i in z.infolist())>32_000_000:
            raise ValueError('附件解压规模过大')
        if 'word/document.xml' in z.namelist():
            doc = etree.fromstring(z.read('word/document.xml'), parser=parser)
            lines = []
            for item in doc.xpath('//*[local-name()="body"]/*'):
                if item.tag.endswith('}tbl'):
                    rows = ([''.join(c.itertext()) for c in row.xpath('./*[local-name()="tc"]')]
                            for row in item.xpath('./*[local-name()="tr"]'))
                    lines.extend(_table(rows))
                elif item.tag.endswith('}p'):
                    lines.append(''.join(item.itertext()))
            return 'docx', '\n'.join(lines)[:_MAX_TEXT]
        if 'xl/workbook.xml' in z.namelist():
            import openpyxl
            workbook = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
            try:
                lines = []
                length = 0
                for sheet in workbook.worksheets[:20]:
                    lines.append('【工作表】'+sheet.title)
                    rows = sheet.iter_rows(max_row=min(sheet.max_row or 10000,10000),
                                           max_col=min(sheet.max_column or 70,70),values_only=True)
                    for line in _table(rows):
                        lines.append(line)
                        length += len(line)
                        if length>=_MAX_TEXT:
                            return 'xlsx','\n'.join(lines)[:_MAX_TEXT]
                return 'xlsx','\n'.join(lines)
            finally:
                workbook.close()
    raise ValueError('不支持的附件类型')


def _pdf_text(raw, page):
    pages = []
    first = page or 1
    last = page+1 if page else 1499
    executable = shutil.which('pdftotext')
    if not executable and os.name == 'nt':
        folder = Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/WinGet/Packages'
        executable = next(iter(folder.glob('oschwartz10612.Poppler_Microsoft.*/poppler-*/Library/bin/pdftotext.exe')),None)
    if executable:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/'plain.txt'
            call = [executable,'-layout','-enc','UTF-8','-f',str(first),'-l',str(last),'-',str(out)]
            result = subprocess.run(call,input=raw,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                    timeout=12,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if result.returncode==0 and out.is_file():
                with out.open('rb') as fp:
                    pages = fp.read(6_000_000).decode('utf8','replace').replace('\r','').split('\f')
    else:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(raw))
        for ix in range(first-1, min(len(reader.pages),last,first+175)):
            pages.append(reader.pages[ix].extract_text(extraction_mode='layout'))
    return '\n'.join('【第%d页】\n%s'%(first+i,t.strip())for i,t in enumerate(pages)if t.strip())[:_MAX_TEXT]

def _html_rows(table):
    """Keep columns aligned under merged cells, without inferring shared values."""
    pending = {}
    for tr in table.xpath('.//tr')[:14000]:
        row = []
        for cell in tr.xpath('./th|./td')[:120]:
            while len(row) in pending:
                row.append('')  # Never copy another cultivar into a row.
            if len(row)>=120:
                break
            col=cell.get('colspan','1')
            span=cell.get('rowspan','1')
            width = max(1,min(120-len(row),int(col) if re.fullmatch(r'\d{1,3}',col) else 1))
            height = int(span) if re.fullmatch(r'\d{1,4}',span) else 1
            if height>1:
                for j in range(len(row),len(row)+width):
                    pending[j]=height
            row.extend([''.join(cell.itertext())]+['']*(width-1))
        pending={i:h-1 for i,h in pending.items() if h>1}
        yield row


def _html(raw, url):
    tree = html.fromstring(_decode(raw).encode(),parser=html.HTMLParser(encoding='utf-8', no_network=True))
    title = _compact(' '.join(tree.xpath('//title/text()') or tree.xpath('//h1[1]/text()')))[:180]
    if re.search('人机验证|验证码|安全验证|安全检查|Access denied|Just a moment|404 Not Found|页面不存在|访问异常|请完成验证|请求受限',title,re.I):
        raise ValueError('网页暂不可读')
    docs = []
    for node in tree.xpath('//a[@href]|//meta[@name="citation_pdf_url"]'):
        target = urljoin(url,node.get('href') or node.get('content') or '')
        if not _public(target):
            continue
        loc = urlsplit(target)
        if loc.path=='/zxfile/reader' and loc.hostname.endswith('.moa.gov.cn'):
            real = parse_qs(loc.query).get('file',[''])[0]
            if _public(real) and urlsplit(real).hostname==loc.hostname:
                target = real
        if (target!=url and
                (re.search(r'\.(pdf|docx?|xlsx?)(?:[?#]|$)|article/downloadArticleFile|download[Pp]df|pdf/preview',target,re.I)
                 or node.get('name')=='citation_pdf_url')):
            docs.append(target)
    for node in tree.xpath('//script|//style|//iframe|//noscript|//svg|//nav|//footer|//input|//button|//template|//*[@hidden]'):
        if node.getparent() is not None:
            node.drop_tree()
    tables = []
    for tb in tree.xpath('//table[not(.//table)]')[:100]:
        table = '\n'.join(_table(_html_rows(tb)))
        if table and tb.getparent() is not None:
            tables.append(table)
            replacement = html.Element('pre')
            replacement.text = '\n【表格】\n'+table+'\n【表格结束】\n'
            replacement.tail = tb.tail
            tb.getparent().replace(tb,replacement)
    for node in tree.xpath('//p|//li|//div|//tr|//br|//h1|//h2|//h3|//section'):
        node.tail = '\n'+(node.tail or '')
    text = '\n'.join(_compact(line) for line in tree.text_content().splitlines() if line.strip())
    return dict(title=title, kind='html',text=text[:_MAX_TEXT],attachments=list(dict.fromkeys(docs))[:10])


def _parse(raw, url, content_type=''):
    u = _validated(url)
    title = unquote(u.path.split('/')[-1])[:150] or u.hostname
    if raw.startswith(b'%PDF'):
        m = re.fullmatch('page=([1-9][0-9]{0,4})', u.fragment)
        data = dict(title=title,kind='pdf',text=_pdf_text(raw,int(m[1])if m else None))
    elif raw.startswith(b'PK'):
        kind, text = _sheet_text(raw)
        data = dict(title=title,kind=kind,text=text)
    elif raw.startswith(b'\xd0\xcf\x11\xe0'):
        raise ValueError('旧版 Office 二进制文件，保留附件地址待复核')
    elif b'<' in raw[:1024] or 'html' in content_type.lower():
        data = _html(raw, url)
    elif content_type.startswith('text/plain'):
        data = dict(title=title,kind='text',text=_decode(raw)[:_MAX_TEXT])
    else:
        raise ValueError('不支持的资料格式')
    if not data['text'].strip():
        raise ValueError('空白文件或仅有扫描图像')
    data['url']=url
    data.setdefault('attachments',[])
    return data


def read_document(url):
    """Return decoded source, preserving table lines and page selectors."""
    u = _validated(url)
    key = url if re.fullmatch('page=[1-9][0-9]{0,4}',u.fragment) else urldefrag(url)[0]
    hit = _cached('documents',key,30*86400)
    if hit:
        return hit
    if _cached('failures', key, 7200):
        raise ValueError('近期未成功读取，稍后重试')
    try:
        raw, final, typ = _fetch(key)
        if u.fragment and '#page=' in key:
            final = urldefrag(final)[0]+'#'+u.fragment
        value = _parse(raw, final, typ)
        if not value['title']:
            value['title'] = u.hostname
    except Exception as exc:
        save(_file('failures',key), {'error':type(exc).__name__})
        raise
    save(_file('documents',key),value)
    return value


def _abstract(title,url,abstract,provider,day=''):
    """Retain an indexed scholarly abstract as such, never as full text."""
    title = _plain(title)[:180]
    abstract = _plain(abstract)[:6500]
    if not title or not _public(url):
        return
    if abstract:
        doc = dict(url=url,title=title+' · '+provider+' 论文摘要',kind='abstract',
                   text='【论文摘要】'+title+'\n'+abstract,attachments=[],date=day)
        save(_file('documents',url),doc)
    return dict(title=title,url=url,snippet=abstract[:850],source=provider,date=day)


def _openalex(q):
    url = 'https://api.openalex.org/works?'+urlencode(dict(search=q,per_page=8,
        select='id,title,abstract_inverted_index,publication_date,doi,primary_location'))
    raw = _fetch(url, timeout=7, max_bytes=1_200_000)[0]
    for work in json.loads(raw)['results']:
        index = work.get('abstract_inverted_index') or {}
        words = {position:word for word,positions in index.items() for position in positions if 0<=position<5000}
        abstract = ' '.join(words[i] for i in sorted(words))
        if abstract:
            row = _abstract(work.get('title'),work.get('id'),abstract,'OpenAlex',work.get('publication_date')or '')
            if row:
                yield row
        else:
            location = work.get('primary_location')or {}
            link = location.get('pdf_url') or location.get('landing_page_url')or work.get('doi')
            if link and _public(link) and work.get('title'):
                yield dict(title=work['title'],url=link,snippet='',source='OpenAlex')


def _crossref(q):
    url = 'https://api.crossref.org/works?'+urlencode({'query.title':q,'rows':8,'select':'title,URL,abstract,published'})
    raw = _fetch(url, timeout=7,max_bytes=1_200_000)[0]
    for work in json.loads(raw)['message']['items']:
        link = work.get('URL')
        if not _public(link):
            continue
        title = _plain(work.get('title'))
        if title:
            # The DOI landing page should always be followed when available.
            yield dict(title=title,url=link,snippet=_plain(work.get('abstract'))[:800],source='Crossref')


def _news(q):
    url='https://sou.chinanews.com.cn/search.do?'+urlencode({'q':q})
    raw=_fetch(url,timeout=7,max_bytes=1_300_000)[0]
    s=_decode(raw)
    m=re.search(r'\bvar\s+docArr\s*=\s*(?=\[)',s)
    if not m:
        raise ValueError('未取得可解析的新闻结果')
    for item in json.JSONDecoder().raw_decode(s[m.end():])[0][:15]:
        title = _plain(item.get('title'))
        link = (item.get('url') or '').replace('http://','https://',1)
        if title and _public(link):
            yield dict(title=title,url=link,snippet=_plain(item.get('content_without_tag'))[:750],
                       source='中国新闻网',date=(item.get('createtime')or '')[:10])


_INDEXES = {
    '种业公告': 'https://zys.moa.gov.cn/gsgg/',
    '各省动态': 'https://www.moa.gov.cn/xw/qg/',
    '广东果树所': 'https://www.gdaas.cn/gdfruit/kycg/xpz/',
    '郑州果树所': 'https://zfri.caas.cn/xwzx/snxw/',
}


def _titles(name):
    url = _INDEXES[name]
    raw,final,_ = _fetch(url, timeout=6, max_bytes=1_000_000)
    root = html.fromstring(_decode(raw).encode(),parser=html.HTMLParser(encoding='utf-8',no_network=True))
    for a in root.xpath('//a[@href]'):
        title = _compact(a.get('title') or a.text_content())[:180]
        target = urljoin(final,a.get('href'))
        if (len(title)>4 and _public(target) and urlsplit(target).hostname == urlsplit(final).hostname
                and re.search(r'\.(?:html?|shtml|pdf|docx?|xlsx?)($|\?)',target,re.I)
                and not re.search('招聘|招标|任免|党务|党建|采购公告',title)):
            yield dict(title=title,url=target,snippet='',source=name)


def _provider(name, query):
    fixed = name in _INDEXES
    key = name if fixed else name+'|'+query
    ttl = 21600 if fixed or name=='news' else 86400*14
    result = _cached('queries',key,ttl)
    if result is not None:
        return result
    if _cached('issues',key,900):
        return []
    try:
        if fixed:
            rows=list(_titles(name))
        else:
            fn={'news':_news,'openalex':_openalex,'crossref':_crossref}[name]
            rows=list(fn(query))
    except Exception as exc:
        save(_file('issues',key),dict(provider=name,reason=type(exc).__name__))
        return []
    save(_file('queries',key),rows)
    return rows


def _norm(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).lower()).replace('號','号').replace('桔','橘')


def search(query,*,limit=5):
    """Search by public cultivar/ingredient keywords. No language model calls."""
    q=_compact(query)
    if not q or limit<=0:
        return []
    if _PRIVATE.search(q) or len(q)>200 or re.search(r'://|[<>@]',q):
        raise ValueError('仅可检索公开品种关键词')
    q = _compact(re.sub(r'(?i)\b(?:site|filetype|inurl):\S+', '', q).replace('"',''))
    tokens=[_norm(x)for x in q.split() if len(_norm(x))>1]
    if not tokens:
        return []
    # Bibliographic full-text indexes do poorly on long Chinese conjunctions.
    # Keep the first distinctive term and commodity, dropping research prompts.
    concise=' '.join(q.split()[:2])
    # Preserve new angles for subsequent rounds, e.g. tasting versus local history.
    topical=' '.join(q.split()[:4])
    if re.search('获奖|品鉴|展会|发布|博览会|上市|行情|产地|产区|乡村|收购|特产', q):
        jobs=[('news',topical),('各省动态',''),('种业公告',''),('openalex',concise)]
    else:
        jobs=[('openalex',concise),('news',topical),('crossref',topical),('广东果树所',''),('郑州果树所','')]
    scores={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        batches=[pool.submit(_provider,name,k)for name,k in jobs]
        for batch in batches:
            for r in batch.result():
                title,link = r.get('title')or '', r.get('url')
                if not title or not _public(link):
                    continue
                key=_norm(title)
                body=_norm(r.get('snippet')or '')
                matches=[8 if t in key else 3 if t in body else 0 for t in tokens]
                if not matches[0] or re.search('艺术节|形象大使|明星粉丝|钢琴|简历|招聘|录用|招标|软件设计|电视剧|直播带岗|影视剧',title):
                    continue
                authority=int(r.get('source') in _INDEXES)
                score=sum(matches)+2*matches[0]+4*authority
                if score>scores.get(link,(-1,None))[0]:
                    scores[link]=(score,r)
    # Avoid filling every slot with the same index; keep a primary-source link
    # when it matches the product name, instead of returning five near-duplicates.
    hits = sorted(scores.values(),key=lambda x:-x[0])
    chosen, overflow, seen, titles = [], [], set(), set()
    for _, r in hits:
        title = _norm(r['title'])
        if title in titles:
            continue
        titles.add(title)
        source = r.get('source')
        (overflow if source in seen else chosen).append(r)
        seen.add(source)
    return (chosen+overflow)[:min(limit,20)]
