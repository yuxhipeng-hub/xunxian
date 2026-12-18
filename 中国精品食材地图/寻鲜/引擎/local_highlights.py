"""Provenance-first selection. Rank evidence for sampling, never infer a quality grade."""
import json,re
from collections import Counter,defaultdict
from local_merge import HOME,load,url_ok,SENSITIVE,D
from datetime import date
LABELS={'award':'获奖记录','heritage':'非遗技艺','comparison':'同项对照','craft':'特色工艺','trait':'品种特色','taste':'风味质地','appearance':'辨识特征','sugar':'糖酸指标','shipping':'采后表现','nutrition':'成分指标'}
WEIGHT={'award':9,'heritage':8,'comparison':10,'craft':6,'trait':4,'taste':3,'appearance':1,'sugar':2,'shipping':1,'nutrition':2}
BAD=re.compile(r'抗癌|预防疾病|疗效|保健功效|治愈|降血|增强免疫|补血|减肥|最高级|天花板|全网第一|全国最好|暂无|待补|待查|待核|无资料|https?://|[<>\x00-\x1f]')
SIZE=re.compile(r'单[球瓜穗粒果薯体株颗个]重|平均[果瓜]重|(?:每个|每只|重约|重达|果重|个头重|规格)\s*\d|(?:^|[，,])\d+(?:[.～~—-]\d+)*\s*(?:g|kg|克|千克|公斤|斤)($|/个|左右|[，,])',re.I)
def good(v):
    if not isinstance(v,str) or not 1<len(v)<=160 or BAD.search(v) or SIZE.search(v) or SENSITIVE.search(v):return False
    # Keep concentration denominators, drop pack sizes and sales copy.
    cleaned=re.sub(r'\d+(?:[.]\d+)?\s*(?:克|千克|kg|g)\s*[/／]\s*(?:平方厘米|\d+(?:克|g))','',v)
    if re.search('每100克.*(?:总糖|总酸|维生素|蛋白质)',cleaned):
        cleaned=re.sub(r'(?:多|少|相差)\d+(?:[.]\d+)?克','',cleaned)
    cleaned=re.sub(r'(?:每|[/／])\s*\d+(?:[.]\d+)?\s*(?:克|[kK]?[gG])','',cleaned)
    return not re.search(r'\d\s*(?:斤|公斤|千克|[kK][gG])|\d\s*(?:克|[gG])(?:$|装|左右|一|[，。、])|包邮|促销|营养价值高|营养丰富|品质上乘|新鲜水果|基地直供',cleaned)
def trait(k,v):
    if not good(v) or re.search('特级|分级标准|分级门槛|非实测',v):return False
    if k=='taste':
        return bool(re.search('汁|香|酸|甜|鲜|脆|糯|沙|粉|绵|柔|嫩|辣|清爽|醇|弹|酥|细腻|融|化渣|肥瘦|苦|爽口|回甘|紧实|软滑|滑嫩|无核|无籽|少籽|离核|剥皮',v) and not re.fullmatch('香味|风味|口感|甜度|品质好|果肉|果香|口味|浓香型品种|香味类型|甜味|滋味|香气|味道|果实香味无',v))
    if k=='sugar':return bool(re.search('固形物|总酸|总糖|糖酸比|可滴定酸|固酸比|含糖量|可溶性糖|糖度|折光糖|蔗糖',v) and re.search(r'\d',v))
    if k=='appearance':return bool(re.search('网纹|斑纹|花纹|条纹|虎皮|双色|渐变|五角|星形|半透明|透明|晶莹|紫黑|红肉|红心|黄心|绿肉|紫肉|白肉|粉红|玫瑰色|乳白|无籽|无核|少籽|易剥|皮薄|薄皮|皮可食|可食率|条索|显毫|油润|油花|大理石|层次|菌盖|鳞片|螺旋|螺形|夹心|玉白|琥珀|象牙',v))
    if k=='shipping':return bool(re.search('货架期|可贮藏|常温|保鲜期|可存放|贮藏性|贮藏期',v) and re.search(r'\d+.*(?:天|月|日)',v))
    return False
