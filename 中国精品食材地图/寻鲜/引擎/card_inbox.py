"""A public single-product card inbox. Reconcile names and certificate codes before use."""
from local_cards import *
from local_merge import validate,url_ok
import hashlib
ORG=re.compile(r'[\u3400-\u9fffA-Za-z0-9·（）()]{3,52}(?:有限公司|有限责任公司|股份公司|合作社|合作联社|家庭农场|养殖场|茶厂|牧场|农场|研究所|研究院|种植场|种植园|加工厂|茶场)')
def orgs(values):
    return list(dict.fromkeys(s for s in values if isinstance(s,str) and ORG.fullmatch(s) and not re.search(r'\d{5}|电话|地址|手机|负责人|联系人|公司.+公司',s)))[:10]
def directory_names(n,code,title,text):
    if not title.startswith('【'+n+'】') or set(re.findall(r'CAQS-MTYX-[0-9]{7,12}',text))!={code}:return []
    hits=re.findall(r'主要生产经营单位\s+([^。；\n]{4,510}?)\s+证书编号\s+'+re.escape(code)+r'(?!\d)',text)
    if len(hits)!=1:return []
    return orgs(s.strip() for s in re.split('[、，,]',hits[0]))
def verified_from_cache(state,articles):
    pointer=load(CARDS/'公开资料批次.json',{})
    if not pointer:return 0
    directory=ROOT.parents[2]/'tmp'/'rolling'/pointer['batch']/'articles'
    if not re.fullmatch('[a-zA-Z0-9_-]{1,50}',pointer['batch']) or not directory.is_dir():return 0
    denied=exclusions(articles)
    idx={};codes=defaultdict(set)
    for a in articles:
        if a['topic']=='名录':
            for r in a['rows']:
                if r[3]:codes[re.sub(r'\s+','',r[3])].add(re.sub(r'\s+','',r[4]))
    for n,u,k in load(PUBLIC_INDEX,[]):
        if n in denied or k in denied or (k in codes and n not in codes[k]) or not LINK.fullmatch(u):continue
        idx[n,k]=u
    changed=0
    lookup={u:t for t,u in idx.items()}
    for file in directory.glob('*.json.gz'):
        try:
            if file.stat().st_size>600000:continue
            item=load(file,{})
            if isinstance(item,dict)and item.get('url')in lookup and item.get('text'):
                u=item['url'];n,k=lookup[u]
                names=directory_names(n,k,item['title'],item['text'])
                prev=state.get(k,{})
                if names and not prev.get('card') and not prev.get('listedUnits') and prev.get('name',n)==n and prev.get('link',u)==u:
                    state[k]=dict(prev,name=n,link=u,checked=prev.get('checked',clock()),status=prev.get('status','仅目录线索'),listedUnits=names)
                    changed+=1
                continue
            if not isinstance(item,dict)or not item.get('card'):continue
            c=item['card'];k=c['cert'];n=c['name'];u=c['url']
            if not CERT.fullmatch(u) or u!=item['url'] or (n,k)not in idx or not card_fact(c):continue
            if file.name!=hashlib.sha256(u.encode()).hexdigest()[:28]+'.json.gz':continue
            prev=state.get(k,{})
            if prev and prev['name']!=n:continue
            if prev.get('card')and prev['card']['url']!=u:continue
            data=prev.get('card') or c
            names=orgs(item.get('org',[]))
            if prev.get('card')and (not names or prev.get('organisations')==names):continue
            state[k]=dict(prev,card=data,organisations=names,name=n,link=idx[n,k],ref=u,status='已核对',
                fails=0,error='',checked=clock(),next=time.time()+30*86400)
            changed+=1
        except (ValueError,TypeError,AttributeError,KeyError,OSError,EOFError):continue
    from card_comparison import paired
    for file in (directory.parent/'measured').glob('CAQS-MTYX-*.json.gz'):
        try:
            r=load(file)
            k=r['cert'];c=state.get(k,{}).get('card')
            if (not c or c.get('comparison') or (c['name'],k) not in idx or r['name']!=c['name']
                    or c['url']!=r['url'] or c['cert']!=k or not CERT.fullmatch(c['url'])
                    or group_of(c['name'],c['group'])!=r['goods']):continue
            labs=[p for p in c.get('nutrition',[])if p.get('date')]
            if labs!=r['lab']:continue
            z=paired(c,r['top'],r['bottom'],r['names'],labs)
            if z:
                c['comparison']=z
                changed+=1
        except (ValueError,TypeError,KeyError,OSError,EOFError):continue
    return changed
def agency_rows(state,blocked,pairs):
    for k,info in state.items():
        c=info.get('card')
        if not c and info.get('listedUnits') and k not in blocked and info['name']not in blocked and LINK.fullmatch(info['link']):
            p=pairs.get((classify(info['name']),info['name']))
            units=orgs(info['listedUnits'])
            if p and units:
                yield p,['名录经营单位','、'.join(units[:6]),k+' · 公开目录转录，待核原始登记表。仅供寻访，未核实在售和供货。',info['name']+' · 徐果萍名特优新农产品目录',info['link']]
        names=orgs(info.get('organisations',[]))
        if not c or not names or k in blocked or info['name']in blocked or k!=c['cert']or c['name']!=info['name']or c['url']!=info.get('ref'):continue
        g=group_of(c['name'],c['group'])
        p=pairs.get((g,c['name']))
        if not p:continue
        note=k+' · 登记表所列机构，未确认现售或供货。'
        if re.fullmatch(r'\d{4}-\d\d-\d\d',c.get('date','')):note+='颁证日 '+c['date']+'。'
        yield p,['生产经营单位','、'.join(names)[:400],note,c['name']+' · 农产品质量安全中心',c['url']]
