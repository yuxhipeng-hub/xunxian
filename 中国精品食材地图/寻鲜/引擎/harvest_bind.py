"""Source-bound candidates, ordinary references and sample-tested produce are separate."""
import re,json
from collections import Counter,defaultdict
from harvest import D,stamp,SENSITIVE
from harvest_extract import clean,table_rows,results,documents
from harvest_follow import lists,expand_groups,packs
from layer_project import period,bound
from layer_evidence import PROVINCES,FLAVOR

INDEX={p['path'][2]:i for i,p in enumerate(D)}
def route(i,name):
    dept,sub,goods=D[i]['path']
    if goods=='桃' and ('油桃' in name or name.startswith(('中油','沪油'))):return INDEX['油桃']
    if goods=='桃' and '蟠桃' in name:return INDEX['蟠桃']
    if dept=='水果':
        if name.endswith('梨') and len(name)>=3 and name not in ('凤梨','刺梨','鳄梨','香水凤梨','菠萝梨') and goods in ('海棠果','苹果','梨'):return INDEX['梨']
        for n in ('柚子','脐橙','油桃','金桔','猕猴桃','蓝莓','草莓','荔枝','柠檬','莲雾','西瓜','甜瓜','哈密瓜','杨梅','石榴','芒果','枇杷','火龙果','番石榴','百香果','菠萝蜜'):
            if name.endswith(n) and n in INDEX and n!=goods and n not in goods and not (n=='石榴' and name.endswith('番石榴')):return INDEX[n]
    return i
def invalid(i,s):
    if not isinstance(s,str) or not (2<=len(s)<=32) or not re.search(r'[\u3400-\u9fffA-Za-z]',s):return '格式'
    if SENSITIVE.search(s) or re.search(r'[<>{}。!?？|，、；\n:/@=]|[①-⑳]|^(?:[+*#\-]|[0-9]+月|[0-9]+[.、])',s):return '非单一名称'
    if re.search(r'发病|病害|程度|收购价|通过|常年|加工成|介绍|该基地|^往|^个|^了解|^选[^育]|^引进|^可以|^会陆续|^涵盖|^采摘|^部分|^先后|^我们|^认可|^品尝|^让更多|^又名|^驯化|和部分|上市|产量|生产|示范|价格|栽种|基地|专家',s):return '疑似描述句'
    goods=D[i]['path'][2]
    if goods+'和' in s or s.count(goods)>1 and len(goods)>1:return '并列名待拆'
    if s in INDEX or s in D[i].get('aliases',[]) or s in PROVINCES or s in ['甜味','其他','品种','无籽','红心','黄心','价格','主要产地','生产规模','Cultivar','农产品','暂无','当地','果园','优质','市场','采摘','基地','试种','品系','产地','产量','产区','主要品种','优良品种','红色','绿色','含糖量','可溶性固形物','普通品种','主要性状','鲜食','早熟','晚熟','中熟','早熟品种','主栽品种','产品名称','早熟种','晚熟种','品种名称','优质品种','新品种']:return '目录或泛称'
    if re.search(r'公司|合作社|研究所|实验室|农场$|大学$|农业科学院|示范园$|品种$|系列$|水果$|品种权|^各类|^多个|^早熟$|^其他|^还有|[省市县乡镇村区园]$|^新品$|^生产|科普|百度|产量|分类|产地|特征|主要|管理|品质|栽培技术|^以上',s):return '非具体品种'
    return ''

def raw_evidence(doc):
    return [(k,line.strip(' \t|*#'),clean(line.strip(' \t|*#'))) for k,line in [(0,doc['title']),*enumerate(doc['text'].splitlines(),1)] if line.strip()]

def field_value(x,limit):
    if not isinstance(x,str) or len(x)>limit or SENSITIVE.search(x) or any(t in x for t in '<>。；;|'):return ''
    return x.strip()
