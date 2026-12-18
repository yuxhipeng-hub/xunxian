"""Scoped workbench requests. Search and reading still use the configured gateway."""
from datetime import date, timedelta
import json
import re
from urllib.parse import urlsplit

import buyer_evidence as evidence
import premium
from providers import ApiError, SENSITIVE

# The browser selects a route, never a prompt, service URL or provider.
ROUTES = {
    'pick': ('时令选品', ['品种 特色风味 产区 种植基地 采摘','农科院 品种试种 品质检测','产地 分级 实测 糖酸 口感']),
    'rank': ('品种榜与客群', ['品种 盲评 产区 评测方法 到货 样本','消费者 偏好 调研 问卷 样本量','栽培 最佳赏味 产地 品质']),
    'atlas': ('产区地图', ['乡镇 村 种植基地 产地定位 WGS84','土壤 光照 温差 风味 产地','同品种 乡镇 栽培 品质实测']),
    'market': ('批发行情', ['批发市场 规格 等级 批发价 元/公斤','产地 每日报价 分级 批发均价','批发价格监测 交易市场 走势图']),
    'season': ('全年赏味', ['栽培方式 采收期 供应期 月份','当年 露地 设施 成熟度 最佳食用期 鲜食','产区 上市时间 分月 赏味期']),
    'schedule': ('上下架与返场', ['本季 开采 采收 供应期','产地 上市 结束 尾批 供应','产区 供货时间 返季']),
    'mix': ('商品组合', ['供应期 产地 规格 到货价','包装 运输 温区 冷链 到货','分月 产地 最佳赏味']),
}
SIGNALS = {
    'pick':'品种|产地|种植|农场|生产|基地|直采|试种|品质|品鉴|地理标志|分级',
    'rank':'样本|偏好|问卷|品鉴|盲评|到货|评测|受访|消费者',
    'atlas':'乡|镇|村|区县|基地|土壤|温差|光照|水源|海拔|WGS',
    'market':'批发|均价|每公斤|报价|元/公斤|元/斤|成交价',
    'season':'采收|上市|供应|采摘|赏味|成熟|鲜食|食用期|供货',
    'mix':'冷藏|到货价|温区|运输|配送|包装|冷链',
}
PLAN = """为买手的指定板块补充两条精准、互不重复的中文网页检索词，返回 {"queries":["..."]}。
紧扣指定食材、产地、年份和板块，优先能核对指标与样本的原文。给出的目录品种和月份只是待核条件。全年赏味需覆盖不同栽培方式，客群调研按城市拆分。不可编造名称、网址或搜索操作符。"""
PICK = """按指定板块选择最相关的原始网页，覆盖不同来源和检索方向，返回 {"ids":[1,2]}。可弃选。
优先有公开日期的政府、科研机构、批发市场行情、评测数据和调研原文。行情、舆情、客群和日历资料无需出现果园名，勿把广告当成实测。"""
CITE = """
同时独立返回 citations 数组，每项 {"id":文档编号,"paragraph":正文段号}。选择直接涉及本次食材与指定板块的原段，每文最多4段。按需选择月份、产地、价格、评价、样本、口感或冷链。有用的非水果资料、价格报表、调查或没有准入果园的文章也可选，rows 可以为空。不得改写引文，不生成数字或补齐缺项。"""
PUBLIC = re.compile(r"[\w\u3400-\u9fff·.（）() 、/℃°%+'’—－∶～×®「」-]{1,80}")
MODES = {'综合匹配','口味优先','禀赋优先','到货优先'}
GLOBAL_TERMS = [
    '全国当季精品水果 果园 试种 采摘 风味',
    '时令蔬菜 食用菌 特色品种 产地 采收',
    '水产海鲜 产区 品质 规格 开捕',
    '肉禽蛋 地标 农产品 品质 养殖基地',
    '粮油杂豆 坚果干果 产区 品种 品质',
    '乳品豆品 特色产地 品质 检测',
    '茶饮 滋补食材 产区 特色品种 品质',
    '调味品 地方风物 地理标志 传统工艺',
    '精品水果 果园 产地 分级 糖度 品质评比 获奖',
]
GROUPS = [('水果',),('蔬菜','食用菌'),('水产海鲜',),('肉禽蛋',),('粮油杂豆','坚果干果'),
          ('乳品豆品',),('茶饮','滋补食材'),('调味品','地方风物'),('水果',)]

