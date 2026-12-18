"""Discover commercial angles. A story, designation or restaurant is never a purchase approval."""
from pathlib import Path
from urllib.parse import urlsplit
from datetime import date,timedelta
import hashlib
import re,json

ROOT=Path(__file__).resolve().parent
TAGS={s['label']:s for s in json.loads((ROOT/'卖点标签.json').read_text(encoding='utf8'))}
PUBLIC='公开原文'
ARCHIVE='历史公告'
CHECK='关系待核'
MANUAL='预存摘录'
BROAD=re.compile('知名|名气|有名的|品牌背书|权威榜单|名店选材|纪录片|美食指南|美食榜|品牌榜|食材榜|获奖名单|美食奖|风味大奖|老牌名店|《[^》]{2,26}》')
NEG=re.compile('未曾|未能|并未|从未|未(?:被|获|入|供|选|上榜|上架|列入|认定|采购|直采|采用|使用)|非指定|并非|没有|撤销|注销|取消|虚假|冒用|假冒|误传|辟谣|仿冒|涉嫌|拟入选|拟认定|申报中|申请中|计划|争取|有望|预计|尚未|意向|自称|目标是|争创|待评|候选名单|落选|传闻|否认|未签|过期|不再|非遗体验游|旅游打卡|探店攻略|培训班|轮胎')
REL=re.compile('入选|上榜|列入|入围|保护单位|认定为|获评|评为|授予|荣获|斩获|获得|核准|直供|供应给|供应商|供货|采购|直采|进驻|入驻|上架|选用|采用|引入|运抵|选自|来自|取自|拍摄|出镜|登上|亮相|收录|酿造技艺|制作技艺|酿制技艺')
FOODS=re.compile('酱油|黄酒|米酒|陈醋|香醋|食醋|豆瓣酱|豆豉|腐乳|火腿|牛肉|羊肉|猪肉|鸡肉|鸭肉|腊肉|板鸭|香肠|海参|鲍鱼|黄鱼|大闸蟹|白蟹|青蟹|蛏子|小龙虾|黑鱼|鳗鱼|带鱼|河豚|鱼子酱|松茸|羊肚菌|牛肝菌|香菇|竹荪|莲藕|冬笋|春笋|山药|西红柿|番茄|稻米|大米|小米|花生|腐竹|豆腐|蜂蜜|橄榄油|茶油|菜籽油|龙井|普洱茶|铁观音|白茶|红茶|绿茶|咖啡|葡萄干|蓝靛果|草莓|蓝莓|苹果|桃子|蜜桃|猕猴桃|柑橘|脐橙|红美人|葡萄|香梨|车厘子|樱桃|枇杷|杨梅|荔枝|番石榴|哈密瓜|蜜瓜|西瓜|石榴|柚子|芒果|火龙果|百香果|莲雾|龙眼|桂圆|香榧|板栗|核桃|红枣|榴莲|菠萝|金桔')
INVALID=re.compile(r'[\x00-\x1f<>@/\\]|https?:|sk-|密钥|令牌|[\d]{8,}',re.I)
FOOD_CONTEXT=re.compile('食材|食用|农产品|海鲜|蔬菜|粮油|水产|鲜果|水果|食物|调味|食用菌|干货|茶叶|饮品|美食|酿造')
FOOD_SUFFIX=re.compile('[鱼虾蟹贝茶笋菇菌菜酱梨橙枣桃瓜米肉蛋]$')
def safe(text,limit=48):
    return isinstance(text,str) and 1<len(text.strip())<=limit and not INVALID.search(text)

def tags(text):
    text=text.casefold()
    return [tag for tag,r in TAGS.items() if any(t.casefold() in text for t in [tag,*r['names']])]

def requested(task):
    return [tag for tag in tags(task) if not any(prefix+t in task for t in [tag,*TAGS[tag]['names']]
                                                 for prefix in ('排除','不要','不含','不查','不搜'))]

def selling_mode(task):
    seafood_or_pantry=re.search('水产|粮油|调味品|肉类|海鲜|山珍|酱油|黄酒|陈醋|火腿|牛肉|羊肉|海参|黄鱼|白蟹|蛏子|松茸|笋干|茶叶|岩茶',task)
    return bool(requested(task) or BROAD.search(task) or '卖点' in task or seafood_or_pantry)

