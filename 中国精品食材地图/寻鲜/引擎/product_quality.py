"""Five independent fields. Preserve incomplete and disputed records in the denominator."""
from collections import Counter,defaultdict
import re
from local_merge import HOME,load,url_ok,D,SENSITIVE
from harvest_details import period
from local_highlights import trait
DIMENSIONS=('产地','风味','时令','独立卖点','营养')
NUT=re.compile('蛋白|脂肪|维生素|胡萝卜素|花青|叶酸|膳食纤维|赖氨酸|氨基酸|矿物质|硒|铁|锌|钙|钾|镁|多酚|黄酮|番茄红素|茶多酚|粗纤维|抗坏血酸|油酸|淀粉|碳水化合物|总糖|可溶性糖|可溶糖|还原糖|葡萄糖|果糖|蔗糖|含油量|钠|亚麻酸|不饱和脂肪酸|胆固醇')
NOT_ORIGIN=re.compile(r'试验|示范|观察|引种|种质|选育|原产|育成|适宜|适种|分布|繁育|来源地|栽培期|生育期|^(?:中国|全国|国内|进口|本地|产区)$')
NOT_SEASON=re.compile('播种|定植|花期|授粉|贮藏|种植时间|栽种|移栽|果期仅供|建议种植')
NOT_FOOD=re.compile('酸价|粗蛋白干基产量|单宁|可溶性固形物|硬度|糖酸比|总酸|固酸比')
EXTRA_FILE=HOME/'补充索引'/'核验详情.json.gz'
def completeness(name,layers,highlights,panels,hold):
    if hold:return 0
    loc=layers.get('origin','').strip()
    a=len(loc)>1 and loc!=name and not NOT_ORIGIN.search(loc) and not re.search('选优|用种|种源|原料来源|保护要求列名|适栽|引入',loc)
    t=layers.get('taste','').strip()
    b=bool(t and (trait('taste',t) or re.search('滋味|肉质|质地|口感|风味|清淡|细滑|粉质|溶质|面沙|黏性|粘性',t) and len(t)>=4)) and not re.search('待核|待查|未说明|未提供|未知|无描述',t)
    s=layers.get('season','').removeprefix('时令 · ')
    c=bool(s and not NOT_SEASON.search(s) and period(s) and '月龄' not in s)
    d=any(k in ('award','heritage','comparison','craft','trait','shipping','appearance','sugar')for k in highlights)
    e=any(NUT.search(k) and not NOT_FOOD.search(k) and re.search(r'\d',v) and not re.search('分级门槛|特级|检出限|非实测|未检出',k+v)for k,v in panels)
    return sum(1<<j for j,value in enumerate([a,b,c,d,e])if value)
def attach(pp,data,export):
    supplement=load(EXTRA_FILE,{})
    from card_inbox import agency_rows,STATE,cached_articles,exclusions
    for p,row in agency_rows(load(STATE,{}),exclusions(list(cached_articles())),{(p['goods'],p['name']):p for p in pp}):
        supplement.setdefault(p['id'],dict(goods=p['goods'],name=p['name'],rows=[]))['rows'].append(row)
    masks={};extra={};totals=Counter();matrix=defaultdict(Counter)
    for p in pp:
        i=p['id'];m=p['lead'];g=p['goods']
        held=i in data['focusNotes'] or m.get('ambiguous') or m.get('otherCard')
        v={k:r['value']for k,r in p['layers'].items() if k in ('origin','taste','season') and url_ok(p['evidence'][r['index']]['url'])}
        tags=[r['kind'] for r in data['featured'].get(i,{}).get('rows',[])]
        cells=(pair for r in data['products'].get(i,[]) if r['kind']!='品类参考' for pair in r['items'])
        mask=completeness(p['name'],v,tags,cells,held)
        masks[i]=mask
        for count in (totals,matrix[g]):
            count['total']+=1
            count['all']+=int(mask==31)
            for j,k in enumerate(DIMENSIONS):count[k]+=int(bool(mask&(1<<j)))
        card=supplement.get(i)
        if not card or card.get('name')!=p['name'] or card.get('goods')!=g:continue
        accepted=[]
        for row in card['rows']:
            k,t,scope,title,url=row
            if held and k!='登记复核':continue
            if not url_ok(url) or any(not isinstance(s,str) or len(s)>410 or re.search(r'[\x00-\x1f<>]',s) or SENSITIVE.search(s) for s in row[:4]):continue
            if row not in accepted:accepted.append(row)
        if accepted:extra[i]=accepted
    data['integrity']=masks
    data['depth']=extra
    data['stats'].update(complete=totals['all'],verifiedFields={k:totals[k]for k in DIMENSIONS},withSupplement=len(extra))
    export('五项分区覆盖',['大类','小类','分区','档案总数','五项齐全',*DIMENSIONS],
        ([*d['path'],r['total'],r['all'],*[r[k]for k in DIMENSIONS]]for d in D for r in (matrix[d['path'][2]],)))
    export('逐品缺项',['编号','大类','分区','名称','项目数','尚缺','复核提示'],(
        [p['id'],p['category'],p['goods'],p['name'],v.bit_count(),'、'.join(k for j,k in enumerate(DIMENSIONS)if not v&(1<<j)),data['focusNotes'].get(p['id'],'')]for p in pp for v in (masks[p['id']],)))