def valid_signal(r,p):
    return (p and p.get('goods')==r.get('goods') and p.get('name')==r.get('name') and p['id']==r.get('id')
        and r.get('kind') in ('award','heritage','comparison','craft','trait')
        and good(r.get('text')) and r.get('scope') and r.get('title') and url_ok(r.get('url',''))
        and not SENSITIVE.search(' '.join([r['title'],r['scope'],r['url']]))
        and (not r.get('date') or re.fullmatch(r'\d{4}-\d{2}-\d{2}',r['date']) and r['date']<=date.today().isoformat())
        and (r['kind']!='award' or re.search('奖|金牌|银牌|冠军|第一名|擂主|金质|十佳|优胜|评选中获评|获评[一-龥]{1,4}王|评选中获.{1,30}称号|获评.{1,40}年度优秀品种',r['text']))
        and (r['kind']!='heritage' or re.search('技艺|制作|工艺|非遗|酿造|窨制',r['text'])))
def top_cell(panels):
    opts=[]
    for j,panel in enumerate(panels):
        if panel.get('kind')=='品类参考':continue
        for i,(k,v) in enumerate(panel['items']):
            if re.search('特级|分级门槛',k+v):continue
            if not re.search('维生素|胡萝卜素|花青|蛋白|膳食纤维|赖氨酸|番茄红素|脂肪酸|多酚|有机酸|黄酮|含油量|淀粉|果糖|氨基酸|还原糖|辣椒素|硒|钾|铁|钙|镁|锌|糖酸比|固形物|可溶性糖|总糖|粗脂肪|单宁|茶多酚|油酸|酸度|碳水化合物|脂肪|粗纤维|蔗糖|矿物质|胆固醇|总酸|可滴定酸|β-葡聚糖',k):continue
            if re.match(r'^(?:0(?:\.0+)?\s*(?:%|g|mg|克|毫克)|未检出|低于检出)',v):continue
            tier=3 if re.search('维生素|多酚|花青|膳食纤维|胡萝卜素|赖氨酸|黄酮|硒|番茄红素',k) else 2 if re.search('蛋白|钾|铁|钙|镁|锌|脂肪酸',k) else 1
            opts.append((tier,-j,-i,k,v))
    if opts:
        _,j,i,k,v=max(opts)
        return -j,-i,k,v

def build(pp,products,pack):
    index={p['id']:p for p in pp}
    signals=defaultdict(list);blocked=[];notes={};out={}
    for r in pack.get('signals',[]):
        if valid_signal(r,index.get(r.get('id'))):signals[r['id']].append(r)
        else:blocked.append([r.get(k,'') for k in ('goods','name','kind','text','url')])
    for r in pack.get('suspect',[]):
        p=index.get(r['id'])
        if p and (p['name'],p['goods'])==(r['name'],r['goods']) and not p['lead']['dimensions']:
            notes[p['id']]=r['reason']
    for r in pack.get('withdrawn',[]):
        p=index.get(r.get('id'))
        if p and (p['goods'],p['name'])==(r['goods'],r['name']) and url_ok(r['url']):
            notes[p['id']]=r['reason']
    for p in pp:
        m=p['lead'];idx=p['id']
        if m.get('ambiguous') or m.get('otherCard') or idx in notes:continue
        seen=set();rows=[];titles=set()
        def put(kind,v,e,**extra):
            if v in seen or not e or not url_ok(e.get('url','')):return
            seen.add(v);titles.add(kind)
            rows.append(dict(kind=kind,**extra))
        for r in signals[idx]:
            put(r['kind'],r['text'],r,**{k:r.get(k,'') for k in ('title','scope','text','url','date')})
        for k in ('taste','sugar','appearance','shipping'):
            layer=p['layers'].get(k)
            if not layer or not trait(k,layer['value']):continue
            put(k,layer['value'],p['evidence'][layer['index']],field=k)
        panels=products.get(idx,[])
        cell=top_cell(panels)
        if cell:
            j,i,k,v=cell
            if not any(k in s and v in s for s in seen):
                put('nutrition',k+' '+v,panels[j],panel=j,item=i)
        if not rows:continue
        rows.sort(key=lambda row:-WEIGHT[row['kind']])
        # Award, technique and study scopes remain separate. No size, price, publication
        # volume, number of citations, or absolute nutrient concentration earns points.
        first=max([WEIGHT[t] for t in titles if t in ('award','heritage','comparison','craft')],default=0)
        reason=first*10+min(18,sum(WEIGHT[t] for t in titles if t not in ('award','heritage','comparison','craft')))+min(3,len(titles))
        if 'trait' in titles:reason+=8
        if 'nutrition' in titles and any(r['kind']=='实测' for r in panels):reason+=2
        out[idx]=dict(name=p['name'],goods=p['goods'],priority=reason,rows=rows)
    return out,notes,blocked
