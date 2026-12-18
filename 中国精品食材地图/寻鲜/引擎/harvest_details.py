"""Re-read evidence by cultivar, keeping each claim, document and scope together."""
from collections import Counter, defaultdict
import re
from harvest import D, stamp, SENSITIVE
from harvest_bind import source, INDEX
from layer_project import period, bound
from layer_evidence import PROVINCES, TIMING, JUNK

# Short extracts, never synthetic scores, actual offers or confirmed supply dates.
RULES = {
    'taste':r'清甜|甘甜|香甜|酸甜|酸中带甜|甜中带酸|甜酸|爽甜|脆甜|甜脆|清脆|酥脆|脆嫩|脆爽|鲜甜|甜美|甜润|纯甜|甜而|味甜|偏[甜酸]|味浓|味酸|香气|果香|蜜香|清香|芳香|浓香|浓郁|奶香|香味|花香|酒香|细腻|细嫩|绵软|软糯|化渣|多汁|汁多|汁水|汁液|松脆|爽口|肉厚|肉脆|肉质[细软硬]|无渣|纤维[少细]|味道[甘甜酸]|有嚼劲|鲜嫩|醇厚|滑嫩|软滑',
    'appearance':r'果皮[为呈薄厚光颜]|果肉[呈为颜金黄白橙红粉紫]|[果粒][形型实][为呈]|皮薄|皮厚|果面[呈为光]|果色[为呈]|着色[好较]|色泽[鲜艳红金黄亮]|无[核籽子]|少[核籽]|小核|核小|脱核|离核|易剥|易[去剥]皮|椭圆形|扁圆形|长圆形|圆锥形|果个[大小]|果实[大小]|肉色[呈为]',
    'spec':r'(?:单[果粒穗]|平均[果粒穗]|果实)[均质重大小量为约].{0,15}?\d|[横纵果]径.{0,10}\d|可食率.{0,9}\d|[果粒]重.{0,8}\d|每[果颗个].{0,8}\d+(?:克|g|公斤)',
    'sugar':r'(?:含糖量|可溶性固形物|糖度|糖酸比|固酸比|可滴定酸|总酸含量|甜度|糖分含量).{0,14}?\d|\d+(?:\.\d+)?\s*(?:°Bx|Brix)',
    'shipping':r'耐(?:贮藏|储藏|存储|储存|贮运|储运|运输|存放|保存)|不易[褐变]|易[褐裂烂]|保鲜期|货架期|冷藏[条件下保可期]|储藏期|贮藏期|不耐[运储贮]|常温[下可]|运输[性能]|储运[性能]|很难储运|耐长途',
    'honor':r'金奖|银奖|特等奖|一等奖|优胜奖|获评|地理标志|名特优新农产品|金牌|品种权证书|新品种证书',
    'breeding':r'杂交育成|选育而成|选育出|从.{1,10}中选出|自然芽变|实生优系|亲本[为是]|母本|父本|选育的|通过.{1,15}审定|首次挂果|首次引种|首次试种|首次上市|首次亮相|成功试种',
    'maturity':r'特早熟|极早熟|早熟品种|中早熟|中熟品种|晚熟品种|中晚熟|特晚熟|极晚熟|国庆.{0,10}采摘|[春秋夏冬]季[采上成]|[一二三四五六七八九十\d]月.{0,8}(?:采摘|成熟|上市|采收)',
}
MATCH = {k:re.compile(v,re.I) for k,v in RULES.items()}
CORE = ('taste','appearance','sugar','spec','season','shipping','origin','maturity')
TITLES = dict(taste='口感与香气',appearance='外观与果肉',spec='规格',sugar='糖酸指标',shipping='储运',origin='产地',
              season='采收与上市',maturity='熟期描述',honor='荣誉与认证',breeding='选育与试种',comparison='同文比较',
              organisation='相关单位',event='动态',variety='名称',context='相关报道',harvestNote='采收特点',production='基地与规模',cultivation='栽培特点')
