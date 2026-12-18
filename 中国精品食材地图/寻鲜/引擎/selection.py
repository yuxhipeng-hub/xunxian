"""Scope each claim to an article, actor and paragraph. No coordinates or inferred supply."""
import re
import premium
import discovery
from datetime import date
from collections import defaultdict
from sources import check, short_hash, BY_FEED, SUPPORT, clean, norm
from extract import signals, detect_product, TYPES, PRODUCTS, PLACES, reported_area
from locations import check_place, full_county, town_parent

TRAIT=r'可溶性固形物|可滴定酸|果肉|甜酸|酸甜|清甜|风味|香气|香甜|口感|化渣|果形|硬度|浓甜|甜度|汁水|爽脆'
SENSE=r'可溶性固形物|糖酸比|酸甜|甜酸|化渣|清甜|果肉.{0,7}(?:细腻|软糯|爽脆)|甜中带酸|口感纯甜|甘甜|汁水充盈|香甜可口'
HARVEST=r'头茬|首茬|采摘|采收|开摘|抢鲜上市|成熟|上市|丰产期|下树'
EXPOSITION=r'农博会|农展会|农业博览会|展销会|农交会|交易会|交流会|集中展出|展品|展销周|品鉴活动|展会|展览'
BAD=r'全订出|全部订完|全被订|全部售罄|已售罄|已卖完|全部卖完|售完|下市|采摘结束|停止供应|已订完|已结束采摘|全卖光'
NEG=r'预计|上季|上年|尚未|未到|明年|去年|曾经|有望|还未|还没有|暂未|即将|尚无|往年同期'
MORE=('建德粉霞','建德白露','建德红','红颜','章姬','越王','越心','粉霞','脆玉','翠玉','娇美一号','白鹤丽人','冰糖心','卡拉红肉脐橙','石灰脐橙','春红糖橘','芯塘红','金斗香','锦秀冰糖橙','锦红冰糖橙','脆蜜金桔','纽荷尔','红美人','阳光玫瑰','丰香','粤钻1号','粤钻2号')
def clip(p,word,limit=84):
    check(word and word in p,'片段缺少定位词')
    i=p.index(word)
    if len(p)<=limit or (len(p)<=145 and '均荣获' in p):return p
    start=max([v.end() for v in re.finditer('[。！？；]',p[:i])] or [0])
    if i+len(word)-start>limit-15:start=max(0,i-(limit-len(word))//2)
    tail=p[i+len(word):]
    stop=re.search('[。！？；]',tail)
    end=min(len(p),max(i+len(word),start+limit),i+len(word)+stop.end() if stop else len(p))
    if end<len(p) and p[end-1].isdigit():
        while end<len(p) and p[end] in '0123456789.%％':end+=1
    return p[start:end].strip()

def proof(pars,n,word,role):
    p=pars[n-1]
    quote=clip(p,word)
    check(quote in p and word in quote,'证据校验失败')
    return {'role':role,'paragraph':n,'literal':word,'text':quote}

def locate(ps,rx,lo=1,hi=None,ignore=None):
    for n in range(lo,min(len(ps),hi or len(ps))+1):
        for m in re.finditer(rx,ps[n-1]):
            if ignore and re.search(ignore,ps[n-1][max(0,m.start()-13):m.start()]):continue
            return n,m[0]
    return None

def topic(ps,product,kind,rx,note,area='待核',group=''):
    pos=locate(ps,rx)
    if not pos:return None
    n,word=pos
    excerpt=clip(ps[n-1],word)
    tags=[k for k in MORE if any(k in p for p in ps)]
    terms=[]
    for tag in dict.fromkeys([product,area,*tags]):
        g=locate(ps,re.escape(tag))
        if g and tag!='待核':terms.append(dict(term=tag,paragraph=g[0]))
    return dict(product=product,group=group or TYPES.get(product,product),kind=kind,clue=word,excerpt=excerpt,
                paragraph=n,before=not ps[n-1].startswith(excerpt),after=not ps[n-1].endswith(excerpt),
                tags=tags,area=area,province=PLACES.get(area,'待核'),next=note,terms=terms,prospects=[])

def classify(task,ps):
    title=task['title']
    lane=task.get('lane') or SUPPORT.get(task['url'],{}).get('lane','时令')
    food,group=detect_product(title,ps)
    if re.search('撤销|勘误|辟谣|更正|撤回|取消评选|金奖被撤', title):
        return None,'更正或撤销，须复查原记录'
    if lane=='地点':
        hit=topic(ps,food or '地点资料','基地地址',r'坐落于|地址为|地址在|采摘地址','仅在主体和地区匹配后附上地址，不证明当季供货。')
    elif lane=='名录':
        hit=topic(ps,food or '名录','往期名录',r'品鉴评优|证明商标|经营主体名单','原年度名单，只用于查找同名主体和历史联系地址。')
    elif lane=='评比':
        hit=topic(ps,food,'样品评比',r'\d+\.\d+分|成功斩获|荣获.{0,8}金奖|获评.{0,5}果王','核对参评样品、实际地块与可供批次。')
    elif task['feed']=='fair':
        hit=topic(ps,'展期','会展日程',r'开闭馆时间段','展期和场馆用于追查参展名录，场馆不参与产地定位。')
    elif re.search(EXPOSITION,title) and (food or re.search('农博会|番石榴',title)) and not re.search('品质品鉴|品质评比|果品评比|果王赛',title):
        if '巡查' in title:return None,'巡查活动不作为产品评比'
        hit=topic(ps,'展会选品' if re.search('农博会',title) else food,'展会资料',
                  r'均荣获|(?:蜜柑|香柚|脐橙).{0,25}(?:、|金奖)|斩获本届|集中展出|血橙|本届.{0,8}金奖|展销会|评选出|展出.{0,5}品种|获金奖',
                  '展出、送样和获奖分开核实。现场举办地不能用作种植地址。')
    elif lane=='研究' or ('新品种' in title and '观摩' in title):
        if re.search('砧木品种|粮食与加工用途|果菜两用型、加工型',ps[0]):
            return None,'砧木或加工用途，未进入鲜食选品'
        if re.search('技术培训班|实验室安全|素质教育',title):return None,'未见具体品种性状'
        if '桃产业' in title or '桃种质' in title:food='桃'
        if not food:return None,'研究活动未定位到具体水果'
        if task['feed']=='gdfruit':
            annotation=re.split('[（(]',title)[0].strip()
            hit=topic(ps,annotation,'品种性状',r'可溶性固形物|果肉|肉质|香味|口感|风味|果形|清甜|单果重|果实鲜重|可食率|品质',
                      '以品种性状制定盲品问题。需另找种植该品种的果园，不能把研究所地址当作产地。', group=group)
        else:
            hit=topic(ps,food,'研究资料',r'果实硬度|果实大小|新品种选育|品种评选|早熟.{0,8}优质|种质资源|资源圃|品种特性|果实品质',
                      '确认具体选系与试验地点，研究结果不代表本批到货表现。',group=group)
    elif re.search('产品评比|果品质量评价|品质品鉴|金奖名单|果品大赛|果品评比|品质评比|果王赛|(?:脐橙|草莓|葡萄|猕猴桃|柑橘|苹果|蜜桃|蜜柚|金桔)王',title):
        hit=topic(ps,food or '水果','样品评比',r'分的成绩|获奖|评委|获评|金奖|评比|评审','确认送评主体和获奖果园，先约普通出货样。')
    elif '采摘季' in title and re.search('启幕|开幕|举行|亮点|即将',title):
        hit=topic(ps,food or '水果','产销动态',r'采摘季','核实实际采收进度，活动地点不代表生产基地。')
    elif '上门收购' in title or '果二代' in title:
        hit=topic(ps,food or '水果','市场行情',r'批发市场|分拣车间|到货|抵达','区分到货市场、仓库和种植地，先查具体供货批次。')
    else:
        regular,why=signals(title,ps)
        if regular or why!='未找到兼容的时令或产销信号':
            return regular,why
        # Some interviews say "试种" or "实测" without a conventional harvest headline.
        if food and any(discovery.OWNER.search(p) and discovery.ACTIVE.search(p)
                        and not discovery.DISPUTE.search(p) for p in ps):
            hit=topic(ps,food,'产地观察',r'实测|检测|试种|试栽|选育|试吃|疏果|完熟|控产|直采基地',
                      '核对原文是否能把品种、当前采摘和特色证据对应到同一果园。',group=group)
            return hit,('' if hit else why)
        return None,why
    return hit,('' if hit else '未发现与该资料类型相符的事实')

def enrich(item,ps):
    # Every quoted fragment must survive validation against its own paragraph.
    kind=item['kind']
    item['segments']=[]
    item['facts']=[]
    item['keys']=[]
    item['relations']=[]
    item['varietyFacts']=[]
    parts=dict(enumerate(ps,1))
    for n,para in enumerate(ps,1):
        v=re.match(r'^[“‘「]?([\u4e00-\u9fff0-9]{2,11})[”’」](?:是|由|系)',para)
        if not v or not re.search('联合选育|育成|选育而成',para):continue
        place=locate(ps,SENSE,n,n+1)
        if place and (place[0]==n or ps[place[0]-1].startswith(('它','果实','果肉','该品种'))):
            item['varietyFacts'].append(dict(name=v[1],origin=proof(ps,n,v[1],'品种选育'),taste=proof(ps,*place,'品种描述')))
    if item['feed']=='fair':
        item['eventText']=next((p for p in ps if '开闭馆时间' in p),'')
    def fact(pos,role):
        if pos:item['facts'].append(proof(ps,*pos,role))
    def make(owner,location,product,prov,district,base_ev,q=None,s=None,*,variety='',role='种植线索',rank=2,extras=None,warning='',context=''):
        if not owner or not product:return
        facts=[base_ev]
        for z in [q,s,*(extras or [])]:
            if z and z not in facts:facts.append(z)
        n=base_ev['paragraph']
        original=ps[n-1]
        if role in ('果园线索','生产主体'):
            variety=variety or discovery.variety_from(original,product,owner)
            extra=discovery.traces(parts,n,owner,product,variety,premium.excluded)
            facts.extend(extra)
            if rank==2 and premium.alternative(owner,product,variety,facts):
                rank=1
                warning='报道有可复核的产品特色，请先询问当前采收批次。'
        if len(original)<=600 and premium.graded(original,owner,product):
            facts.append(dict(role='分级实证',paragraph=n,literal=premium.GRADE.search(original)[0],text=original))
            if s and s['role']=='采收线索' and rank==2:
                rank=1
                warning='请核实分级标准和普通批次的测量记录。'
        if not all(f['text'] in ps[f['paragraph']-1] for f in facts):raise ValueError('定位证据未通过原段检查')
        item['segments'].append(dict(owner=owner,location=location,product=product,variety=variety,
            province=prov,district=district,role=role,rank=rank,proofs=facts,warning=warning,context=context))
    # Directory location must be described as the farm itself, not a place of business or a pickup address.
    if kind=='基地地址':
        for n,p in enumerate(ps,1):
            m=re.search(r'(?:^|[。；，])([\u4e00-\u9fff]{2,12}(?:农场|果园))坐落于([^，。、；]{4,28}号)',p)
            if m:
                item['relations'].append(dict(name=m[1],place=m[2],role='农场门牌',evidence=proof(ps,n,m[1]+'坐落于'+m[2],'农场地址')))
    elif kind=='往期名录':
        for n,p in enumerate(ps,1):
            m=re.match(r'^(?:[0-9]+[.、] *)?([\u4e00-\u9fff]{2,22}(?:有限公司|专业合作社))(?= *法人|$)',p)
            if not m:continue
            place=''
            if '草莓' in item['title']:
                if n+1>=len(ps) or not ps[n+1].startswith('地址：'):continue
                place=ps[n+1][3:]
            item['relations'].append(dict(name=m[1],place=place,role='往期购买地址' if place else '往期公示同名',
                evidence={'text':m[1],'paragraph':n,'literal':m[1],'role':'历史同名'}))
            if place:item['relations'][-1]['address']=proof(ps,n+2,place,'购买地址')
    elif kind=='品种性状':
        quantity=r'[^，。；、\d]{0,12}?\d+(?:\.\d+)?(?:[~～—-]\d+(?:\.\d+)?)?\s*'
        for key,rx in [('性状描述',TRAIT),('可溶性固形物',r'可溶性固形物'+quantity+r'[%％]'),('单果质量',r'(?:单果重|单果质量|平均果重|果实鲜重)'+quantity+r'(?:克|g|千克|kg)'),('酸度指标',r'可滴定酸'+quantity+r'(?:g/kg|%|％)'),('可食率',r'可食率'+quantity+r'[%％]'),('物候资料',r'\d{1,2}月.{0,10}成熟|采收期|开花期')]:
            fact(locate(ps,rx),key)
    elif kind=='展会资料':
        fact(locate(ps,r'公示名单|线上投票|评审|交流会'),'活动性质')
        fact(locate(ps,r'集中展出|斩获本届|均荣获|展销会|血橙'),'产品记录')
        for n,p in enumerate(ps,1):
            if not re.search('荣获.{0,16}金奖|均获.{0,16}金奖',p):continue
            for hit in re.finditer(r'([\u4e00-\u9fff]{2,22}(?:有限公司|专业合作社))选送的([^、，。]{1,16})',p):
                crop=PRODUCTS.search(hit[2])
                scope=next((area for key,area in PARENTS.items() if hit[1].startswith(key) and key in item['title']),None)
                if not crop or not scope:continue
                make(hit[1],'',crop[0],*scope,proof(ps,n,hit[0],'送样单位'),
                    proof(ps,n,'金奖','展会样品'),variety=hit[2],rank=2,role='送样单位',warning='获奖对象是送展产品。种植地址和在售批次待核。',context='县级来源，未定位果园')
    elif kind=='样品评比':
        grading=locate(ps,r'可溶性固形物|单果重量|分项打分|评分标准')
        fact(grading,'评审项目')
        for n,p in enumerate(ps,1):
            if not re.search('荣获|斩获|摘得|获得.{0,12}金奖',p):continue
            a=re.search(r'(?:^|[，。]|号)([\u4e00-\u9fff]{2,6}(?:镇|乡)[\u4e00-\u9fff]{1,8}村)([\u4e00-\u9fff]{2,10}(?:果园|农场))，.{0,6}?(\d+(?:\.\d+)?分)',p)
            if a:
                scope=region_for(item,ps,n,a[1])
                if scope:
                    make(a[2],a[1],item['product'],*scope,proof(ps,n,a[1]+a[2],'获奖果园'),
                        proof(ps,n,a[3],'评比样品'),extras=item['facts'],rank=0 if grading else 1,
                        role='评比果园',warning='评分属于参评样品。请核实同园、同品种的正常出货批次和剩余量。')
            for a in re.finditer(r'(?:^|，|。)(?:最终)?([\u4e00-\u9fff]{3,20}(?:有限公司|专业合作社))选送的(脐橙|草莓|苹果|柑橘)',p):
                scope=region_for(item,ps,n,'')
                if scope:make(a[1],'',a[2],*scope,proof(ps,n,a[0],'送样单位'),proof(ps,n,'斩获' if '斩获' in p else '选送','评比样品'),
                    extras=item['facts'],role='送样单位',warning='核对获奖批次的果园、采摘日和可供量。',context='报道涉及地区，果园待查')
    if kind in ('采收上市','风味与贮藏','产销动态','产地观察') and not re.search(r'推介会|展销|名录|产销对接|签约|启幕|开幕|果二代|批发市场|进口|采摘季.{0,6}亮点',item['title']):
        find_farms(item,ps,make)
    item['keys']=list(dict.fromkeys([s['owner'] for s in item['segments']]+
        [v for v in MORE if any(v in p for p in ps)]+[r['name'] for r in item['relations']]))
    # Keep the useful names in the report. Never present a buyer as an identified producing farm.
    if item['segments']:
        item['prospects']=[dict(name=x['owner'],paragraph=x['proofs'][0]['paragraph']) for x in item['segments']]
    return item

# Normalise a parent only when a corresponding textual anchor is present.
# Never use the publisher's location, nor a sales market, as a fallback.
PARENTS={
 '信丰':('江西','信丰县'),'安远':('江西','安远县'),'会昌':('江西','会昌县'),'崇义':('江西','崇义县'),
 '新兴县':('广东','新兴县'),'平远':('广东','平远县'),'廉江':('广东','廉江市'),'化州':('广东','化州市'),
 '秀洲':('浙江','秀洲区'),'路桥':('浙江','路桥区'),'象山':('浙江','象山县'),'建德':('浙江','建德市'),
 '松江':('上海','松江区'),'青浦':('上海','青浦区'),'金山':('上海','金山区'),
 '潼南':('重庆','潼南区'),'青龙满族自治县':('河北','青龙满族自治县'),'麻阳':('湖南','麻阳苗族自治县'),
 '融安':('广西','融安县'),'柳江':('广西','柳江区'),'桂阳':('湖南','桂阳县'),'从化':('广东','从化区'),
 '新余':('江西','新余市'),'金华':('浙江','金华市'),'奉节':('重庆','奉节县'),'浦江':('浙江','浦江县')
}
def region_for(item,ps,n,phrase):
    hints,possible=town_parent(phrase,ps[n-1])
    if len(hints)>1:return None
    if hints:
        here=full_county(phrase)
        if here and not here.intersection(hints):return None
        return next(iter(hints))
    for src in [phrase,ps[n-1],*reversed(ps[max(0,n-6):n-1]),item['title']]:
        # Do not inherit a parent across another administrative area or a distribution paragraph.
        keys={value for k,value in PARENTS.items() if k in src and k+'路' not in src}
        formal=full_county(src)
        if formal:
            if keys and not (formal & keys):return None
            keys=formal & keys if keys else formal
        if len(keys)>1:return None
        if keys:
            v=next(iter(keys))
            if possible and v not in possible:return None
            if any(p in phrase and p!=v[0] for p in set(PLACES.values()) if p):return None
            return v
    # Unrecognised provinces remain unknown. Accept an explicit province and county in one phrase.
    m=re.search(r'([\u4e00-\u9fff]{2,3})省(?:[\u4e00-\u9fff]{2,5}市)?([\u4e00-\u9fff]{2,6}(?:县|区))',phrase)
    if m and PLACES.get(m[1])==m[1]:return (m[1],m[2])
    return None

FARM=re.compile(r'([\u4e00-\u9fff]{2,18}?(?:街道|乡|镇)(?:[\u4e00-\u9fff]{1,7}?村)?)(?:的|，)?([\u4e00-\u9fff]{1,15}?(?:家庭农场|农场|草莓园|脐橙园|种植基地|果园|葡萄园|果业基地|农业园|庄园|种植专业合作社))')
REVERSE=re.compile(r'(?:^|[。；，])([\u4e00-\u9fff]{2,16}?(?:家庭农场|果园|合作社|种植基地))(?:位于|坐落于)([\u4e00-\u9fff]{2,13}(?:镇|乡|街道)[\u4e00-\u9fff]{1,6}村)(?=[，。；、]|$)')
LISTING=re.compile(r'((?:[\u4e00-\u9fff]{2,7}(?:街道|镇|乡))?[\u4e00-\u9fff]{1,6}村)的?([\u4e00-\u9fff]{2,20}?(?:有限公司|家庭农场|果园|农场|农业))(?=[、，]|$)')
COOP=re.compile(r'([\u4e00-\u9fff]{2,18}专业合作社)(?=的?\d|的?草莓田|的?种植基地)')
def find_farms(item,ps,make):
    crop=item['product']
    if crop in ('多种水果',''):return
    seen=set()
    # A multi-base list provides lead addresses only. No blanket transfer of the article's tasting notes.
    for n,p in enumerate(ps,1):
        if re.search(r'(?:可以去|采摘基地|采摘点|采摘地址|推荐基地|可前往).{0,10}[：:]',p):
            scope=region_for(item,ps,n,'')
            if not scope:continue
            text=re.split('[：:]',p)[-1].split('。')[0]
            for m in LISTING.finditer(text):
                make(m[2],m[1],crop,*scope,proof(ps,n,m[0],'采摘地列名'),
                    role='采摘点',warning='报道列为采摘点，需逐家确认品种、寄样和供货资格。')
            continue
        if re.search(r'加工厂|展会现场|收购站|交易市场|企业注册地址|办公地址|推介会|物流园|会展中心|举办地|集散中心|批发市场|发布会|签约仪式|收货点|冷库|快递网点|注册地址|分拣车间|采购方',p):continue
        for m in REVERSE.finditer(p):
            scope=region_for(item,ps,n,m[2])
            if not scope or m[1] in seen:continue
            if crop not in re.split('[。；]',p[m.end():])[0] and crop not in m[1]:continue
            make(m[1],m[2],crop,*scope,proof(ps,n,m[0].lstrip('，。；'),'农场与村名'),
                 role='果园线索',warning='村名和主体见同句，需补问可供品种、品质与库存。')
            seen.add(m[1])
        # Separate sites before pairing fruit, quality and timing.
        for m in list(FARM.finditer(p))+list(COOP.finditer(p)):
            coop=m.re is COOP
            if coop:
                owner=m[1]
                place=''
                for q in reversed(ps[max(0,n-6):n]):
                    emb=re.search(r'(?:青浦|作为|誉的|在|到|，|^)([\u4e00-\u9fff]{2,4}镇)(?:草莓|内|的)',q)
                    if emb:
                        place=emb[1]
                        break
                if not place or crop not in p or not re.search('种植|草莓田',p):continue
            else:
                owner=m[2]
                if re.search('组织|走进|^镇|^乡|现场|等乡|等镇|记者|多人|多处|开展|调研|供销|各村',m[0]):
                    if not m[0].startswith(('走进','记者前往')):continue
                place=re.split(r'最近|记者前往|前往|走进|位于|坐落于|来到|正在|探访|比如|^在|^据|^到',m[1])[-1]
                if not place or re.search('万亩|百亩|一座|多个|多家|当地|特色|区内|各地|首个|核心|大批|^的|^内|^和|年产|建成|记者|政府|开幕|启动|小镇|^这些|^荣获|示范区|种植家庭',owner+place):continue
                if owner in ('种植基地',crop+'种植基地') and not re.search('村$',place):continue
                if place+owner not in p and place+'的'+owner not in p and place+'，'+owner not in p:continue
            if owner in seen or not (scope:=region_for(item,ps,n,place)):continue
            if re.search('加工厂|博览会|会展中心|集散市场|展销会|集散中心',place):continue
            # A taste claim or variety outside the operator's own short passage cannot promote it.
            end=n
            for j in range(n+1,min(len(ps),n+2)+1):
                a=ps[j-1]
                if (re.search(r'(?:另外|另一|与此同时|近年来|相比之下|全镇|全县|全区|对比|其他果园|其他基地|别家|周边|隔壁|邻村|同村|全市)',a)
                    or re.search(r'[\u4e00-\u9fff]{2,6}(?:镇|乡|村|农场|果园|合作社|基地)',a.replace(owner,'')) and owner not in a
                    or any(v!=scope and key in a for key,v in PARENTS.items())):break
                end=j
            if not any(crop in z for z in [item['title'],*ps[n-1:end]]):continue
            ownfrag=p[p.index(owner):]
            if re.search(r'、[^，。；]{1,14}(?:有限公司|农场|合作社)',ownfrag):continue
            multiple=len(FARM.findall(p))>1 or len(COOP.findall(p))>1
            base=proof(ps,n,owner if coop else p[p.index(place,m.start()):m.end()],'基地与主体')
            # Restrict first-paragraph claims to one orchard. A general statement about the district is insufficient.
            h=locate(ps,HARVEST,n,end,NEG)
            sense=locate(ps,r'入口脆甜|酸甜适口|甜中带酸|甜酸适口|化渣|果肉.{0,7}软糯|口感纯甜|入口软糯|清甜(?=的滋味|[！!，。])|口感脆甜|香甜可口|(?:可溶性固形物(?:含量)?|含糖量|糖度)(?:都达到了|达|在|为)?\d+(?:\.\d+)?(?:%|％|度)(?:至\d+%)?',n,end,NEG)
            stop=locate(ps,BAD+r'|已订光|无货|暂不发货|没有余量|尚未成熟|尚未上市|暂不供应',n,end,ignore=r'并未|并没有|还没')
            limit=locate(ps,r'(?:采摘期|采收期|采摘季|采收季)(?:可|预计|将)?(?:持续|延续|持续到|持续至)?(?:到|至)?(?:今年)?(?:1[0-2]|[1-9])月底',n,end,NEG)
            # A second operator in this paragraph may have a different variety and opening date.
            if re.search(r'，(?!\d+(?:多|余)?亩)[^，。]{1,16}(?:种植基地|采摘基地|家庭农场|果园|果业公司|庄园)',ownfrag):
                h=sense=stop=limit=None
            if re.search('还未成熟|预计.{0,10}(?:成熟|上市|开园)|尚未开园|尚未开始|暂未上市|还不能采|没有开园',p):
                h=None
            if multiple:continue
            if h and re.search('尚未|还未|未到|暂无|明年|预计|还没有|有望|即将|预计将',ps[h[0]-1][max(0,ps[h[0]-1].find(h[1])-16):ps[h[0]-1].find(h[1])]):h=None
            if sense:
                ns=sense[0]
                if (re.search(r'并不|并非|预计|未达到|尚未|没有|不是|对比|别家|其他|其他品种|另一种|隔壁|(?<!比)往年|不够|并未|未能|不太|不$',ps[ns-1][max(0,ps[ns-1].find(sense[1])-28):ps[ns-1].find(sense[1])]) or
                    ns==n and p.find(sense[1])<p.find(owner) or
                    ns!=n and not (owner in ps[ns-1] or re.search(r'咬一口|切开|入口脆甜',ps[ns-1]))):sense=None
            scope_ev=[]
            if coop:
                i=next(i for i in range(n,0,-1) if place in ps[i-1])
                scope_ev.append(proof(ps,i,place,'所在镇'))
            if stop:scope_ev.append(proof(ps,*stop,'供货限制'))
            if limit:scope_ev.append(proof(ps,*limit,'报道采期'))
            variety='、'.join([x for x in MORE if x in p and x!=crop and not any(x!=y and x in y and y in p for y in MORE)][:3])
            if variety and '、' not in variety:
                trial=locate(ps,'试验阶段|头茬量有限|试种|量不大',n,end)
                if trial:scope_ev.append(proof(ps,*trial,'试种情况'))
            if not scope_ev and (limited:=locate(ps,'少量供应|已被预订|预订了一大半|订走了|量有限',n,min(n+3,end+1))):
                if limited[0]<=end or owner in ps[limited[0]-1]:scope_ev.append(proof(ps,*limited,'供量待问'))
            q=proof(ps,*sense,'报道风味') if sense else None
            harvest=proof(ps,*h,'采收线索') if h else None
            make(owner,place,crop,*scope,base,q,harvest,variety=variety,extras=scope_ev,
                 role='生产主体' if coop else '果园线索',
                 rank=3 if stop else 1 if q and harvest else 2,
                 warning='报道有供货限制，先复核采收与余量，暂缓走访。' if stop else
                         '仅有报道描述，需确认同园同品种的普通箱并盲评。' if q else '地点可追查，尚缺对应主体的品质证据。')
            seen.add(owner)
    # A village with a documented cultivation method is useful even without a named orchard.
    for n,p in enumerate(ps,1):
        m=re.search(r'在([\u4e00-\u9fff]{2,5}(?:乡|镇)[\u4e00-\u9fff]{2,5}村)的果园',p)
        if not m or not re.search(SENSE,p):continue
        named=next((w for w in MORE if w in ''.join(ps[n-1:n+1]) and crop in w),'')
        scope=region_for(item,ps,n,m[1])
        if scope and named:
            make(m[1]+'（果园名待核）',m[1],crop,*scope,proof(ps,n,m[1],'报道位置'),proof(ps,n,re.search(SENSE,p)[0],'报道风味'),
                 variety=named,role='产村线索',warning='仅定位到村。需核实种植户、商品名和可发批次。')

def precision(place):
    if not place:return '待查果园'
    if re.search(r'\d+号',place):return '门牌'
    if '村' in place:return '村'
    if re.search(r'镇|乡|街道',place):return '乡镇'
    return '县区'

def unify(items,today):
    # Merge only an exact subject, product, district and local place. Never make a second-hand address into a coordinate.
    leads=[x for x in items if x['status']=='lead']
    rels=defaultdict(list)
    for it in leads:
        for rel in it.get('relations',[]):rels[rel['name']].append((it,rel))
    grouped={}
    # Repeated mentions of a name or location do not refresh older evidence of taste or availability.
    freshness=defaultdict(dict)
    for it in leads:
        for s in it.get('segments',[]):
            key='|'.join(s[x] for x in ('owner','product','district','location'))
            dates=freshness[key]
            dates[s['rank']]=max(it['published'],dates.get(s['rank'],''))
            if any(p['role']=='采收线索' for p in s['proofs']):
                dates[s['variety']]=max(it['published'],dates.get(s['variety'],''))
            row=grouped.setdefault(key,dict(id='p'+short_hash(key),**{k:v for k,v in s.items() if k!='proofs'},proofs=[],articles=[],notes=[],date=it['published'],refOnly=True))
            if it['id'] not in row['articles']:row['articles'].append(it['id'])
            if it['via']!='回查':row['refOnly']=False
            if s['rank']==3 or (s['rank']<row['rank'] and row['rank']!=3):
                row.update(rank=s['rank'],warning=s['warning'],variety=s['variety'])
            row['date']=max(row['date'],it['published'])
            for fact in s['proofs']:
                if not any(p['role']==fact['role'] and p['text']==fact['text'] for p in row['proofs']):
                    row['proofs'].append(dict(fact,source=it['id']))
    results=[]
    for key,row in grouped.items():
        valid_from=freshness[key][row['rank']]
        postcode=row['location']
        # Only attach traits of an exactly named cultivar and the same crop. Never assign a cultivar to all farms in a list.
        varieties=[(s,v) for s in leads if s['product']==row['product'] for v in s.get('varietyFacts',[])
                   if v['name']==row['variety'] and row['district'].rstrip('县区市') in v['name']]
        if varieties:
            for src,v in sorted(varieties,key=lambda a:a[0]['published'],reverse=True)[:1]:
                row['proofs'].extend(dict(v[k],source=src['id']) for k in ('origin','taste'))
            row['notes'].append('同名品种资料用于对照，风味尚未在该农场出货批次上验证。')
            if row['rank']==2 and row['variety'] in freshness[key]:
                valid_from=freshness[key][row['variety']]
                row['rank']=1
                row['warning']='小规模新种，先问有无寄样和稳定批次，暂不承诺批量供应。'
        additions=[]
        for doc,r in rels[row['owner']]:
            if r['role']=='农场门牌':
                place=check_place(row)
                if (postcode and place.get('townExplicit') and place['town'] in r['place'] and
                    (not postcode.endswith('村') or postcode.split(place['town'])[-1] in r['place']) and
                    row['district'].rstrip('县区市') in doc['title']+doc.get('regionText','') and
                    row['product'] in r['evidence']['text']):
                    additions.append((doc,r))
            elif r['role']=='往期公示同名' and row['district'].startswith('麻阳') and '麻阳' in doc['title'] and row['product'] in doc['title']:
                row['proofs'].append(dict(r['evidence'],source=doc['id']))
                row['notes'].append('历史公示仅说明曾出现同名单位，当前授权待核。')
        if len({r['place'] for _,r in additions})==1:
            doc,r=additions[0]
            row['location']=r['place']
            row['proofs'].append(dict(r['evidence'],source=doc['id']))
            row['notes'].append('旧文中农场全名、地区、乡镇及作物均相符。出发前复核门牌和实际种植地。')
        elif len(additions)>1:
            row['notes'].append('同名主体存在不同门牌，保留原位置。')
            row['rank']=max(2,row['rank'])
        row['level']=precision(row['location'])
        for p in row['proofs']:
            if p['role']!='报道采期':continue
            m=int(re.search(r'(\d+)月底',p['literal'])[1])
            start=date.fromisoformat(row['date'])
            y=start.year+int(start.month>=10 and m<=4)
            if (today.year,today.month)>(y,m):
                row.update(rank=3,warning='已超过报道给出的采摘期，先向产地复核是否还有当季货。')
        row['geo']=check_place(row)
        if not row['geo']['ok'] and row['location']:
            row['notes'].append('区划参考未能唯一匹配。保留原文，核实最新地址前暂不安排走访。')
            row['rank']=max(row['rank'],2)
        if row['rank']<2 and (today-date.fromisoformat(valid_from)).days>(30 if row['rank']==0 else 14):
            row.update(rank=2,warning='发文已超出初筛窗口，须先复核采期和可发量。')
        row['stage']=['优先核样','先问样品','待补证','暂缓'][row['rank']]
        row['basis']=next((f['role'] for f in row['proofs'] if f['role'] in ('评比样品','展会样品','分级实证','报道风味','品种描述','现场试吃','实测与口感','育种与性状')),'缺品质证据')
        row['fingerprint']=short_hash('|'.join(sorted({d['fingerprint'] for d in leads if any(p['source']==d['id'] for p in row['proofs'])})))
        results.append(row)
    return sorted(results,key=lambda x:(x['rank'],x['basis']=='缺品质证据',['门牌','村','乡镇','县区','待查果园'].index(x['level']),-date.fromisoformat(x['date']).toordinal(),x['id']))