def fact(subject,t,parts):
    loc,taste,season,event=[field_value(x,n) for x,n in zip(parts+['']*4,[18,14,18,12])]
    data={}
    if (loc and loc in t and bound(t,subject,loc) and loc not in ('全国','我国','中国','国内','当地')
        and not re.search('、|，|和|主产|当地|全国|等地|及|研究所|特产|[，；]|农科|大学',loc)
        and re.search('种植|产区|盛产|主产|原产|引种|栽培|采收|采摘|上市|种于|出产|果园|收获|特产|产地|基地|产自|产于|原生|生长',t)
        and not re.search('展会|参展|研究所|农科院|大学|市场|选育|培育|博览会|批发',t)):
        if not re.search(r'研究|引进|来自|市场|寄往|出差|销售到|销往|进入|举办|引自|展销',t) and not ('建水县' in loc and '福建' in loc):
            data['origin']=loc
    if taste and taste in t and bound(t,subject,taste) and re.search(r'甜|脆|香|酸|软|沙|嫩|浓|多汁|细腻|爽|蜜|鲜|糯|清|绵|化渣|风味|甘',taste) and taste not in subject:
        data['taste']=taste
    if season and season in t and period(season) and bound(t,subject,season,timed=True) and not re.search(r'年|\d{3,}|播种|开花',season):
        data['season']=season
    if event and event in t and bound(t,subject,event) and re.search('首次|首发|获奖|新品种|试种|选育|观摩|品鉴|金奖|推广|育成|首批|审定|首种|首秀',event):
        data['event']=event
    return data

def source_section(doc,lines,name,parts,known=()):
    n=clean(name)
    best=-1;hit=None
    for k,txt,norm in lines:
        if n not in norm:continue
        for sentence in re.split(r'(?<=[。！？；])',txt):
            if n not in clean(sentence):continue
            if re.search('更多阅读|相关推荐|版权所有|相关链接|免责声明|^https?:|相关阅读',sentence):continue
            pos=sentence.find(name)
            if len(sentence)>285:
                if pos<0:continue
                sentence=sentence[max(0,pos-100):pos+165]
            data=fact(name,sentence,parts) if parts and pos>=0 else {}
            if data:
                # Reject cross-object associations, including multiple cultivar names in one clause.
                rivals=[x for x in known if x!=name and len(x)>1 and x not in name and x in sentence.replace(name,'')]
                if rivals or any(x!=name and name in x and x in sentence for x in known):data={}
            if SENSITIVE.search(sentence):sentence=SENSITIVE.sub('〔已隐去〕',sentence)
            score=10*len(data)+int('event' in data)+2*int(k>0)+min(1,len(sentence)/45)+int(bool(re.search('口感|主产|基地|上市|成熟|果肉|推广|品种|选育|采摘',sentence)))
            if score>best:hit=(k,sentence,data);best=score
        if best>=33:break
    return hit

def source(d,k,t,role):
    return dict(source=d['site'],title=d['title'],date=d['date'],url=d['url'],paragraph=k,text=t,role=role,kind=d['kind'])
def current_signal(event,doc,day):
    try:delta=(day-__import__('datetime').date.fromisoformat(doc['date'][:10])).days
    except (ValueError,TypeError):return False
    return 0<=delta<=365 and bool(re.search('首次|首发|新品种|试种|育成|首批|首秀|首种|审定',event))

