"""Diversify retrieval, then collect attributable fruit evidence from original paragraphs."""
from collections import defaultdict, deque
import re

# A discovery clue is not an admission rule. Each query keeps its own crop and location.
ROUTES=(
    ('科研试种','农科院 新品种 试种 基地',365,r'农科院|选育|育成|试种|试栽|新品种|自主品种|种质|新品系|引种'),
    ('田间风味','果园 采摘 口感 香气',21,r'果肉|试吃|口感|化渣|风味|香气|脆甜|甜酸|酸甜|尝鲜|头茬'),
    ('种植工艺','果园 限产 树上成熟',30,r'留树|树熟|树上成熟|疏果|疏花|限产|控产|控水|单株|老树|古树|完熟|避雨栽培|蜜蜂授粉'),
    ('检测分选','基地 糖度 分选 果径',21,r'糖酸|糖度|可溶性固形物|单果重|检测|分级|分选|果径|特级果'),
    ('产区与渠道','特色品种 产地 直采 基地',45,r'特质农品|名特优新|地理标志|直采|供港|出口基地|熊猫指南|采购基地|老品种|地方品种|山姆|盒马|保护品种|特产名录'),
    ('品质评比','果园 品质评比 金奖',30,r'评委|评比|果王|金奖|评审|品鉴|评选|冠军|一等奖|获奖|果品大赛|脐橙王|草莓王')
)
PATTERNS=[re.compile(x[3]) for x in ROUTES]

def lanes(text):
    return [i for i,p in enumerate(PATTERNS) if p.search(text)]

def route_for(text):
    found=lanes(text)
    return ROUTES[found[0]][0] if found else '产地报道'

def diversify(values,group):
    """Take the best item in each lane before taking another in the same lane."""
    queue=defaultdict(deque)
    for v in values:
        queue[group(v)].append(v)
    while queue:
        for k in list(queue):
            yield queue[k].popleft()
            if not queue[k]:
                del queue[k]

def plan_terms(terms,excluded,limit=5):
    # Retain a model's useful wording. Repeated types get another search angle,
    # never a guessed variety, orchard, region or domain.
    picked=[]
    used=set()
    for term in terms:
        if excluded(term):
            continue
        options=lanes(term)
        unused=next((k for k in options if k not in used),None)
        if unused is None:
            # A single weak plan is still constrained, without multiplying API calls.
            order=(1,0,2,4,3,5) if len(terms)==1 else (0,1,2,4,3,5)
            k=next((i for i in order if i not in used),None)
            if k is None:
                break
            tokens=[w for w in term.split() if not any(p.fullmatch(w) for p in PATTERNS)
                    and w not in ('高端','高品质','精品','优质','获奖果园','评比获奖','分级标准')]
            if not any(not w.startswith('site:') for w in tokens):
                continue
            term=' '.join(dict.fromkeys(tokens+ROUTES[k][1].split()))
        else:
            k=unused
        if not excluded(term) and term not in (q for q,_ in picked):
            used.add(k)
            picked.append((term,ROUTES[k][2]))
        if len(picked)==limit:
            break
    return picked