def global_choices():
    return [[r['path'][2] for r in evidence.DIRECTORY if r['path'][0] in cats and
             not premium.excluded(r['path'][2])] for cats in GROUPS]


def clean_term(value):
    if not isinstance(value,str) or not PUBLIC.fullmatch(value) or SENSITIVE.search(value) or re.search(r'https?|www\.|sk-',value,re.I):
        raise ApiError('请只填写公开食材、产地或品种名称，勿含链接、联系方式或密钥。')
    if premium.excluded(value):
        raise ApiError('所选品种或货型已排除。')
    return value.strip()


def unique(words):
    return list(dict.fromkeys(w for w in words if w))


def infer_route(spec):
    need = spec.get('need',[])
    if not isinstance(need,list) or not all(isinstance(x,str) for x in need):
        raise ApiError('检索目标无效。')
    if spec.get('section'):
        return spec['section']
    if any('报价' in x for x in need):
        return 'market'
    if spec.get('productId') or len(spec.get('path',[]))==4:
        return 'atlas'
    if spec.get('tags'):
        return 'rank'
    if str(spec.get('asOf',''))[:7]!=f"{spec.get('year')}-{spec.get('month'):02d}":
        return 'season'
    return 'pick'


class Focus:
    def __init__(self, spec, products, today):
        if not isinstance(spec,dict) or spec.get('schema')!='xunxian-request-1':
            raise ApiError('无法识别当前检索条件。')
        path = spec.get('path',[])
        tags = spec.get('tags',[])
        market = spec.get('market','江浙沪')
        year, month = spec.get('year'),spec.get('month')
        if (not isinstance(path,list) or len(path)>4 or not isinstance(tags,list) or len(tags)>len(evidence.TAGS)
            or not isinstance(spec.get('mode',''),str) or not isinstance(spec.get('section',''),str)
            or not all(isinstance(t,str) and t in evidence.TAGS for t in tags) or market not in evidence.TERMS['markets']
            or spec.get('mode','综合匹配') not in MODES or not re.fullmatch(r'20\d\d',str(year))
            or type(month)!=int or not 1<=month<=12):
            raise ApiError('目录、日期或客群条件无效。')
        path = [clean_term(v) for v in path]
        key = spec.get('productId')
        target = next((p for p in products if p['id']==key),None)
        if key:
            if not target or target['selection']['path']!=path[:3] or (path[3:] and path[3]!=target['selection']['cultivar']):
                raise ApiError('该商品已过期或与目录不符，请刷新工作台。')
        self.route = infer_route(spec)
        self.market_product = target['name'] if (target and self.route=='market' and spec.get('marketRefresh') is True) else ''
        if self.route not in ROUTES:
            raise ApiError('没有对应的检索板块。')
        self.label, self.terms = ROUTES[self.route]
        query = clean_term(spec['query']) if spec.get('query') else ''
        self.global_search = self.route=='pick' and not path and query in ('','全部食材') and not key
        if self.global_search:
            self.label,self.terms='全局检索',GLOBAL_TERMS
            query='全部食材'
        req = spec.get('requirements',{})
        if not isinstance(req,dict):
            raise ApiError('选品条件无效。')
        # Keep budget, internal dates, thresholds and all buyer edits on this machine.
        hints = [clean_term(req[k]) for k in ('region','texture') if req.get(k)]
        if any(k in req for k in ('sweet','brix','acid','aroma','juice')):
            hints.append('糖酸 口感 实测')
        if 'cost' in req:
            hints.append('到货价')
        if 'when' in req:
            hints.append('供应期')
        self.owner = target['owner'] if target else ''
        area = target['selection']['area'] if target else {}
        place = [area.get(k,'') for k in ['county','town','village']]
        goods = path[2] if len(path)>2 else ''
        self.catalogue = next((r for r in evidence.DIRECTORY if r['path']==path[:3]),{})
        self.names = unique([goods,*self.catalogue.get('aliases',[]),*self.catalogue.get('cultivars',[])])
        if 0<len(path)<3:
            self.names = unique([*path[-1:],*(r['path'][2] for r in evidence.DIRECTORY if r['path'][:len(path)]==path)])
        self.anchors = unique([*path[3:],goods,query]) or path[-1:] or ['时令鲜果']
        self.summary = ' '.join(unique([*self.anchors,*place,self.owner,*hints]))
        self.county_query = ' '.join(unique([*self.anchors,area.get('county',''),*hints]))
        self.audience = ' '.join([market,*tags]) if tags or self.route=='rank' else ''
        self.public = dict(板块=self.label,查找=self.summary,目录=path,年份=str(year),关注月=month,
                           客群=self.audience,检索方向=self.terms)
        if self.catalogue and not path[3:]:
            self.public['待核品种'] = [v for v in self.catalogue.get('cultivars',[]) if not premium.excluded(v)][:5]
            self.public['商品别名'] = [v for v in self.catalogue.get('aliases',[]) if len(v)>1]
        self.task = ' · '.join(filter(None,[self.label,self.summary,f'{year}年{month}月',self.audience]))[:240]
        self.scope = dict(section=self.route,path=path,query=query,market=market,tags=unique(tags),hints=hints,
                          mode=spec.get('mode','综合匹配'),
                          month=month,year=str(year),productId=key or '')
        self.today = today
        self.citations = []
        self.is_fruit = not path or path[0]=='水果'
        self.signals = re.compile(SIGNALS.get(self.route,SIGNALS['season']))

    def plan(self,api):
        api.guard(json.dumps(self.public,ensure_ascii=False))
        if self.global_search:
            choices=global_choices()
            plan=api.ask('按检索方向原顺序为9组各选择一个当季品项，仅可从同序号的候选列表中原样选取，可留空字符串。JSON {"terms":["..."]}。',dict(self.public,候选=choices))
            words=plan.get('terms')
            out=[]
            for i,term in enumerate(self.terms):
                extra=words[i] if isinstance(words,list) and i<len(words) else ''
                if extra not in choices[i]:
                    extra=''
                days=30 if i in (0,8) else 365
                out.append((term+' '+extra).strip()+' after:'+str(self.today-timedelta(days=days)))
            return out
        result = api.ask(PLAN,self.public)
        extra = result.get('queries')
        words = []
        for i,term in enumerate(self.terms):
            audience = self.audience if '消费者' in term else ''
            period = str(self.scope['year'])+'年' if self.route in ('season','schedule') else ''
            if not i and self.route in ('pick','rank','schedule'):
                period+=str(self.scope['month'])+'月'
            # Widen one query to the county. Useful regional evidence stays in the source
            # list unless Python can independently tie it to this owner and product.
            subject=self.summary
            if self.owner and i==1:
                subject=self.county_query
            words.append(' '.join(filter(None,[subject,audience,period,term])))
        if self.audience and self.route!='rank':
            words.append(f'{self.anchors[0]} {self.audience} 偏好 问卷 样本')
        if isinstance(extra,list):
            for q in extra:
                if isinstance(q,str) and PUBLIC.fullmatch(q) and not premium.excluded(q) and not SENSITIVE.search(q) and self.relevant(q):
                    words.append(q.strip())
        start = self.today-timedelta(days=30 if self.route=='market' else 365)
        return [q+' after:'+str(start) for q in unique(words)[:5]]

    def relevant(self, text):
        if self.market_product:
            return self.market_product in text
        if self.global_search:
            return True
        if not self.scope['path'] and self.scope['query'] in ('','时令鲜果','水果','鲜果'):
            return True
        if self.scope['path']==['水果'] and self.scope['query'] in ('','水果'):
            return True
        tokens = self.scope['path'][3:] or self.names or self.anchors
        return any(s in text and (len(s)>=2 or s in self.anchors) for s in tokens)

    def record(self, docs, pages, citations):
        for ref in citations:
            i,n = ref.get('id'),ref.get('paragraph')
            if type(i)!=int or type(n)!=int or n not in pages.get(i,{}):
                continue
            doc, text = docs[i-1],pages[i][n]
            if self.market_product:
                try: age=(self.today-date.fromisoformat(doc.get('published',''))).days
                except (ValueError,TypeError):continue
                if not 0<=age<=30 or self.market_product not in text:continue
            if (doc['status']!='已读正文' or not doc.get('dateOk') or not doc.get('titleOk')
                or premium.excluded(text) or SENSITIVE.search(text) or SENSITIVE.search(doc['url']+doc['title'])
                or not self.relevant(text+' '+doc['title']) or len(text)>650):
                continue
            role = self.route if not self.global_search and self.signals.search(text) else None
            role = role or next((k for k in ('market','rank','season','mix','atlas','pick') if re.search(SIGNALS[k],text)),None)
            if not role:
                continue
            entry = dict(doc=i, paragraph=n, text=text, role=ROUTES[role][0])
            if entry not in self.citations and sum(c['doc']==i for c in self.citations)<4:
                self.citations.append(entry)


