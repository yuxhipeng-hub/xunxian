"""Extract comparable prices only from explicit units, dates, markets and exact product rows."""
from collections import defaultdict
from datetime import date
import re
from buyer_evidence import DIRECTORY
from layer_evidence import passages,PREF,PRICE
from providers import SENSITIVE

def sources(entries,today):
    byname={r['path'][2]:i for i,r in enumerate(DIRECTORY)}
    for i,r in enumerate(DIRECTORY):
        for s in r.get('aliases',[]):
            if len(s)>=2:byname.setdefault(s,i)
    for a,b in {'生姜':'姜','大蒜':'蒜','大葱':'葱','食盐':'盐','白砂糖':'糖','食醋':'醋','桃子':'桃','杏子':'杏'}.items():
        if b in byname:byname[a]=byname[b]
    keys=sorted(byname,key=len,reverse=True)
    pattern=re.compile('|'.join(map(re.escape,[k for k in keys if len(k)>1])))
    offers=defaultdict(lambda:defaultdict(dict))
    price_refs=defaultdict(list)
    audience=[]
    seen=set()
    audiences=set()
    for j in entries:
        if j['layer'] not in ('行情','客群'):continue
        for d in j['docs']:
            if d['url'] in seen:continue
            seen.add(d['url'])
            title=d['title']
            if j['layer']=='客群':
                city=j['query'].split()[0]
                area=('江浙沪','长三角') if city=='江浙沪' else (city,)
                for n,line in passages(d):
                    if (any(s in title+line for s in area) and PREF.search(line) and line[:36] not in audiences
                         and re.search('水果|果品|生鲜|果蔬|鲜果|水产|海鲜|鲜食|鱼类|畜禽|肉类|蔬菜|粮油|食用菌|食品|乳制品|零食|饮品|食材',line+title)
                         and re.search(r'\d+%|调查|问卷|受访|偏好|购买|调研|复购',line)
                         and not re.search('目录|点击|报告下载|客服|股市|研究背景|报告编号|本报告|招标|你点我检|监督抽检',line)):
                        audiences.add(line[:36])
                        audience.append(dict(market=city,category=j['query'].split()[1],title=title,
                          text=line,date=d['date'],url=d['url'],paragraph=n,site=d['site']))
                        break
                continue
            m=re.search(r'(20\d{2})年(\d{1,2})月(\d{1,2})日',title)
            try:day=date(*map(int,m.groups())) if m else None
            except ValueError:continue
            if not day or not 0<=(today-day).days<=45:continue
            body=d['text']
            if re.search('中标|成交公告|采购项目|中标公告',title):continue
            is_moa='农业农村部信息中心' in body and re.search(r'单位[：:]\s*元/公斤',body) and '行情' in title
            standard='铜仁市重点农产品批发市场主要粮油副食品批发价格' in title and '批发价格' in body
            if is_moa:
                market=title[m.end():].split('价格行情')[0].strip()
                nmarket=re.fullmatch(r'全国主要批发市场(.+)',market)
            for n,line in enumerate(body.splitlines(),1):
                if '|' not in line or len(line)>190 or SENSITIVE.search(line):continue
                parts=[s.strip() for s in line.strip('| ').split('|')]
                if is_moa and len(parts)==2 and re.fullmatch(r'\d+(\.\d+)?',parts[1]):
                    food=nmarket[1] if nmarket else parts[0]
                    place=parts[0] if nmarket else market
                    if food not in byname or len(place)<4:continue
                    price=float(parts[1])
                    desc=food+' · 市场大宗均价'
                elif standard and len(parts)==6 and parts[-2] in ('元/斤','元/公斤') and re.fullmatch(r'\d+(\.\d+)?',parts[-1]):
                    food=parts[-3].split('（')[0]
                    if food not in byname:continue
                    price=float(parts[-1])*(2 if parts[-2]=='元/斤' else 1)
                    place='铜仁市重点农产品批发市场'
                    desc=parts[-3]+' · 批发价'
                else:
                    if not re.search(r'元[/／](?:斤|500克|公斤|千克|kg)',line) or not re.search(r'\d\.\d',line):continue
                    for p in parts[:4]:
                        key=re.split(r'[（(]',p)[0]
                        if key in byname and len(price_refs[byname[key]])<3:
                            price_refs[byname[key]].append((d,n,line.strip()))
                    continue
                if 0<price<=10000:
                    offers[byname[food]][place,desc][str(day)]=dict(date=str(day),price=round(price,4),url=d['url'],row=line.strip(),paragraph=n)
            if '|' not in body[:1200]:
                for n,line in passages(d):
                    if '元' not in line or not PRICE.search(line):continue
                    names=set(pattern.findall(line))
                    if len(names)==1:
                        idx=byname[names.pop()]
                        if len(price_refs[idx])<3:price_refs[idx].append((d,n,line))
    markets={}
    for i,options in offers.items():
        market,spec=max(options,key=lambda pair:(len(options[pair]),max(options[pair])))
        quotes=options[market,spec]
        series=[quotes[k] for k in sorted(quotes)]
        markets[i]=dict(spec=spec,source=market,url=series[-1]['url'],series=series)
    return markets,price_refs,audience