TITLES.update(registered='登记品种与原料',traits='产品特征',regionalRef='关联产区')
BAD = re.compile(r'广播剧|电视剧|剧情|故事改编|更多阅读|相关阅读|相关推荐|参考文献|^\s*\[\d+\]|免责声明|〔已隐去〕|联系我们|下单链接|防治方法|购买链接|直播间|养生|抗癌|降血糖|治疗|预防疾病|包邮|一件代发|招代理|点击进入|功效|清热|止咳|上火|美容养颜')
DATE = re.compile(r'(?<!\d)(?:1[0-2]|[1-9]|十[一二]?|[一二三四五六七八九])(?:月(?:份|上中旬|中下旬|中上旬|上旬|中旬|下旬|初|底|末)?(?!(?:\d|[一二三四五六七八九十]+日))|(?=[至到—~～\-]))(?:\s*[至到—~～\-]\s*(?:次年|翌年|来年)?(?:1[0-2]|[1-9]|十[一二]?|[一二三四五六七八九])月(?:份|上中旬|中下旬|中上旬|上旬|中旬|下旬|初|底|末)?)?')
PROV = re.compile('|'.join(PROVINCES))
ADDRESS = re.compile(r'(?:产自|原产于|主产于|主产地(?:为|是|在|[:：])|产于|产地[为是：:]|盛产于|种植于)((?:'+'|'.join(PROVINCES)+r')(?:省|市|自治区)?(?:[\u3400-\u9fff]{1,6}?[州市县区旗镇乡村]){0,4})')
SPLIT = re.compile(r'(?<=[。！？；;])|(?=【(?:目的|方法|结果|结论)】)')
ATTR = re.compile(r'[，,：:；;。！？」]|(?: - )|\.(?!\d)')
def useful(text):
    return text and not (JUNK.search(text) or SENSITIVE.search(text) or BAD.search(text))

def clean_line(text):
    return re.sub(r'[ \t]+',' ',text.replace('**','')).strip(' \t*#|')

def when(text,name):
    if re.search(r'播种|花期|开花|授粉|定植|施肥|发芽|育苗|栽种|发布日期|展会|举办|观摩会|推广会|新闻|始于|截至|预计|试验|去年|明年|今年|[0-9]{4}年|较.{1,10}早|比.{1,10}晚|报道|价格|市场调查',text):return ''
    times=list(DATE.finditer(text))
    if len(times)!=1 or not period(times[0][0]):return ''
    t=times[0]
    if not TIMING.search(text[max(0,t.start()-10):t.end()+10]):return ''
    if not bound(text,name,t[0],timed=True):return ''
    return t[0]

def details(text,name):
    """Extract only short, literal spans. Keep the enclosing evidence available."""
    if not useful(text) or len(text)>275 or '|' in text:return {}
    rest=text.replace(name,'')
    if re.search(r'分别|前者|后者|对照|相较|优于|高于|低于|大于|小于|相比|不及|与.{0,8}相似|另一种|亲本为|不同品种|等品种|这[两三几]种|各品种|除.{0,22}外|所属品种|属于.{0,10}品种|个.{0,6}品种|进行了研究|作为对比|生物学特性研究|品种之一的|例如|比.{0,12}更',rest):return {}
    if name in text and re.search(r'(大于|小于|晚于|早于|类似|好于|母本|父本|对照|授粉|超过|相比于|比|较)[“‘]?'+re.escape(name),text):return {}
    facts={}
    date=when(text,name)
    if date:facts['season']=date
    origin=ADDRESS.search(text)
    if origin and bound(text,name,origin[1]) and not re.search('学院|协会|选育|研究|市场|展会|原产地保护|育种',text) and not re.search('和|与|及|或|等|主要|栽培|种植|当地|全省|该县|其中|以及|特产|为主',origin[1]):
        facts['origin']=origin[1]
    spans=[x.strip(' ，,。：:；;-') for x in ATTR.split(text)]
    for key,matcher in MATCH.items():
        if key=='maturity' and date:continue
        for j,bit in enumerate(spans):
            test=bit.replace(name,'')
            if not matcher.search(test) or not 2<=len(bit)<=64:continue
            if key=='sugar' and re.search(r'高出|提高|超出|下降|提升|增加|降低|高达\d+月',test):continue
            if key=='spec' and '每株' in bit:continue
            if key=='maturity' and re.search(r'花期|上市公司|年\d+月|考察|播种|推广|研讨|市场|展销|报道|签约|举行',bit):continue
            if key=='honor' and re.search(r'符合|条件|留意|争取|申报|申请|文件号',bit):continue
            if key in ('honor','breeding') and name in text and name not in bit and text.find(bit)<text.find(name):continue
            if bit.endswith(('~','-','—','（','的','[','于')):continue
            if key in ('sugar','spec') and not re.search(r'\d(?:\s*(?:%|％|°|度|克|g|千克|公斤|斤|kg|毫米|厘米|cm|mm|比))',test,re.I):continue
            if re.search(r'是否|预计|不及|不如|例如|要选|如何|越.{0,5}越|建议|应当|应选|选购|等级标准|价格|(?:元|块)/|每斤|下单|糖尿病',bit):continue
            value=bit
            if key in ('taste','appearance'):
                for extra in spans[j+1:j+3]:
                    if not matcher.search(extra) or len(value)+len(extra)>42:break
                    trial=text[text.find(bit):text.find(extra,text.find(bit)+len(bit))+len(extra)]
                    if len(trial)>48 or extra not in trial:break
                    value=trial
            if key not in facts or len(facts[key])<min(18,len(value)):
                facts[key]=value
    return facts