def in_scope(p,task):
    """Apply explicit exclusions and distinguish names within a shared channel tag."""
    if p['tag'] in set(tags(task))-set(requested(task)):return False
    if p['tag'] in ('知名商超','知名纪录片','国际风味奖','重大活动供餐'):
        names=[s for s in TAGS[p['tag']]['names'] if s.casefold() in task.casefold()]
        if names and not any(n.casefold() in (p['subject']+p['quote']).casefold() for n in names):
            return False
    return True

SITES={'非遗味道':'非遗 项目编号 site:ihchina.cn','米其林溯源':'食材 选用 site:guide.michelin.com',
       '中华老字号':'中华老字号 品牌 企业 site:mofcom.gov.cn','知名纪录片':'舌尖上的中国 site:tv.cctv.com',
       '农业文化遗产':'中国重要农业文化遗产 名单 site:moa.gov.cn','地理标志':'地理标志 用标企业 site:cnipa.gov.cn'}

def plan(task,terms,today,regular):
    """Use up to five searches per initial pass, with direct requests first."""
    wanted=requested(task)
    if not selling_mode(task):
        return regular
    result=[]
    avoid=set(tags(task))-set(wanted)
    def add(q):
        q=' '.join(q.split())[:132].strip()
        if q and q not in result and len(result)<5 and not avoid.intersection(tags(q)):
            result.append(q)
    # The original public wording constrains the region and category on derived queries.
    subject=re.sub('知名卖点|食材卖点|知名标签|知名度|卖点检索|跨品类|全国|高端|寻找|请找|有公开来源的特色食材|查产地、生产主体和近期供货来源',' ',task)
    for t in sorted(set(wanted)|avoid,key=len,reverse=True):
        for n in sorted([t,*TAGS[t]['names']],key=len,reverse=True):
            if n!=t and t in ('知名商超','知名纪录片','国际风味奖','重大活动供餐') and t not in avoid:continue
            subject=re.sub(re.escape(n),' ',subject,flags=re.I)
    subject=re.sub(r'(?:排除|不要|不含|不查|不搜)\s*(?=[，。、\s]|$)',' ',subject)
    subject=' '.join(re.sub(r'[，。；、：！“”《》]',' ',subject).split())[:38]
    subject=re.sub(r'^(?:(?:和|及|与|或|且) +)*(?:的|有关|查找|找)?','',subject).strip()
    subject=re.sub(r'(?:的| 和| 与| 及| 或)$','',subject).strip()
    foods=set(FOODS.findall(subject))
    def relevant(q):
        return not foods or any(f in q for f in foods)
    if not wanted:
        # Retain a buyer's exact show or award even if the model only suggested familiar routes.
        if re.search('《[^》]{2,26}》|品牌|名店|美食榜|风味大奖|美食奖',task) and subject:
            add(subject+' 食材 产地 原文')
        for q in terms:
            if relevant(q) and (tags(q) and not any(label in tags(q) for old in result for label in tags(old))
                    or not tags(q) and re.search('名录|奖|名牌|品牌|榜单|纪录片|大赛|名店|指南|博览会|原产地',q)):
                add(q)
            if len(result)==3:break
        pool=list(TAGS)
        start=today.toordinal()%len(pool)
        for tag in pool[start:]+pool[:start]:
            if not any(tag in tags(q) for q in result):
                add(subject+' '+TAGS[tag]['query'])
            if len(result)==5:break
    else:
        if len(wanted)>5:
            for i in range(5):
                add(subject+' '+' OR '.join('"'+TAGS[t]['names'][0]+'"' for t in wanted[i::5])+' 食材')
            return result
        for tag in wanted:
            focused=tag in tags(subject)
            add(subject+' '+('食材 产地 来源' if focused else TAGS[tag]['query']))
        for t in wanted:
            if t in SITES and t not in tags(subject):add(subject+' '+SITES[t])
        for q in terms:
            if relevant(q) and any(t in tags(q) for t in wanted) and (not tags(subject) or any(
                    alias in q and alias in subject for t in wanted for alias in TAGS[t]['names'])):
                add(q)
        for t in wanted:
            add(subject+' '+('' if t in tags(subject) else TAGS[t]['names'][0])+' 供应主体 来源 名单')
    return result