OWNER=re.compile(r'家庭农场|果业公司|有限公司|种植基地|专业合作社|采摘园|草莓园|果园|庄园|农场')
DISPUTE=re.compile(r'其他(?:品种|基地|果园)|隔壁|另一(?:处|个|家|种|片)|别家|邻村|附近的|对照组|全(?:市|村|县|区|镇)|曾经|去年|往年同期|上季|预计|计划|尚未|暂未|未达到|还未|还没成熟|有望|可能达到|不是|并非|并不|不够|不甜|口感差|不合格|仅供参考|即将')
STOP=re.compile(r'售罄|已售完|已卖完|订完|售空|采摘结束|全订出|停止采摘|停止供货|已下市|预订一空')
TASTING=re.compile(r'咬一口|尝一[口尝]|试吃|品尝|入口即|摘下.{0,10}尝|切开|剥开|尝了|放入口中')
DIMENSIONS=[
 re.compile(r'酸甜|甜酸|微酸|甜中带酸|甜度协调|甜而不腻|酸度|糖酸'),
 re.compile(r'化渣|无渣|软糯|爽脆|酥脆|细腻|脆嫩|脆甜|绵密|肉质.{0,3}脆|果肉.{0,3}软'),
 re.compile(r'多汁|汁水.{0,3}(?:充盈|丰|足)|爆汁|汁液.{0,3}(?:丰|足)'),
 re.compile(r'香气|清香|浓香|果香|花香|奶香|蜜香|(?:哈密瓜|桃|荔枝|玫瑰|菠萝|葡萄|蜂蜜|芒果)(?:味|风味|香)')]
PRACTICE=re.compile(r'疏花|疏果|控产|限产|单株留果|一枝一果|一蔓一果|留树保鲜|树上成熟|树熟|完熟采摘|控水|避雨栽培|蜜蜂(?:自然)?授粉|蜂箱.{0,12}授粉|饼肥做底肥|精细套袋')
BREEDER=re.compile(r'(?:农科院|农业科学院|农技推广中心|农[林业]+大学|果树研究所|农业技术推广中心|科研院所).{0,65}(?:育成|选育|培育)')
TRIAL=re.compile('试种|试验阶段|试栽|小面积|首次种植|首次引种|头一回种')
MEASURE=re.compile(r'(?:(?:可溶性固形物|糖度|含糖量|糖酸比)[^\d，。；]{0,9}(\d+(?:\.\d+)?)\s*(?:%|％|°Bx|度|Brix|[：:]\d+))',re.I)
TESTED=re.compile('抽检|检测|实测|测得|测定|测出|折光仪|测糖仪')
DISTINCT=re.compile('渐变粉|粉色|白色果实|白色草莓|红肉|蜜香|花香|玫瑰香|奶香|特殊香气|少渣|无渣|哈密瓜风味|桃香|荔枝味|菠萝味')
CHANNEL=re.compile('直采基地|直供基地|供港基地|入选.{0,13}(?:名特优新|特质农品|熊猫指南)|获地理标志|入驻.{0,5}(?:盒马|山姆)')
ACTIVE=re.compile('成熟|采收|开摘|可以采摘|已开始采摘|正在采摘|采摘上市|现摘现发|抢鲜上市|开园采摘|采摘期|陆续上市|已经上市|迎来丰产期')
QUOTE=re.compile(r'[“‘「"]([\u4e00-\u9fffA-Za-z0-9]{2,12})[”’」"]')

def dimensions(text):
    return sum(bool(d.search(text)) for d in DIMENSIONS)

def variety_from(line,fruit,owner,known=''):
    if known and known in line and not re.search('[、,，]',known):
        return known
    # Never infer a cultivar from a generic product or a model-supplied alias.
    choices=[m[1] for m in QUOTE.finditer(line) if m[1] not in (fruit,owner) and
             (line[m.end():].startswith(fruit) or
              re.search('品种|试种|选育|引种|新种|试验阶段|头一回种',line) or
              line[:m.start()].endswith(owner+'的'))]
    return choices[0] if len(set(choices))==1 else ''