def product_table(doc):
    """One product card per form. Never copy group-level data to a list of cultivars."""
    rows={}
    for k,line in enumerate(doc['text'].splitlines(),1):
        cells=[v.strip() for v in line.strip().strip('|').split('|')]
        if len(cells)<2 or len(cells)%2:continue
        for label,v in zip(cells[::2],cells[1::2]):
            if label in ('产品名称','品种名称','收获时间','主要产地','产品外在特征','生产经营单位') and useful(v):
                if label in rows and label!='生产经营单位' and rows[label][1]!=v:return
                rows.setdefault(label,(k,v))
    if not {'产品名称','主要产地','品种名称','产品外在特征'}<=rows.keys():return
    # The measurements on a local product form describe that product only.
    for key in ('产品名称',):
        line,subject=rows[key]
        if re.search(r'、|等|,|，|及|/|和|；',subject):continue
        for label,(k,v) in rows.items():
            if label in ('产品名称','品种名称'):continue
            if label=='主要产地': f={'origin':re.split(r'[、，。；]',v)[0][:32]}
            elif label=='收获时间': f={'season':v} if period(v) and len(v)<=24 else {}
            elif label=='生产经营单位':f={'organisation':label+' · '+v} if len(v)<=45 else {}
            else:
                f={}
                for t in SPLIT.split(v):f.update(details(t,subject))
            if f:yield subject,k,key+' | '+subject+'　'+label+' | '+v[:380],f

def doc_source(h):
    for j in h.prior_docs():yield j
    for key in ('plan','follow','detailPlan'):
        for item in h.v.read(key) or []:
            row=h.v.read('q'+stamp(item))
            if row:yield row

def add_fact(p,k,v,ev,rank):
    if not v or not useful(v) or (k!='organisation' and v not in ev['text']):return
    layers=p['layers']
    before=layers.get(k)
    if before and (before['value'].removeprefix('时令 · ')==v or before.get('rank',6 if k in ('origin','season','organisation') else 1)>=rank):return
    fp=ev['url'],ev['text']
    idx=next((j for j,e in enumerate(p['evidence']) if (e['url'],e['text'])==fp),None)
    if idx is None:
        idx=len(p['evidence']);p['evidence'].append(ev)
    layers[k]=dict(index=idx,value='时令 · '+v if k=='season' else v,rank=rank)

