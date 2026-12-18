"""Buyer's scope for fresh fruit. Admission is based on cited passages, never a model rating."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import json
import re
import unicodedata
import discovery as scan
import buyer_evidence
from urllib.parse import urlsplit

VERSION='premium-fruit-2'
OUT='采购范围外'
WEAK='缺少可归到同一果园的特色与品质证据'
PLACE='主体或种植地未核实'
EXPIRED='采期、时效或供货不符'
SOURCE='正文或来源未核验'
SUGAR=re.compile(r'[砂沙莎]糖[橘桔柑]|十月[橘桔]')
BULK=re.compile(r'统货|通货果|尾货|次果|残次|处理果|落地果|加工果|清仓|尾果|等外果|低价走量|论车卖|地摊货')
AWARD=re.compile(r'特等奖|一等奖|金奖|金牌|冠军|第一名|(?:脐橙|草莓|苹果|柑橘|蜜桃|葡萄|果|橙|莓|桃|梨|柚|瓜|荔枝|猕猴桃|金桔)王')
WIN=re.compile(r'荣获|获得|斩获|摘得|摘下|夺得|夺冠|获评|获颁|捧得|问鼎|被评为|夺魁|获[得了]?(?:金奖|金牌|特等奖|一等奖|第一名)')
RATING=re.compile(r'(?<![\d.])(?:100|[1-9]\d)(?:\.\d+)?\s*分(?!钟|拣|选)')
JUDGE=re.compile(r'评委|评审|盲评|打分|评分|评选|评比|品鉴会|评鉴')
TASTE=re.compile(r'可溶性固形物|糖度|糖酸|甜度|酸度|风味|口感|化渣|香气|肉质')
SHAPE=re.compile(r'果形|果型|果面|单果|果重|果径|外观|果皮|果色|着色|可食率|硬度|果肉')
GRADE=re.compile(r'特级果?|精品级|优选级|优等果?|顶级果|礼品级|[SsＡA]{2,3}级')
METHOD=re.compile(r'逐果|逐颗|光电|无损|分选机|抽检|检测报告|送检|实测')
NUMBER=r'[^，。；\d]{0,9}(\d+(?:\.\d+)?)\s*'
SWEET=re.compile(r'(?:糖度|可溶性固形物(?:含量)?)'+NUMBER+r'(?:°\s*Bx|Brix|度|[%％])',re.I)
SIZE=re.compile(r'(?:单果重(?:量)?|果径|单果质量|横径)'+NUMBER+r'(?:克|毫米|厘米|mm|cm|g\b)',re.I)
UNSAFE=re.compile(r'未获|未能|未达|并未|不达|不合格|落选|曾获|曾经|去年|往年|上届|上年|历年|预计|有望|拟获|计划|争取|力争|冒用|假冒|取消资格|隔壁|另一家|全镇|全县|全市|其他果园|仅供参考|意向|目标值')
ACTOR=re.compile(r'家庭农场|合作社|有限公司|果园|果业公司|种植基地|采摘园|草莓园|庄园')
HINT=re.compile(r'品质评比|品鉴评选|果品大赛|评鉴|评比|评优|获奖|盲评|分项打分|分级标准|糖度分选|分选标准|可溶性固形物|果品质量评价|单果重|评审标准')

def excluded(value):
    # Business exclusion only. No inference about the intrinsic quality of other cultivars.
    s=unicodedata.normalize('NFKC',str(value or ''))
    return bool(SUGAR.search(re.sub(r'[\W_]+','',s)) or BULK.search(s))

def priority(text):
    if excluded(text):
        return -1
    if AWARD.search(text) or (GRADE.search(text) and METHOD.search(text)):
        return 3
    routes=scan.lanes(text)
    if len(routes)>=2 or (routes and scan.OWNER.search(text)):
        return 3
    if routes or HINT.search(text) or GRADE.search(text):
        return 2
    if re.search('新品种|选育|研究所|品质|品鉴|分选|研究院',text):
        return 1
    return 0

def scope_query(keyword,index):
    if excluded(keyword):
        return ''
    if scan.lanes(keyword):
        return keyword
    return keyword+' '+scan.ROUTES[index%len(scan.ROUTES)][1]

def award_criteria(text):
    return bool(JUDGE.search(text) and TASTE.search(text) and SHAPE.search(text) and not UNSAFE.search(text))

def direct(text,owner,product):
    if not owner or owner not in text or product not in text or excluded(text) or UNSAFE.search(text):
        return False
    rest=text.replace(owner,'')
    return bool(product in rest and not ACTOR.search(rest) and not re.search('其他品种|其他基地|另一种|不同品种|多个品种|别家|邻村|对照组|均获|分别获|未成熟',rest))

def winning(text,owner,product):
    if not direct(text,owner,product):
        return False
    tail=text.split(owner,1)[1]
    win=WIN.search(tail)
    return bool(win and AWARD.search(tail[win.start():]) and RATING.search(tail))

def graded(text,owner,product):
    if not direct(text,owner,product):
        return False
    tail=text.split(owner,1)[1]
    sweet=SWEET.search(tail)
    size=SIZE.search(tail)
    return bool(GRADE.search(tail) and METHOD.search(tail) and sweet and size
                and 0<float(sweet[1])<=100 and float(size[1])>0
                and not re.search(r'未分级|未检测|不检测|未实测|要求达到|有望达到|标准草案|不及格|不超过|低于(?!下限)',tail.replace('不低于','至少')))

ADVICE={
    '科研品种追查':'种植报道与育种资料出现同一品种。先核对种苗来源及试种规模，再取同园样品。科研性状只供对照。',
    '科研试种':'核对品种全名和育种来源。当前为试种或小批阶段，只约小样，先确认可采数量与批次稳定性。',
    '田间试吃与栽培':'核对栽培方式与采收成熟度，从同园日常出货箱取样，盲评风味和质地。',
    '产地实测与风味':'索取同园本批次实测记录、检测方法和样本数，再核对正常发货果口感。',
}
def alternative(owner,fruit,variety,proofs):
    """One orchard and one article at a time. Never add scores across unrelated sources."""
    facts={p['role']:p for p in proofs if p.get('paragraph') and p.get('literal')
           and p['literal'] in p['text'] and not excluded(p['text'])}
    base=facts.get('果园原段')
    fresh=facts.get('本季采摘')
    if (not base or not fresh or not owner or owner not in base['text'] or '、' in variety
            or '待核' in owner or owner.replace(fruit,'') in ('果园','种植基地','采摘园','农场','家庭农场')):
        return
    if not (fruit in base['text'] or variety and variety in base['text']) or not scan.ACTIVE.search(fresh['text']):
        return
    if abs(base['paragraph']-fresh['paragraph'])>2:
        return
    def near(p):
        return p and abs(p['paragraph']-base['paragraph'])<=4
    origin=facts.get('育种与性状')
    trial=facts.get('试种原文')
    if (variety and near(origin) and near(trial) and scan.TRIAL.search(trial['text'])
            and all(variety in x['text'] for x in (base,trial,origin))
            and scan.BREEDER.search(origin['text']) and scan.dimensions(origin['text'])>=2
            and scan.DISTINCT.search(origin['text'])):
        return '科研试种',origin,trial
    measured=facts.get('实测与口感')
    if (near(measured) and scan.TESTED.search(measured['text']) and scan.MEASURE.search(measured['text'])
            and scan.dimensions(measured['text'])>=2):
        return '产地实测与风味',measured,fresh
    tasting=facts.get('现场试吃')
    practice=facts.get('种植细节')
    if (near(tasting) and near(practice) and scan.PRACTICE.search(practice['text'])
            and scan.TASTING.search(tasting['text']) and scan.dimensions(tasting['text'])>=3
            and (not variety or variety in base['text'] and
                 (variety in tasting['text'] or not scan.QUOTE.search(tasting['text'])))):
        return '田间试吃与栽培',tasting,practice

def proof_signals(row):
    """Keep measurements and awards tied to an explicit actor, product and article."""
    product,owner=row['product'],row.get('owner','')
    for p in row.get('proofs',[]):
        text=p['text']
        src=p.get('source',row['id'])
        if not p.get('literal') or p['literal'] not in text or not p.get('paragraph'):
            continue
        if p['role'] not in ('获奖果园','评比样品','品质描述','主体与产地','基地与主体','报道风味','分级实证','获奖实证'):
            continue
        if winning(text,owner,product):
            paired=next((q for q in row['proofs'] if q['role']=='评审项目' and
                         q.get('source',row['id'])==src and q.get('literal') and q['literal'] in q['text']
                         and award_criteria(q['text'])),None)
            if paired:
                yield '评比获奖',src,p,paired
        if graded(text,owner,product):
            yield '果园分级',src,p,None

    for src in dict.fromkeys(p.get('source',row['id']) for p in row.get('proofs',[])):
        same=[p for p in row['proofs'] if p.get('source',row['id'])==src]
        alt=alternative(owner,product,row.get('variety',''),same)
        if alt:
            kind,p,paired=alt
            yield kind,src,p,paired

def reliable(doc):
    host=urlsplit(doc.get('url','')).hostname or ''
    auth=doc.get('authority')
    if host.endswith('.gov.cn') or type(auth) in (int,float) and auth>=3:
        return True
    from sources import FEEDS
    return any(f.accepts(doc['url']) for f in FEEDS)

def linked_research(row,docs,today):
    """Only cultivar identity may cross documents. No cross-source address, measurements or stock."""
    name=row.get('variety','')
    if not name or excluded(name) or len(name)<3:
        return
    facts={p['role']:p for p in row['proofs'] if p['literal'] in p['text']}
    if not all(k in facts for k in ('果园原段','本季采摘','试种原文','同名品种研究')):
        return
    ref=facts['同名品种研究']
    src=docs.get(ref.get('source'),{})
    if (not src.get('published') or src.get('url')==docs[row['id']]['url'] or not reliable(src)
            or not 0<=(today-date.fromisoformat(src['published'])).days<=365):
        return
    if not any(s['name']==name and s['product']==row['product'] for s in
               scan.cultivar_seeds({ref['paragraph']:ref['text']},src,excluded)):
        return
    if not (scan.DISTINCT.search(ref['text']) or scan.MEASURE.search(ref['text'])):
        return
    if not all(name in facts[r]['text'] for r in ('果园原段','试种原文')):
        return
    yield '科研品种追查',row['id'],facts['试种原文'],ref

def decision(row,docs,today,web):
    proofs=row['proofs']
    if excluded(row['product']) or excluded(row.get('variety')) or any(
            excluded(p['text']) for p in proofs if p['role'] in ('基地与主体','主体与产地','商品','品质描述','获奖果园','采收信号','采收线索','报道风味')):
        return OUT,None
    if row.get('stage')=='暂缓' or any(p['role']=='供货限制' for p in proofs):
        return EXPIRED,None
    if not row.get('owner') or not row.get('geo',{}).get('ok') or (not web and row.get('level') not in ('门牌','村','乡镇')):
        return PLACE,None
    if web and any('主体对应' in r or '未在同段' in r or '区县不一致' in r for r in row['reasons']):
        return PLACE,None
    reason=WEAK
    paths=list(proof_signals(row))
    if web and not paths:
        paths.extend(linked_research(row,docs,today))
    for kind,src,p,paired in paths:
        doc=docs.get(src,{})
        if not doc.get('url') or not doc.get('published'):
            reason=SOURCE
            continue
        if web:
            if (doc.get('status')!='已读正文' or not doc.get('dateOk') or not doc.get('titleOk')
                    or not reliable(doc)):
                reason=SOURCE
                continue
        elif doc.get('status')!='lead' or row.get('rank',2)>=2:
            reason=SOURCE
            continue
        award=kind=='评比获奖'
        if not award and not any(q['role'] in ('采收线索','采收信号','本季采摘') and q.get('source',src)==src for q in proofs):
            reason=EXPIRED
            continue
        stamp=date.fromisoformat(doc['published'])
        end=stamp+timedelta(days=30 if award else 14)
        if not stamp<=today<=end:
            reason=EXPIRED
            continue
        if kind in ADVICE:
            summary=ADVICE[kind]
        elif award:
            summary='同园参评样品获奖，原文载明得分和评审项目。仅供核样，须确认当季可发批次。'
        else:
            summary='报道明确该园的分选方式、甜度及规格。请核对特定等级和普通出货箱。'
        return '',dict(kind=kind,source=src,paragraph=p['paragraph'],criteria=paired['paragraph'] if paired else None,
                       criteriaSource=paired.get('source',src) if paired else None,
                       asOf=stamp.isoformat(),validThrough=end.isoformat(),summary=summary)
    return reason,None

def product(row,docs,web,today=None):
    ev=[]
    tag=row['premium']
    roles={'科研试种':'选育与品种风味','科研品种追查':'同名品种风味参考',
           '田间试吃与栽培':'现场试吃风味','产地实测与风味':'实测与风味','果园分级':'品质分级','评比获奖':'评比样品'}
    for p in row['proofs']:
        d=docs[p.get('source',row['id'])]
        # Identical passages can prove the orchard, harvest and quality at once.
        # Keep each original paragraph once in the buyer's view, with explicit links.
        existing=next((r for r in ev if r['paragraph']==p['paragraph'] and r['url']==d['url']
                       and (p['text'] in r['text'] or r['text'] in p['text'])),None)
        if existing:
            if len(p['text'])>len(existing['text']):
                existing['text']=p['text']
            if p['role'] in ('试种原文','种植细节','评审项目','试种情况'):
                existing['role']=p['role']
            continue
        ev.append(dict(role=p['role'],paragraph=p['paragraph'],text=p['text'],title=d['title'],
                       url=d['url'],date=d.get('published',''),source=d.get('site') or urlsplit(d['url']).hostname))
    primary=next((v for v in ev if v['paragraph']==tag['paragraph'] and v['url']==docs[tag['source']]['url']),None)
    if primary:
        primary['role']='试种原文' if tag['kind']=='科研品种追查' else roles[tag['kind']]
        ev.insert(0,ev.pop(ev.index(primary)))
    for entry in ev:
        if entry['role']=='同名品种研究':
            entry['role']=roles['科研品种追查']
    name=row['product']
    variety=row.get('variety','')
    city=row['geo'].get('city','')
    address=row.get('address') or row['geo'].get('address') or row.get('location')
    ident=[row['owner'],name,variety,row['province'],row['district'],address]
    code=sha256(json.dumps(ident,ensure_ascii=False).encode()).hexdigest()[:20]
    ref=sha256(json.dumps(ev,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:20]
    sub='柑橘' if re.search('柑|橙|橘|桔|柚|柠檬|红美人|爱媛',name) else name
    out=dict(id='fruit-'+code,name=name,goods=name,category='水果',sub=sub,alias=variety,
                varieties=[variety] if variety and '、' not in variety and any(
                    variety in v['text'] and row['owner'] in v['text'] for v in ev) else [],
                origin=' · '.join(filter(None,[row['province'],city,row['district']])),province=row['province'],
                owner=row['owner'],address=address,stage='小批核样' if tag['kind'].startswith('科研') else row['stage'],ref=ref,evidence=ev,
                advice=tag['summary']+(' '.join(row['reasons']) if web else ''),
                quality=dict(basis=tag['kind']+'，到货批次未测'),premium=tag)
    buyer_evidence.initialize(out,row,today or date.fromisoformat(tag['asOf']))
    return out

def investigate(row,reason,docs,today,web):
    if reason in (SOURCE,OUT) or row['stage']=='暂缓' or not row['owner'] or '待核' in row['owner']:
        return
    if web and any('区县不一致' in s for s in row.get('reasons',[])):
        return
    if any(p['role']=='供货限制' for p in row['proofs']):
        return
    for p in row['proofs']:
        role=p['role']
        src=docs.get(p.get('source',row['id']),{})
        if (not src.get('published') or not src.get('url') or excluded(p['text']) or
                not 0<=(today-date.fromisoformat(src['published'])).days<=45):
            continue
        if web and (not reliable(src) or src.get('status')!='已读正文' or not src.get('titleOk') or not src.get('dateOk')):
            continue
        if role in ('送样单位','展会样品','评比样品') and not row['geo']['ok']:
            need='核对获奖送样方对应的种植村、果园及当季批次'
        elif role in ('试种原文','育种与性状','种植细节','渠道记录','实测与口感'):
            need='补查同园采摘日期、品种及具体口感或检测记录'
        elif role in ('现场试吃','报道风味','品质描述') and scan.dimensions(p['text'])>=3 and scan.TASTING.search(p['text']):
            need='复核当前采收与同园栽培方式，不能只靠试吃描述'
        elif role in ('果园原段','基地与主体') and row.get('variety') and scan.DISTINCT.search(row['variety']):
            need='追查特色品种的性状和同园当季试吃记录'
        else:
            continue
        return dict(owner=row['owner'],product=row['product'],variety=row.get('variety',''),reason=reason,
                    check=need,url=src['url'],published=src['published'],paragraph=p['paragraph'],role=role)

def screen(data,today=None):
    """Return a filtered copy. Archive logs remain separate from the buyer's product list."""
    web='docs' in data
    today=today or date.fromisoformat(data['asOf' if web else 'referenceDate'])
    docs={s['id']:s for s in data['docs' if web else 'items']}
    rows=[]
    reasons=Counter()
    prior=data.get('screening',{})
    pending=list(data.get('investigations',[])) if prior.get('version')==VERSION else []
    rejected=list(data.get('rejected',[]))
    for row in data['targets']:
        reason,tag=decision(row,docs,today,web)
        if reason:
            reasons[reason]+=1
            check=investigate(row,reason,docs,today,web)
            if check and check not in pending:
                pending.append(check)
            if web:
                rejected.append(dict(id=row['id'],reason=('待追查 · '+check['check']) if check else '高端选品未通过 · '+reason))
            continue
        chosen=dict(row,premium=tag)
        if tag['kind'] in ADVICE:
            chosen['warning']=tag['summary']
            if not web:
                chosen['stage']='小批核样' if tag['kind']=='科研试种' else '先问样品'
                chosen['basis']=tag['kind']
        rows.append(chosen)
    if prior.get('version')==VERSION:
        reasons.update(prior['excluded'])
    products=[product(r,docs,web,today) for r in rows]
    summary=dict(version=VERSION,reviewed=len(rows)+sum(reasons.values()),accepted=len(rows),excluded=dict(reasons),paths=dict(Counter(r["premium"]["kind"] for r in rows)))
    out=dict(data,targets=rows,products=products,screening=summary,investigations=pending,demo=False,
             label='高端水果 · '+('联网检索' if web else '公开栏目'))
    if web:
        out['rejected']=rejected
        out['stats']=dict(data['stats'],candidates=len(rows),ask=sum(t['stage']=='先问样' for t in rows))
    return out
