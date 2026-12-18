"""Match explicit origin text to an offline administrative hierarchy, without creating GPS locations."""
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
import gzip,json,re

@lru_cache(1)
def base():
    with gzip.open(Path(__file__).with_name('产区底图.json.gz'),'rt',encoding='utf8') as fp:return json.load(fp)

@lru_cache(1)
def regions():
    tree=base()['frames']
    exact=defaultdict(list)
    short=defaultdict(list)
    names={}
    def branch(key,path):
        for code,name,x,y,shape,level in tree.get(key,()):
            if not name or code in path:continue
            ids=(*path,code)
            names[code]=name
            if name not in ('城区','郊区','市辖区','新区','矿区','市中区','市区','城区街道','县'):
                exact[name].append(ids)
                simple=re.sub(r'(壮族自治区|维吾尔自治区|回族自治区|特别行政区|自治区|自治州|省|地区|市|县|区)$','',name)
                if len(simple)>=2 and simple!=name:short[simple].append(ids)
            branch(code,ids)
    branch('100000',())
    return names,exact,short

@lru_cache(35000)
def resolve(address,province=''):
    # Match only place fields. Never use titles, names, breeding units or sale addresses.
    names,exact,short=regions()
    text=re.sub(r'[\s·]','',address or '')
    if not text:return ()
    p=exact.get(province) or short.get(province) or []
    ids={t[0] for t in p if len(t)==1}
    path=()
    if len(ids)==1:path=(next(iter(ids)),)
    def take(seg,scope=()):
        for j in range(min(len(seg),18),1,-1):
            for source in (exact,short):
                if source is short and not scope and j<len(seg) and seg[j] not in '省市县区州' and not any(len(x)==1 for x in source.get(seg[:j],())):continue
                options=[x for x in source.get(seg[:j],()) if x[:len(scope)]==scope]
                if not options:continue
                if len(options)>1:
                    # Administrative homonyms are safe only at the common level.
                    prefix=min(options,key=len)
                    if any(v[:len(prefix)]!=prefix for v in options):return (),0
                    options=[prefix]
                return options[0],j
        return (),0
    # Multiple protected areas or a list of counties remain at their common level.
    parts=re.split('、|，|；|,|及其|等[0-9一二三四五六七八九十]+个',text)
    a=parts[0]
    first,j=take(a)
    if first and path and first[0]!=path[0]:return ()
    if first:path=first;a=a[j:]
    for _ in range(3):
        if not path or not a:break
        sub,j=take(a,path)
        if not sub or len(sub)<=len(path):break
        path=sub;a=a[j:]
    for other in parts[1:]:
        if not other:continue
        nextpath,_=take(other,path[:1])
        if not nextpath:nextpath,_=take(other)
        if not nextpath:continue
        while path and nextpath[:len(path)]!=path:path=path[:-1]
    return path

@lru_cache(1)
def prefixes():
    result={}
    for code,name,*_ in base()['frames']['100000']:
        short=re.sub(r'(壮族自治区|维吾尔自治区|回族自治区|特别行政区|省|市)$','',name)
        if len(short)>1:result[short]=code
    return result

def region_paths(address,province=''):
    """Keep separate explicit provinces, and use their common depth within a province."""
    if not address:return []
    parts=re.split('、|，|；|,|;',re.sub(r'[\s·]','',address))
    groups={}
    current=None
    for s in parts:
        code=next((v for k,v in prefixes().items() if s.startswith(k)),None)
        if code:current=code
        if current:groups.setdefault(current,[]).append(s)
    if len(groups)>1:
        out=[]
        for code,items in groups.items():
            key=resolve('、'.join(items),regions()[0][code])
            if key and key[0]==code:out.append(key)
        return out
    key=resolve(address,province)
    return [key] if key else []

def attach(data):
    if not data.get('catalogue'):return
    data['regional']=base()
    for p in data['products']:
        p.pop('regionalPath',None)
        p.pop('regionalAlternates',None)
        if not p.get('layers') or (p.get('lead') or {}).get('ambiguous') or (p.get('lead') or {}).get('otherCard'):continue
        paths=region_paths(p.get('origin',''),p.get('province',''))
        if paths:
            p['regionalPath']=list(paths[0])
            if len(paths)>1:p['regionalAlternates']=[list(k) for k in paths[1:]]