def sync(p):
    layers=p['layers'];m=p['lead']
    def field(k):return layers.get(k,{}).get('value','')
    if m.get('ambiguous'):
        for key in (*CORE,'production','harvestNote','breeding','honor','cultivation'):layers.pop(key,None)
        p.update(origin='',province='',referenceMonths=[],stage='归属待核')
        p['selection']['area']={}
    if field('origin'):
        p['origin']=field('origin')
        province=PROV.match(p['origin'])
        p['province']=province[0] if province else ''
        p['selection']['area']['province']=p['province']
    if field('season'):
        p['referenceMonths']=period(field('season'))
        layers.pop('maturity',None)
    # The tasting form is reserved for the buyer's own sample.
    if not p['quality'].get('batch'):p['quality']['textures']=[]
    core=sum(bool(field(k)) for k in CORE)
    m['dimensions']=core
    m['count']=len({e['url'] for e in p['evidence']})
    if m['stage']=='名称待核' and core:
        m['stage']=p['stage']='产地线索' if p['origin'] else '时令线索' if field('season') else '风味线索' if field('taste') else '性状线索'
    # Keep honor, award, exhibitors and mixed research separate from concrete product traits.
    m.setdefault('initialValue',m['value'])
    m['value']=m['initialValue']+10*core+int('comparison' in layers)*2
    for k,v in layers.items():
        if k not in ('variety','event') and v['index']>=len(p['evidence']):raise ValueError(k)

def summarize(c,scope=None):
    pp=c['discoveries']
    for p in pp:
        if scope is None or p['id'] in scope:sync(p)
    pp.sort(key=lambda p:(p['lead']['value'],p['lead']['date'],p['lead']['count']),reverse=True)
    counts=Counter(k for p in pp for k in p['layers'])
    c['discovery'].update(details=sum(bool(p['lead']['dimensions']) for p in pp),
              rich=sum(p['lead']['dimensions']>=3 for p in pp),fields=dict(counts),
              quotes=sum(len(p['evidence']) for p in pp),regions=counts['origin'],dates=counts['season'],
              toCheck=sum(p['stage']=='名称待核' for p in pp))
    return counts


def headings(t,name):
    return re.sub(r'^[0-9一二三四五六七八九十]+[.、)）:\s]+','',t).strip(' *#-。:：《》“”‘’')==name

def is_comparison(t):
    return not re.search('【方法】|【目的】|进行比较|比较分析|探究|旨在',t) and re.search(r'【结论】|高于|低于|相比|最为|对比|更甜|强于',t) and re.search(r'口感|香气|甜度|单果|果重|果实硬度|可溶性固形物|果皮|果肉|酸甜',t)