def traces(parts,n,owner,fruit,variety,excluded):
    """Small window after the producer mention. Do not cross to a different operator."""
    if not owner or n not in parts or owner not in parts[n] or not fruit:
        return []
    base=parts[n]
    if excluded(base) or re.search('多个品种|多个.{1,4}品种|多家农场|分别来自',base):
        return []
    if '、' in variety or OWNER.search(re.sub(r'\d+[多余]?亩(?:的)?(?:果园|种植基地)','',base.replace(owner,''))):
        return []
    context=[]
    for j in range(n,n+5):
        if j not in parts:
            break
        line=parts[j]
        rest=line.replace(owner,'')
        if excluded(line) or re.search('隔壁|另一家|别家|邻村|与此同时|其他基地|全县|全镇|其他果园|另一种|其他品种|其他农场',rest):
            break
        # A bare reference to this farm or its manager is a continuation, not a new actor.
        remainder=re.sub(r'^(?:该|这家|本|这片)?(?:果园|农场|基地)(?:负责人)?','',rest.strip('“”" '))
        remainder=re.sub(r'\d+年的(?:草莓园|果园)|农场负责人','',remainder)
        if j!=n and OWNER.search(remainder):
            break
        if j!=n and STOP.search(line):
            return []
        if variety and variety not in line and QUOTE.search(line) and re.search('新品种|种植|种了|品种[“‘「"]|试种|引种',line):
            break
        if j!=n and re.search('不同品种|分别种植|多个品种|外地|另一处',rest):
            break
        context.append((j,line))
    result=[]
    def add(role,num,literal,line):
        if literal and literal in line and len(line)<=600 and not any(e['role']==role for e in result):
            result.append(dict(role=role,paragraph=num,literal=literal,text=line))
    for j,line in context:
        if DISPUTE.search(line.replace('尚未大面积','仍在小面积')) or STOP.search(line):
            continue
        named=owner in line
        continuation=named or bool(re.search(r'^(?:该|本|这家|这里的)?(?:园|基地|农场|果园|合作社|果农)',line))
        if named and (fruit in line or variety and variety in line):
            add('果园原段',j,owner,line)
        if (named or continuation or variety and variety in line) and (m:=ACTIVE.search(line)):
            add('本季采摘',j,m[0],line)
        if variety and variety in line and (m:=TRIAL.search(line)):
            add('试种原文',j,m[0],line)
        if variety and variety in line and (m:=BREEDER.search(line)) and dimensions(line)>=2:
            add('育种与性状',j,variety,line)
        if (named or continuation or variety and variety in line or j<=n+2) and dimensions(line)>=2:
            if m:=TASTING.search(line):
                add('现场试吃',j,m[0],line)
            if (m:=MEASURE.search(line)) and 0<float(m[1])<=100 and TESTED.search(line) and (named or continuation):
                add('实测与口感',j,m[0],line)
        if (named or continuation or j==n+1 or '基地选用' in line) and (m:=PRACTICE.search(line)):
            add('种植细节',j,m[0],line)
        if named and (m:=CHANNEL.search(line)):
            add('渠道记录',j,m[0],line)
    return result


CROP=re.compile(r'草莓|蓝莓|樱桃|苹果|猕猴桃|葡萄|番石榴|火龙果|百香果|柑橘|脐橙|蜜桔|蜜桃|荔枝|杨梅|香梨|甜瓜|西瓜|芒果|菠萝|枇杷|龙眼|番木瓜|柚子')

def cultivar_seeds(parts,doc,excluded):
    """An exact cultivar in a breeder report is a query anchor, never a farm."""
    if doc.get('status')!='已读正文' or not doc.get('dateOk') or not doc.get('titleOk'):
        return []
    seeds=[]
    for n,line in parts.items():
        if (not BREEDER.search(line) or excluded(line) or len(line)>600 or
                not (dimensions(line)>=2 or MEASURE.search(line))):
            continue
        names=QUOTE.findall(line)
        crops=set(CROP.findall(doc['title']+' '+line))
        if len(names)!=1 or len(crops)!=1 or len(names[0])<3 or names[0] in crops:
            continue
        name=names[0]
        if name not in doc['title'] and not re.search(r'[”’」"](?:由|系|是|为)',line):
            continue
        if not re.search(r'品种|选育|育成',line) or re.search('技术|行动|计划|示范|工程|项目|营销|基地|获奖',name):
            continue
        seeds.append(dict(name=name,product=next(iter(crops)),id=doc['id'],paragraph=n,text=line))
    return seeds