def build(h):
    main=documents(h);more=expand_groups(h,main)
    allowed=set(h.ids)
    pending=[];decisions=[];seen_jobs=set();tables=[];rows=defaultdict(list)
    def keep_row(g,i,idx,r):
        if not isinstance(r,list) or len(r)<2 or not isinstance(r[1],str):
            decisions.append([i,'','模型格式错误']);return
        rows[g,i,idx].append((r[1].strip(' \t“”‘’*#'),r[2:6]))
    for i,parts,out in results(h,main):
        ids={item[0] for item in parts}
        seen_jobs.update((i,doc[0]-1) for doc in parts)
        for r in out['rows']:
            if not isinstance(r,list) or not r or not str(r[0]).isdigit() or int(r[0]) not in ids:
                decisions.append([i,'','文档编号无效']);continue
            keep_row(0,i,int(r[0])-1,r)
    for i,docs in main.items():
        for n,d in enumerate(docs):
            if (i,n) not in seen_jobs and not any(d['text']==docs[j]['text'] for a,j in seen_jobs if a==i):
                pending.append([i,d['url'],'该页提取未完成'])
    for refs,pp in packs(more):
        rr=h.v.read('f'+stamp(pp)) or {}
        if not isinstance(rr.get('rows'),list):
            pending.extend([i,more[i][j]['url'],'追查批次未完成'] for i,j in refs);continue
        for r in rr['rows']:
            if not isinstance(r,list) or not r or not str(r[0]).isdigit() or not 1<=int(r[0])<=len(refs):
                decisions.append(['','','追查文档编号无效']);continue
            i,idx=refs[int(r[0])-1];keep_row(1,i,idx,r)
    records=defaultdict(list)
    def add(i,name,d,k,t,f,mode):
        dest=route(i,name)
        if dest not in allowed:
            decisions.append([i,name,'超出本轮范围，待核至'+D[dest]['path'][2],d['url'],k,mode])
            return
        record=dict(index=dest,name=name,cycle=d['cycle'],mode=mode,channel=d['lane'],fields=f,
                    evidence=source(d,k,t,mode),latest=current_signal(f.get('event',''),d,h.day))
        records[dest,clean(name)].append(record)
        decisions.append([i,name,'入库' if dest==i else '转交'+D[dest]['path'][2],d['url'],k,mode])
    for g,group in enumerate([main,more]):
        for i,docs in group.items():
            goods=D[i]['path'][2]
            for idx,d in enumerate(docs):
                candidates=rows[g,i,idx]
                lines=raw_evidence(d)
                # Catalogues with unrelated products must not be assigned wholesale to one query.
                for table in table_rows(d['text']):
                    name=table['name']
                    reason=invalid(i,name)
                    if not reason and not table['role'] and goods not in d['title'] and goods not in name:
                        reason='混合名录待确认分类'
                    if not reason and not table['role'] and re.search(r'(?:毛桃|油桃|黄桃|水蜜桃|白桃){2}|桃(?:毛桃|油桃|黄桃|水蜜桃|白桃)$',name):reason='分级名混排'
                    if not reason and not table['role'] and not any(clean(c)==clean(name) for c,_ in candidates):reason='普通表格待确认'
                    tables.append(dict(**table,i=i,url=d['url'],reason=reason))
                    if reason or table['gap']:pending.append([i,d['url'],reason or '序号跳行'])
                    if reason:continue
                    org=field_value(table['org'],65)
                    t=name+(' · '+table['role']+'：'+org if org else '')
                    add(i,name,d,table['line'],t,dict(org=org,role=table['role']),'名单原行')
                for k,name,t in lists(d['text'],goods):
                    if not invalid(i,name) and not SENSITIVE.search(t) and len(t)<=260:add(i,name,d,k,t,{},'原文列举')
                # Distinct regional labels in cultivar comparisons (a label may contain multiple cultivars).
                for k,txt,_ in lines:
                    if len(txt)>1000 or SENSITIVE.search(txt):continue
                    if '品种' in txt and re.search('对比|比较|差异|主栽',txt):
                        for match in re.finditer('('+ '|'.join(PROVINCES)+r')([红绿黄白紫黑青金香甜早晚大小脆软]{1,2})'+re.escape(goods)+'(?=品种|资源|主栽)',txt):
                            label=match[0]
                            if not invalid(i,label):
                                pos=match.start();add(i,label,d,k,txt[max(0,pos-85):pos+90],{'regional':True},'区域商品名')
                known={name for name,_ in candidates if not invalid(i,name)}
                if d['lane'] in ('图注补漏','品种追查') and '"' in d['q']:
                    term=d['q'].split('"')[1]
                    if term not in known and any(clean(term) in ln[2] for ln in lines):
                        candidates.append((term,[]));known.add(term)
                # Preserve each exhibitor / product pair rather than treating the exhibitor as a grower.
                for n,(k,txt,_) in enumerate(lines):
                    a=re.fullmatch(r'产品名称[：:]\s*([^\s、，]+)',txt)
                    if not a or not n or not re.search('公司|合作社|农场|协会',lines[n-1][1]):continue
                    label=a[1];org=field_value(lines[n-1][1],60)
                    if invalid(i,label) or not org or not any(label in token or token in label for token in known):continue
                    original=next((r for r in known if r==label+goods),label)
                    add(i,original,d,k,org+' · '+txt,dict(org=org,role='参展单位'),'市集展品')
                for name,fields in candidates:
                    reason=invalid(i,name)
                    match=source_section(d,lines,name,fields,known) if not reason else None
                    if match:
                        add(i,name,d,*match,'品种原文')
                    else:
                        decisions.append([i,name if not SENSITIVE.search(name) else '〔已隐去〕',reason or '原文未逐字匹配',d['url']])
    return records,tables,decisions,pending