def point(tag,food,subject,statement,quote,url,published,locator,status,*,scope='',note='',kind='',checked=''):
    spec=TAGS.get(tag,dict(scope='其他知名线索',check='核实发布主体、年份、名单全名及与商品的直接关系。'))
    if not safe(food) or not safe(subject,76) or not safe(tag,32):
        raise ValueError('卖点缺少可核对的对象')
    host=urlsplit(url).hostname or ''
    if not re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,}',host) or not url.startswith(('https://','http://')):
        raise ValueError('卖点来源无效')
    ident=hashlib.sha256('|'.join((tag,food,subject,url,quote)).encode()).hexdigest()[:18]
    return dict(id=ident,tag=tag,food=food,subject=subject,scope=scope or spec['scope'],
                statement=statement,quote=quote[:310],url=url,source=kind or host,published=published or '',
                checked=checked,locator=str(locator),status=status,note=note or spec['check'])

def unique(records):
    out={}
    for p in records:
        key=(p['tag'],p['food'],p['subject'],p['url'])
        if key not in out or out[key]['status']==CHECK and p['status']!=CHECK:
            out[key]=p
    return list(out.values())

def point_queries(records,today):
    result=[]
    for r in records:
        if not safe(r['food']) or not safe(r['subject'],76):continue
        base=' '.join(dict.fromkeys([r['food'],r['subject']]))
        if r['status']==CHECK:
            query=base+' '+SITES.get(r['tag'],r['tag']+' 名单 原文')
        else:
            query=base+' 生产基地 产地 供应 after:'+str(today-timedelta(days=120))
        if query not in result:result.append(query)
    return result[:2]

def film_points(title,url,pub,day,intro):
    """Use the station's own programme title. No implied endorsement or named supplier."""
    import premium
    if urlsplit(url).hostname!='tv.cctv.com' or NEG.search(title+intro) or premium.excluded(title+intro):return []
    match=re.fullmatch(r'[\[《](舌尖上的中国(?: 第[一二三四五]季)?)[\]》]\s*(.+)',title)
    if not match:return []
    clip=match[2].split('：')[-1]
    food=re.split(r'的|怎么|如何',clip)[0]
    if not re.fullmatch(r'[\u4e00-\u9fff]{2,14}(?:火腿|笋干|酱油|香醋|豆腐|松茸|板栗|冬笋|黄鱼|海参|大闸蟹|大米|腊肉|黄酒)',food):return []
    if food[-4:] not in intro:return []
    excerpt=title if title in intro or len(intro)>120 else title+'。'+intro
    return [point('知名纪录片',food,match[1],f'央视网《{match[1]}》的节目片段介绍了{food}。',
                  excerpt,url,pub,'节目标题与视频简介',PUBLIC,kind='央视网',checked=day)]