def references(report,today):
    """Reconstruct links from the host's numbered documents, never from model output."""
    import explore
    for ref in report.get('citations',[]):
        doc = report['docs'][ref['doc']-1]
        if (doc['status']!='已读正文' or not doc.get('dateOk') or not doc.get('titleOk')
            or not explore.url_ok(doc['url']) or not 0<=(today-date.fromisoformat(doc['published'])).days<=365):
            continue
        yield dict(title=doc['title'],date=doc['published'],url=doc['url'],text=ref['text'],
                   paragraph=ref['paragraph'],role=ref['role'],trusted=premium.reliable(doc),
                   source=urlsplit(doc['url']).hostname)


def attach(products, reports, today):
    summaries = []
    for report in reports:
        scope = report['scope']
        if report.get('catalogue'):
            c=report['catalogue']
            visible=c.get('discoveries') or c['products']
            sources=[dict(v,productIds=[p['id']],goods=p['name'],trusted=False) for p in visible for v in p['evidence']]
            summaries.append(dict(scope=scope,date=report['generated'],read=c['counts']['pagesWithText'],
                        accepted=len(report['products']),updated=len(visible),sources=sources,
                        updatedIds=[p['id'] for p in visible],discovery=c.get('discovery'),incomplete=any(t['error'] for t in c['terms']),
                        pages=c['pages'],terms=c['terms'],usage=c['usage'],catalogue=True,
                        screening=report['screening'],checked=report['stats']['read'],balance=c.get('balanceChangeCNY')))
            continue
        candidates = [p for p in products if (not scope['productId'] or p['id']==scope['productId'])
                      and (p['selection']['path']+[p['selection']['cultivar']])[:len(scope['path'])]==scope['path']]
        seen, updated = [], set()
        for ev in references(report,today):
            matched = []
            if ev['trusted'] and scope['year']==str(today.year):
                owners = [p for p in products if evidence.belongs(p,ev['text'])]
                if len(owners)==1 and not owners[0].get('lead') and owners[0] in candidates and evidence.apply(owners[0],ev,scope,today):
                    matched.append(owners[0]['id'])
                    updated.update(matched)
            seen.append(dict(ev, productIds=matched))
        summaries.append(dict(scope=scope,date=report['generated'],read=report['stats']['read'],
                              accepted=len(report['products']),updated=len(updated),sources=seen,updatedIds=sorted(updated),
                              incomplete=bool(report['errors'] or any(q.get('error') for q in report['queries']))))
    if summaries and not summaries[-1].get('catalogue'):
        import explore
        latest=reports[-1]
        summary=summaries[-1]
        summary['pages']=[dict(id=d['id'],title=d['title'],url=d['url'],date=d.get('published',''),
                        site=d.get('site',''),status=d['status'],error=d.get('error',''),
                        reasons=unique([r['reason'] for r in latest['rejected'] if r['id']==d['id']]),
                        dateOk=bool(d.get('dateOk')),titleOk=bool(d.get('titleOk')))
                        for d in latest['docs'] if explore.url_ok(d['url']) and not SENSITIVE.search(d['url']+d['title'])]
        summary['terms']=[dict(query=q['query'],hits=q['hits'],error=q['error']) for q in latest['queries']
                          if not SENSITIVE.search(q['query'])]
        if all(c.get('provider')=='deepseek' for c in latest['calls']) and latest['model']=='deepseek-flash':
            from usage import estimate
            from datetime import datetime
            dt=datetime.fromisoformat(latest['generated'])
            summary['usage']=estimate(latest['calls'],dt.weekday()<5 and (9<=dt.hour<12 or 14<=dt.hour<18))
    return summaries