def export_rows(pp,products,featured):
    for p in pp:
        idx=p['id'];card=featured.get(idx)
        if not card:continue
        for row in card['rows']:
            k=row['kind']
            if 'field' in row:
                layer=p['layers'][row['field']];e=p['evidence'][layer['index']];v=layer['value']
            elif 'panel' in row:
                e=products[idx][row['panel']];v=e['kind']+' · '+' '.join(e['items'][row['item']])
            else:e=row;v=e['text']
            yield [idx,p['category'],p['goods'],p['name'],LABELS[k],v,e.get('scope') or e.get('role',''),e.get('date',''),e.get('title',''),e['url']]
def publish_features(pp,data,export):
    products=data['products']
    pack=load(HOME/'专项核验.json.gz',{})
    from local_cards import STATE,available,cached_articles
    state=load(STATE,{})
    byname={(p['goods'],p['name']):p['id'] for p in pp}
    existing={s['id'] for s in pack.get('signals',[]) if s['kind']=='comparison'}
    for item in available(state,list(cached_articles())):
        code=item['title'].split()[-1]
        card=state.get(code,{}).get('card',{})
        r=card.get('comparison')
        i=byname.get((item['goods'],item['name']))
        if i and i not in existing and r and r['url']==card['url']:
            pack.setdefault('signals',[]).append(dict(r,id=i,goods=item['goods'],name=item['name']))
    out,notes,bad=build(pp,products,pack)
    data['featured']=out;data['focusNotes']=notes
    # An exhibition listing or an approved cultivar only identifies a lead.
    links=defaultdict(list)
    index={p['id']:p for p in pp}
    for r in pack.get('extra',[]):
        if r['id'] not in notes and valid_signal(r,index.get(r['id'])) and r['kind']=='trait':
            links[r['id']].append(r)
    data['focusLinks']=dict(links)
    data['focusIds']=pack.get('ids',[])
    data['revisitIds']=pack.get('revisitIds',[])
    data['deepIds']=pack.get('deepIds',[])
    data['verifiedAliases']=pack.get('verifiedAliases',{})
    from product_quality import attach
    attach(pp,data,export)
    groups=defaultdict(list)
    for p in pp:groups[p['goods']].append(p)
    rows=[]
    columns=('award','heritage','comparison','craft','trait','nutrition')
    for item in D:
        g=item['path'][2]
        keys=[{r['kind']for r in out[p['id']]['rows']} for p in groups[g] if p['id'] in out]
        rows.append([*item['path'],len(groups[g]),len(keys),*[sum(t in a for a in keys) for t in columns]])
    data['stats'].update(withHighlights=len(out),total=len(pp),highlightSections=sum(bool(r[4])for r in rows),signals={k:sum(r[5+j] for r in rows)for j,k in enumerate(columns)},flagged=len(notes),signalRejected=len(bad))
    export('核心卖点',['编号','大类','分区','商品','类型','有依据的卖点','来源范围','日期','标题','来源'],export_rows(pp,products,out))
    export('327分区卖点覆盖',['大类','小类','商品','档案数','有卖点',*[LABELS[k] for k in columns]],rows)
    export('特色待核',['分区','品种','类型','原文','来源'],bad)