def read_page(doc,targets,pattern,scope=None):
    def matches(t):
        return list(dict.fromkeys(m[0] for m in pattern.finditer(t)))
    def put(label,k,t,f,base=2,role='单品资料'):
        p=targets.get(label)
        if not p or scope is not None and p['id'] not in scope:return
        ev=source(doc,k,t,role)
        bonus=int(bool(re.search(r'\.(?:gov|edu)\.cn/|agriir.cn/|caas.cn/',doc['url'])))
        for key,v in f.items():
            rank=base+bonus+int(len(v)>=8)+int(14<=len(v)<=42)
            if doc['kind']=='搜索摘要':rank-=1
            add_fact(p,key,v,ev,rank)
    for subject,k,t,f in product_table(doc):
        if subject in targets:put(subject,k,t,f,9,'产品信息表')
    previous=None
    for k,line in enumerate(doc['text'].splitlines(),1):
        text=clean_line(line)
        if not text:continue
        last=previous;previous=None
        if not useful(text) or len(text)>3600:continue
        all_names=matches(text)
        if len(all_names)==1 and headings(text,all_names[0]):
            previous=(all_names[0],k,text)
            continue
        if not all_names and last and len(text)<=260 and re.match(r'^(?:果[肉实形皮面]|口感|风味|单果|品种特点|成熟期|特征特性|特点|[该此]品种|外观|肉质)',text):
            n,ln,heading=last
            if not re.search(r'、.{1,7}(?:品种|梨|桃|瓜|李)|[“‘]|[|]',text):
                t=heading+'　'+text
                for s in SPLIT.split(text):
                    f=details(s,n)
                    if f and 'origin' not in f:put(n,ln,t,f,1,'品种标题及紧邻描述')
        if not all_names:continue
        if '【结论】' in text and '【目的】' in text:
            end='【结论】'+text.split('【结论】',1)[1].split('。')[0]
            if len(end)<230 and is_comparison(end):
                for n in all_names:
                    p=targets.get(n)
                    if n in matches(end):put(n,k,end,{'comparison':end},6,'研究对比')
                    elif p and p['stage']=='区域商品' and n in text.split('【方法】')[0]:
                        part=text[text.find('【目的】'):].split('。')[0]
                        if len(part)<160:put(n,k,part+'。…'+end,{'comparison':end},6,'研究对比')
        for sentence in SPLIT.split(text):
            sentence=sentence.strip()
            if len(sentence)>320 or not useful(sentence):continue
            hits=matches(sentence)
            if not hits:continue
            if len(hits)>1:
                if len(hits)<=3 and len(sentence)<145 and is_comparison(sentence):
                    for n in hits:put(n,k,sentence,{'comparison':sentence},1,'同文比较')
                # Independent clauses need their own subject, time and predicate.
                if not re.search(r'分别|对应|相比|高于|低于|【方法】|【结果】|【结论】|与其|不同品种',sentence):
                    for part in re.split(r'[，,、]',sentence):
                        items=matches(part)
                        if len(items)!=1:continue
                        subject=items[0]
                        if not re.match(r'^\s*[“‘]?'+re.escape(subject),part):continue
                        f=details(part,subject)
                        if f and re.search('果肉|果皮|口感|味道|果形|甜度|糖度|单果|酸甜|清甜|口味|香味|多汁',part):
                            put(subject,k,sentence,{key:v for key,v in f.items() if key in ('taste','spec','sugar','appearance')},1,'同句分项描述')
                continue
            n=hits[0]
            p=targets.get(n)
            if not p:continue
            # Keep species boundaries, e.g. two unrelated "妃子笑" cultivars.
            remaining=sentence.replace(n,'')
            if re.search(r'(?:其他|另一个|别的)品种|等(?:多|[一二三四五六七八九十\d]+)?个?品种|[“‘][^“”‘’]{2,12}[”’]',remaining):continue
            if re.search(r'^[\w-]+$',n,re.ASCII) and not re.search(r'(?<![A-Za-z0-9])'+re.escape(n)+r'(?![A-Za-z0-9])',sentence):continue
            if len(n)<=2 and not n.endswith(p['goods']) and n not in doc['title'] and doc['url'] not in {e['url'] for e in p['evidence']} and n+p['goods'] not in sentence and not re.search('[“‘]'+re.escape(n)+'[”’]',sentence):continue
            if re.search(r'、\s*[“‘]?'+re.escape(n)+r'|'+re.escape(n)+r'[”’]?\s*、|等[多各]种|(?:其他|多种|不少)品种',sentence):continue
            f=details(sentence,n)
            if f:put(n,k,sentence,f)
        # Short explicit anaphora in the same paragraph, no anonymous jumps across lines.
        if len(all_names)==1 and len(text)<310 and '|' not in text:
            n=all_names[0]
            parts=SPLIT.split(text)
            for a,b in zip(parts,parts[1:]):
                if n in a and n not in b and re.match(r'^(?:这种[梨桃果瓜]|该品种|其果[肉皮实]|它的果|果肉[色细呈]|单果重)',b):
                    f=details(b,n)
                    if f:put(n,k,a+b,f,1,'同段品种描述')

def enrich(c,entries,scope=None):
    by_goods=defaultdict(dict)
    by_url=defaultdict(set)
    for p in c['discoveries']:
        i=INDEX[p['goods']]
        by_goods[i][p['name']]=p
        if scope is None or p['id'] in scope:
            for ev in p['evidence']:by_url[ev['url']].add(i)
    patterns={i:re.compile('|'.join(re.escape(n) for n in sorted(m,key=len,reverse=True))) for i,m in by_goods.items()}
    seen=set()
    for j in entries:
        if not j:continue
        for d in j['docs']:
            for i in set(j['ids'])|by_url.get(d['url'],set()):
                if i not in patterns:continue
                fingerprint=(i,d['url'],stamp(d['text']))
                if fingerprint in seen:continue
                seen.add(fingerprint)
                read_page(d,by_goods[i],patterns[i],scope)
    return summarize(c,scope)