def from_paragraphs(doc,paragraphs,candidates=(),*,today=None):
    """Suggestions carry no facts until exact strings co-occur in one attributable passage."""
    import premium
    if doc.get('status') not in ('已读正文','lead') or not doc.get('url'):return []
    url=doc['url']
    host=urlsplit(url).hostname or ''
    published=doc.get('published') or ''
    if published and today and published>str(today):return []
    hints={}
    for h in candidates:
        if (isinstance(h,dict) and h.get('id')==doc.get('id') and type(h.get('paragraph')) is int
                and all(safe(h.get(k)) for k in ['food','subject','badge'])):
            hints.setdefault(h['paragraph'],[]).append(h)
    result=[]
    if host=='tv.cctv.com' and doc.get('status')=='已读正文':
        title=doc.get('pageTitle','')
        if title and any(title in line for line in paragraphs.values()):
            result.extend(film_points(title,url,published,str(today or ''),title))
    if host=='guide.michelin.com' and '/restaurant/' in url and doc.get('status')=='已读正文':
        from recognition_sources import guide_points
        name=re.split(r'\s+[–—|-]\s+',doc.get('pageTitle',''))[0].strip()
        if safe(name) and '米其林' not in name:
            result.extend(guide_points(url,name,paragraphs.values(),str(today or '')))
    for i,text in paragraphs.items():
        if not text or premium.excluded(text):continue
        for line in re.split(r'(?<=[。！？；\n])',text):
            if not 6<=len(line)<=280 or NEG.search(line) or not REL.search(line):continue
            labels=tags(line)
            if not labels and not hints.get(i):continue
            choices=[]
            for h in hints.get(i,[]):
                if all(h[k] in line for k in ('badge','subject','food')):
                    key=next(iter(tags(h['badge'])),h['badge'])
                    if key not in TAGS:
                        if key in ('品牌','奖项','名单','名录','榜单','大赛','节目','指南','名牌','金牌','知名品牌'):continue
                        named=('《'+key+'》' in line or '“'+key+'”品牌' in line or '品牌“'+key+'”' in line)
                        if not named and not re.search('奖|名录|榜|品牌|指南|名牌|保护区|遗产|节目|大赛|老字号|博览会',key):continue
                    if not (FOODS.search(h['food']) or FOOD_SUFFIX.search(h['food']) or FOOD_CONTEXT.search(line)):
                        continue
                    choices.append((key,h['food'],h['subject']))
            fruit=sorted(set(FOODS.findall(line)))
            if len(fruit)==1 and len(labels)==1:
                named=re.search(r'([\u4e00-\u9fa5]{2,22}(?:有限公司|合作社|家庭农场|酿造厂|食品厂|种植基地|果园))(?=的|生产|选送|种植|供应|荣获|入选|获评|与|向)',line)
                matched=re.search('[“「]([^”」]{2,24})[”」]',line)
                food=matched[1] if matched and fruit[0] in matched[1] else fruit[0]
                if named:choices.append((labels[0],food,named[1]))
                elif matched and food==matched[1]:choices.append((labels[0],food,food))
            for label,food,subject in choices:
                if premium.excluded(food) or not safe(food) or not safe(subject) or not safe(label,32):continue
                if len(labels)>1 or len(set(FOODS.findall(line)))>1:continue
                if label=='米其林溯源' and not re.search('餐厅|餐馆|主厨|选用|采购|直供|菜单',line):continue
                if label=='非遗味道' and not re.search('非遗|非物质文化遗产',line):continue
                if label=='熊猫指南' and not re.search('上榜|入选|登上|收录',line):continue
                if label=='知名商超' and not re.search('供应|直采|上架|入驻|进驻|采购|直供',line):continue
                if re.search('共同|分别|多家|等单位|其他品牌|同款|对标|媲美|参观|参加|拟建|据说',line):continue
                status=CHECK
                if (label=='熊猫指南' and host.endswith('.gov.cn') and published and doc.get('dateOk',True)
                        and doc.get('titleOk',True) and subject+'生产的“'+food+'”' in line and '上榜熊猫指南' in line):
                    status=PUBLIC
                statement=(f'{subject}生产的{food}有上榜报道。' if status==PUBLIC else
                           f'原文提及{subject}与{food}，需复核{label}的具体关系。')
                result.append(point(label,food,subject,statement,line,url,published,f'第 {i} 段',status,checked=str(today or '')))
    return unique(result)[:16]

def from_products(products):
    results=[]
    for p in products:
        meta=p.get('premium',{})
        if not meta or not p.get('evidence') or meta.get('kind')!='评比获奖':continue
        first=p['evidence'][0]
        label='地方果王' if re.search('果王|橙王|草莓王|瓜王|桃王',first['text']) else kind
        name=' '.join(p['varieties']) or p['goods']
        if not safe(name) or not safe(p.get('owner'),76):continue
        results.append(point(label,name,p['owner'],meta['summary'],first['text'],first['url'],first['date'],
                             '第 '+str(first['paragraph'])+' 段',PUBLIC,scope='参评样品',
                             note=TAGS['地方果王']['check'],kind=first.get('source','')))
    return results
