"""Read Fujian's public seed notices. Nothing here writes to the product catalogue."""
from __future__ import annotations
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

_HOST = "nynct.fujian.gov.cn"
_FEED = "https://" + _HOST + "/ztzl/xdzy/tzgg_6125/"
_ALLOWED = frozenset("芋头 花椰菜 苦瓜 丝瓜 南瓜 冬瓜 茄子 芥菜 秋葵 青菜 黄瓜 番茄 甘蓝 萝卜 甜椒 辣椒 豇豆 大白菜 芥蓝 菜心 西兰花 银耳 双孢菇 杏鲍菇 金针菇 木耳 口蘑 黄精 香菇".split())
_CROP = {"槟榔芋": "芋头", "黄秋葵": "秋葵", "小白菜": "青菜", "毛木耳": "木耳", "双孢蘑菇": "双孢菇", "多花黄精": "黄精"}
_LOG = logging.getLogger(__name__)
_VERSION = "fj-v2"
_LIMIT = 18 * 1024 * 1024


def _safe(url):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.netloc == _HOST and p.path.startswith("/")
    except ValueError:
        return False


class _Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _safe(newurl):
            raise ValueError("Non-Fujian redirect refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Links(HTMLParser):
    def __init__(self, url):
        super().__init__()
        self.base = url
        self.current = self.title = ""
        self.parts = []
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        fields = dict(attrs)
        self.current = urldefrag(urljoin(self.base, fields.get("href") or ""))[0]
        self.title = fields.get("title") or ""
        self.parts = []

    def handle_data(self, data):
        if self.current:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            if _safe(self.current):
                title = re.sub(r"\s+", "", self.title or "".join(self.parts))
                if len(title) >= len(self.links.get(self.current, "")):
                    self.links[self.current] = title
            self.current = ""


def _links(url, raw):
    doc = _Links(url)
    doc.feed(raw.decode("utf-8", "replace"))
    return doc.links


def _atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _extract(raw):
    if not raw.startswith(b"%PDF"):
        raise ValueError("Not a PDF")
    exe = shutil.which("pdftotext")
    if exe:
        p = subprocess.run([exe, "-layout", "-enc", "UTF-8", "-", "-"],
                           input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=24, check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return p.stdout.decode("utf-8")
    from pypdf import PdfReader
    doc = PdfReader(io.BytesIO(raw))
    if len(doc.pages) > 512:
        raise ValueError("PDF page limit")
    return "\f".join(page.extract_text() or "" for page in doc.pages)


def _first(pattern, text):
    found = re.search(pattern, text)
    return found[0] if found else ""


def _num(label, text):
    return _first(label + r"(?:为|约|平均)?[0-9]+(?:\.[0-9]+)?(?:千克|厘米|毫米|克|%|分|级|天)", text)


def _join(*args):
    return "，".join(x for x in args if x)


def _vegetable(crop, text):
    # Use measured product attributes. Never map a local trial site to a supplier.
    weight = _first(r"(?:单果重|单瓜重|单株商品重|平均单株重|单株重|单瓜质量|单个母芋重|单荚重|平均粒重|单球重|花球重|母芋重)(?:约|为|平均)?\d+(?:\.\d+)?(?:～\d+(?:\.\d+)?)?(?:克|千克|公斤)(?:左右|以上)?", text)
    if not weight:
        weight = _first(r"(?:菌盖直径|瓜长|果长|球高|球径|花球直径)(?:约|为|平均)?\d+(?:\.\d+)?(?:～\d+(?:\.\d+)?)?(?:毫米|厘米)(?:左右|以上)?", text)
    color = r"果皮|果形|果型|老熟瓜皮|瓜形|瓜皮|商品瓜皮|瓜色|果色|果实(?!商品)|瓜呈|瓜肉|果肉[紫黄白绿红]|嫩果|荚色|荚型|芋肉|母芋圆|花球[呈白绿紧高]|花球[松较半]"
    if crop in {"青菜", "芥蓝", "芥菜", "菜心", "大白菜", "甘蓝"}:
        color = r"叶色|叶深绿|叶片阔|叶片卵圆|薹叶|叶片尖叶|叶片近圆|叶近圆|叶柄[宽短]|叶椭圆|叶片呈|叶绿色|叶中等|叶片绿色|菜薹|叶形为"
    if crop in {"银耳", "双孢菇", "杏鲍菇", "金针菇", "木耳", "口蘑", "香菇"}:
        color = r"子实体呈|朵型|菌盖[呈表为洁白]|鲜耳腹面|耳片|形似"
    if crop == "黄精":
        color = r"根状茎肥厚|根茎[呈肥]"
        weight = _first(r"节长[0-9.～]+厘米，(?:直径|根茎粗)[0-9.～]+厘米", text)
    if crop == "木耳":
        weight = _first(r"平均长度[0-9.]+厘米、宽度[0-9.]+厘米", text)
    if crop == "口蘑":
        size = re.search(r"菌盖[^。，]{1,14}，平均直径([0-9.]+厘米)", text)
        if size:
            weight = "菌盖平均直径" + size[1]
    parts = [x for x in re.split("[：。；，、]", text) if re.match(color, x) and len(x) < 18 and not re.search(r"\d", x)]
    maturity = _first(r"早中熟|中早熟|中迟熟|中晚熟|早熟|中熟|迟熟|晚熟", text)
    cycle = _first(r"(?:夏秋季|早春大棚栽培|春季栽培|春植|春、秋冬季|夏、秋季|秋季|冬春茬|早春|春)?(?:从)?(?:播种|定植)(?:到|至|后)(?:始收|初收|采收|收获)?约?\d+(?:～\d+)?天(?:左右)?(?:即可采收|采收|始收)?", text)
    if not cycle:
        cycle = _first(r"(?:栽培周期|全生育期)约?\d+(?:～\d+)?天(?:左右)?", text)
    sweet = _first(r"(?:还原糖|总糖|可溶性糖)(?:含量)?(?:为)?[0-9.]+(?:克/100克|%)", text)
    if not sweet and "每100克鲜" in text:
        z = _first(r"(?:还原糖|总糖|可溶性糖)(?:含量)?(?:为)?[0-9.]+克", text.split("每100克鲜", 1)[1].split("。", 1)[0])
        if z:
            sweet = "每100克鲜样含" + z.replace("含量", "")
    soluble = _first(r"可溶性固形物(?:含量)?(?:为)?[0-9.]+(?:克/100克|%)", text)
    taste = re.findall("脆甜|脆、甜|质粉味甜|口感甜|肉质紧实|果肉致密|口感嫩滑|质地香粉|肉质结实|味如板栗|肉质粉糯|肉质脆|肉质松软|味清甜|菇体结实|口感脆嫩", text)
    return dict(spec=weight, maturity=_join(maturity, cycle), taste=_join(*taste[:2]),
                appearance=_join(*parts[:2]), sugar=_join(sweet, soluble))


def _records(raw):
    parts = raw.split('\x0c')
    parts = [re.sub('\\s+', '', re.sub('^\\s*[-－—]\\s*\\d+\\s*[-－—]\\s*$', '', p, flags=re.M)) for p in parts]
    offsets = []
    offset = 0
    for a in parts:
        offset += len(a)
        offsets.append(offset)
    text = ''.join(parts)
    keys = list(re.finditer('品种名称[:：]([^：:。，、；]{1,24}?)(?=申请|审定|选育|育种|申报|生育|品种来源)', text))
    for i, m in enumerate(keys):
        block = text[m.end():keys[i + 1].start() if i + 1 < len(keys) else None]
        if '特征特性' not in block or '产量表现' not in block:
            continue
        header = text[max(0, m.start() - 58):m.start()]
        page = next((j + 1 for j, k in enumerate(offsets) if k > m.start()))
        parts = block.split('特征特性', 1)[1].split('产量表现', 1)
        yield (page, header, m[1], parts[0], parts[1])


def _parse(raw, url, title, day=''):
    signature = re.search('福建省农业农村厅(20\\d\\d)年(\\d{1,2})月(\\d{1,2})日', re.sub('\\s+', '', raw[:2500]))
    if signature:
        day = f'{signature[1]}-{int(signature[2]):02d}-{int(signature[3]):02d}'
    rows = []
    label = '初审公示，尚须核对正式审定结果' if '初审' in title else '正式品种公告'
    scope = '福建省' + label + '，试验指标，实际供货另核'

    def send(g, n, link, doc, scope, day, **facts):
        data = {k: v for k, v in facts.items() if v and len(v) <= 75}
        if data:
            rows.append(dict(id='', goods=g, name=n, title=doc[:96], url=link, scope=scope, date=day, facts=data))
    for page, h, n, s, k in _records(raw):
        if not re.fullmatch('[\\w\\-（）()·]{1,16}', n) or '品种名称' in k or len(s) > 1500:
            continue
        link = url + '#page=' + str(page)
        s = s.replace('％', '%')
        k = re.split('附件\\s*[3三]|撤销审定主要农作物品种目录', k, maxsplit=1)[0]
        crop = h.split('作物种类：')[-1]
        crop = _CROP.get(crop, crop)
        if crop in _ALLOWED:
            send(crop, n, link, title, scope, day, **_vegetable(crop, s))
            continue
        if '非主要' in title:
            continue
        if '米质' in s or '垩白度' in s or '整精米率' in s:
            if '加工专用' in s + k or '米质一般' in s + k:
                continue
            part = s[:28] + k[-175:]
            if '糯稻' in part + s or '糯米' in part + s:
                g = '糯米'
            elif '籼粳' in part or '粳籼' in part:
                continue
            elif '籼' in part:
                g = '籼米'
            elif '粳' in part:
                g = '粳米'
            else:
                continue
            if not re.search('优质|米质较优|米质优|米质好|达部标|糯稻|食味鉴评', s + k):
                continue
            metrics = _join(_num('(?<!千)粒长', s), _first('长宽比(?:为|约)?\\d[.]\\d{1,2}', s), _num('垩白度', s))
            desc = _join(_num('透明度', s))
            taste = _join(_num('食味鉴评', s))
            mature = _first('全生育期(?:为|两年区试平均|平均|约)?\\d{2,3}(?:\\.\\d+)?天', s)
            if not metrics:
                continue
            send(g, n, link, title, scope, day, spec=metrics, appearance=desc, taste=taste, maturity=mature)
        elif ('鲜穗采收' in s or ('果穗' in s and '鲜百粒重' in s)) and ('玉米' in k or '玉米' in s or '审玉' in h):
            spec = _join(_num('穗长', s), _num('穗粗', s), _num('鲜百粒重', s))
            appearance = _join(_first('果穗(?:短|长)?(?:筒型|锥型|圆筒形|筒形|锥形|圆柱形|柱形|圆锥形)', s), _first('[黄紫白黑红花橙]{1,3}粒[白红黄紫]{1,2}轴', s))
            sugar = _join(_num('可溶性总糖', s), _num('还原糖', s))
            taste = _first('外观[及与]品尝鉴定(?:平均|得分|为)?[0-9.]+分', s)
            mature = _first('(?:春播|夏播)?(?:播种|出苗)至(?:鲜穗采收期?|采青日数)(?:为|平均)?\\d{2,3}(?:\\.\\d+)?天', s)
            if spec:
                send('玉米', n, link, title, scope, day, spec=spec, appearance=appearance, sugar=sugar, taste=taste, maturity=mature)
        elif '标准荚长' in s or ('采青' in s and '鲜籽粒' in s and ('豆' in k)):
            spec = _join(_num('标准荚长', s), _num('鲜百粒重', s))
            sugar = _first('每100克鲜籽粒含可溶性糖[0-9.]+克', s)
            appearance = _first('鲜籽粒[淡浅黄翠绿白紫]+色', s)
            mature = _first('(?:春播|夏播)?出苗至采青(?:平均日数|平均)?[0-9.]+天', s)
            if spec:
                send('毛豆', n, link, title, scope, day, spec=spec, sugar=sugar, appearance=appearance, maturity=mature)
        elif '大豆' in s[:45] + k[-165:] and '百粒重' in s and ('菜用' not in s + k):
            spec = _num('百粒重', s)
            appearance = _join(_first('籽粒(?:椭圆形|圆形|扁圆形|卵圆形)', s), _first('种皮[淡黄青绿灰白]+色', s))
            mature = _first('(?:春播|夏播)?(?:出苗至成熟|全生育期|生育期|生育日数)(?:平均为|平均|为)?[0-9.]+天', s)
            if spec:
                send('黄豆', n, link, title, scope, day, spec=spec, appearance=appearance, maturity=mature)
    return rows


def _results(documents):
    by_key = {}
    for doc in documents.values():
        for row in doc.get("rows", []):
            key = row["goods"], row["name"]
            rank = ("初审" not in row["scope"], row["date"], len(row["facts"]))
            if key not in by_key or by_key[key][0] < rank:
                by_key[key] = rank, row
    return [p[1] for p in by_key.values()]


def fetch_updates(cache: Path) -> list[dict]:
    """Return the latest local snapshot, including cached records on network failure."""
    folder = Path(cache) / "fj-notices"
    folder.mkdir(parents=True, exist_ok=True)
    state = folder / "records.json"
    try:
        docs = json.loads(state.read_text(encoding="utf-8"))
        if not isinstance(docs, dict):
            docs = {}
    except (ValueError, OSError):
        docs = {}
    opener = build_opener(_Redirect())
    earliest = 0.0

    def read(url):
        nonlocal earliest
        if not _safe(url):
            raise ValueError("Unsafe URL")
        time.sleep(max(0.0, earliest - time.monotonic()))
        earliest = time.monotonic() + 1.6
        with opener.open(Request(url, headers={"User-Agent": "Xunxian/1.0 (public crop notices)"}), timeout=15) as res:
            if not _safe(res.geturl()):
                raise ValueError("Foreign response")
            data = res.read(_LIMIT + 1)
        if len(data) > _LIMIT:
            raise ValueError("Document exceeds limit")
        return data

    try:
        index = _links(_FEED, read(_FEED))
    except Exception as exc:
        _LOG.warning("福建目录读取失败，沿用缓存 %s", exc)
        return _results(docs)
    notices = [(u, t) for u, t in index.items()
               if re.search(r"(?:初审通过|审定|认定).*农作物品种.*(?:公示|通告|公告)", t)
               and not re.search("申报|办法|方案|备案工作", t)
               and urlsplit(u).path.lower().endswith((".htm", ".html", ".pdf"))]
    for notice, title in notices[:6]:
        try:
            direct = urlsplit(notice).path.lower().endswith(".pdf")
            day = ""
            links = {notice: title}
            if not direct:
                digest = hashlib.sha256(notice.encode()).hexdigest()
                html = folder / (digest + ".html")
                if html.is_file() and time.time() - html.stat().st_mtime < 86400:
                    body = html.read_bytes()
                else:
                    body = read(notice)
                links = _links(notice, body)
                if any(urlsplit(u).path.lower().endswith(".pdf") for u in links):
                    if not html.is_file() or body != html.read_bytes() or time.time() - html.stat().st_mtime >= 86400:
                        _atomic(html, body)
                published = re.search(r"发布时间[：:]\s*(20\d\d-\d\d-\d\d)", body.decode("utf-8", "ignore"))
                if published:
                    day = published[1]
            for url, label in list((u, v) for u, v in links.items()
                                   if urlsplit(u).path.lower().endswith(".pdf")
                                   and not re.match(r"^(?:附件\s*\d*[.、：-]?)?(?:拟)?撤销", v))[:3]:
                old = docs.get(url, {})
                digest = hashlib.sha256(url.encode()).hexdigest()
                src = folder / (digest + ".pdf")
                if old.get("version") == _VERSION and old.get("title") == title and src.is_file():
                    if time.time() - src.stat().st_mtime < 7 * 86400:
                        continue
                raw = read(url)
                sha = hashlib.sha256(raw).hexdigest()
                if old.get("sha") == sha and old.get("version") == _VERSION and old.get("title") == title and src.is_file():
                    os.utime(src)
                    continue
                rows = _parse(_extract(raw), url, title, day)
                if not rows:
                    _LOG.warning("福建附件没有可核实品种，保留旧缓存 %s", url)
                    continue
                _atomic(src, raw)
                docs[url] = dict(version=_VERSION, title=title, sha=sha, rows=rows)
                _atomic(state, json.dumps(docs, ensure_ascii=False).encode("utf-8"))
        except Exception as exc:
            _LOG.warning("福建品种公告读取失败，沿用缓存 %s %s", notice, exc)
            if isinstance(exc, HTTPError) and exc.code in (403, 429):
                break
    return _results(docs)
