"""Replay official crop registration annexes. Never take a comparison, a cultivation region or a withdrawn record as a product fact."""
import re,json,unicodedata
from pathlib import Path
from collections import defaultdict,Counter
from local_merge import validate,INDEX,CORE
from harvest_details import period
from harvest_extract import clean
from local_feeds import save,load
from urllib.parse import urlsplit
from zipfile import ZipFile
from xml.etree import ElementTree as E

def pages(path):
    with ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist())>400000000:raise ValueError('公告文件大小超出预期')
        for ref in E.fromstring(z.read('Doc_0/Document.xml')).findall('.//{*}Pages/{*}Page'):
            xml=E.fromstring(z.read('Doc_0/'+ref.get('BaseLoc').lstrip('/')))
            text=''.join(el.text or '' for el in xml.findall('.//{*}TextCode'))
            text=re.sub(r'^\s*—\s*\d{1,4}\s*—|—\s*\d{1,4}\s*—\s*$','',text)
            yield re.sub(r'\s+','',text)


CROPS={'马铃薯':'土豆','甘薯':'红薯','谷子':'小米','高粱':'高粱','蚕豆':'蚕豆','豌豆':'豌豆','花生':'花生','向日葵':'瓜子',
       '大白菜':'大白菜','结球甘蓝':'甘蓝','黄瓜':'黄瓜','番茄':'番茄','辣椒':'辣椒','西瓜':'西瓜','甜瓜':'甜瓜','苹果':'苹果','葡萄':'葡萄','香蕉':'香蕉','梨':'梨','桃':'桃'}
CODE=r'GPD[\u4e00-\u9fff（）()]{1,10}?[（(]20\d{2}[）)]\d{6}'
def route(crop,n,t):
    head=t[:65]
    if re.search('观赏|砧木|绿肥|牧草|饲草|青饲|籽用西瓜|青贮|干草专用|饲料专用|纤维型|药用|饲用类型|饲用型|酿酒型|酿酒类型',head):return ''
    if crop=='柑橘':
        for k,g in [('甜橙','橙子'),('宽皮','橘子'),('杂柑','杂柑'),('金柑','金桔'),('柚类','柚子')]:
            if k in head:return g
        return ''
    if crop=='桃':
        if '蟠' in n or '蟠桃' in head:return '蟠桃'
        if '油桃' in n or n.startswith('中油') or '油桃' in head:return '油桃'
    if crop=='向日葵' and '食用' not in head:return ''
    if crop in ('谷子','高粱') and '粮用' not in head:return ''
    if crop in ('番茄','葡萄','马铃薯','甘薯','花生','辣椒','西瓜','黄瓜','梨','苹果') and re.search('淀粉|加工|叶菜|制干|油用|饲用|籽用|酿造|色素',head[:15]) and not re.search('鲜食|食用|兼用',head[:22]):return ''
    if crop=='辣椒' and ('甜椒' in head or '甜椒' in n or '无辣味' in t[:180]):return '甜椒'
    if crop=='甜瓜' and '哈密瓜' in n:return '哈密瓜'
    if crop=='大白菜' and '娃娃菜' in n+head:return '娃娃菜'
    return CROPS.get(crop,'')
def compact(a,n=2):
    return '，'.join(list(dict.fromkeys(a))[:n])
def describe(t,g):
    t=re.split(r'第[一1]生长周期|产量表现|栽培技术|比对照|适宜种植|注意事项|亩产|对照品种|申请者',t,1)[0]
    bits=[w for w in re.split(r'[，。；：,;]',t) if 2<=len(w)<=30 and not re.search('防治|农药|病|菌|栽培|增产|[<>]|对照|减产|损失|亩|施肥|抗性|害虫|产量|播种|栽种|育苗|建议|保存种子',w)]
    def parts(pattern,n=2):
        return compact([w for w in bits if re.fullmatch(pattern,w)],n)
    taste=parts(r'(?:(?:果实|薯块|蒸食|果肉|生食|肉质|食用|熟食|肉|瓜瓤|籽粒)?(?:口感|口味|风味|香味|香气|滋味|辣度|辣味|甜味|化渣性|食味|适口性)[\u4e00-\u9fff、]{1,18}|质地[脆酥松软细嫩粉硬糯沙多汁]{1,7}|汁液[多少中丰富]+|微辣|中辣|无辣味|味[浓淡鲜微中香甜辣]+|[脆酥香清粉甜软酸糯]+[甜脆香糯]|[易较难不]剥皮|离核|无籽|无核|肉质[脆松软细嫩粉硬糯沙多汁]{1,7})',3)
    appear=parts(r'(?:(?:果实|果形|果型|薯块|薯形|瓜形|叶球|籽仁|种皮|籽粒|粒|荚果|果穗|果粒|小米|荚|根茎|果指|瓜条|瓜|球|商品果|瓜瓤|果皮|表皮|薯皮|薯肉|皮色|果面|外叶|果肉|果肉色|浆果|果实颜色|熟果皮|熟果肉|果实形状|籽实)[\u4e00-\u9fff、]{0,11}(?:形|色|球|光滑|扁圆|圆|绿|光亮|橙|红|黄|白|紫|鲜亮|黑|茸毛)|(?:樱桃番茄|普通番茄|灯笼形|长羊角形|牛角形|羊角形|长线形|线形|薄皮型品种|厚皮型品种|深红色|粉色|粉红色|红色|黄色|橙色|紫色|种子数量0个))',3)
    if g not in ('番茄','辣椒','甜椒'):
        appear=compact([s for s in appear.split('，') if s not in ('深红色','粉色','粉红色','红色','黄色','橙色','紫色')],3)
    spec=parts(r'(?:平均|干籽粒|鲜籽粒)?(?:单果|单粒|单瓜|单球净|单株净|单球|单薯|单荚|单穗|百粒|千粒|百果|百仁|果穗|叶球|单根|单个果实|单果平均|平均单果)重(?:量)?(?:约|为)?\d{1,5}(?:\.\d+)?(?:[～~至-]\d+(?:\.\d+)?)?(?:克|千克|公斤|g|kg)(?:左右)?',2)
    if not spec:spec=parts(r'(?:平均)?(?:荚长|果长|瓜长|粒长|果实横径|横径|果实纵径|果指长度|果穗长度|薯长|叶球高度|荚宽|肉厚|果肉厚度|果横径|果纵径|果皮厚度|粒宽)\d{1,4}(?:\.\d+)?(?:[～~至-]\d+(?:\.\d+)?)?(?:厘米|毫米)',2)
    if g in ('豌豆','蚕豆') and re.search('鲜荚|鲜籽粒',t[:18]):
        spec=parts(r'(?:平均)?(?:荚长|荚宽)\d+(?:\.\d+)?厘米',2) or spec
    sugar=parts(r'(?:中心|边部|边|果肉|果实|果汁)?(?:可溶性固形物|可滴定酸|可溶性总糖|可溶性糖|可溶糖|含糖量|总糖|总酸|还原糖|蔗糖)(?:含量)?(?:为)?\d{1,2}(?:\.\d+)?(?:%|％|克/100克|毫克/克|克/升)',3)
    shipping=parts(r'(?:果实贮藏性\d{1,3}天|耐(?:贮|储)(?:运|藏|藏运输)?|[较不]耐[贮储][运藏]|耐运输|货架期(?:约|为)?\d{1,3}天)',1)
    season=parts(r'(?:果实)?(?:成熟期|采收期|成熟时间)(?:在|为)?(?:1[0-2]|[1-9])月(?:初|上旬|中旬|下旬|中下旬|底|末)?',1)
    maturity=parts(r'(?:极|特|中|较)?(?:早|晚|中)熟(?:品种|型品种)?',1) or parts(r'(?:果实发育期|果实生育期|全生育期|成熟期|果实发育天数|从萌芽至浆果成熟需)(?:为|约)?\d{1,3}(?:～\d+)?天(?:左右)?',1)
    facts=dict(taste=taste,appearance=appear,spec=spec,sugar=sugar,shipping=shipping,season=season if period(season) else '',maturity=maturity)
    nut=[]
    for match in re.finditer(r'(?:^|[，。；、,;])((?:籽实|籽仁|子仁|果肉|薯块|鲜薯|薯干|干基|干籽粒|籽粒|果汁|果实)?(?:粗蛋白质?|蛋白质|维生素[ACBE]\d*|胡萝卜素|番茄红素|番茄素|花青素|花青苷|多酚|粗纤维|膳食纤维|还原糖|蔗糖|总糖|可溶性糖|可溶糖|淀粉|总淀粉|粗淀粉|粗脂肪|脂肪|水分|钙|钾|铁|硒|辣椒素|赖氨酸|单宁|含油量))(?:含量|含量为)?(\d{1,5}(?:\.\d{1,8})?)(%|％|(?:μg|mg|g|毫克|微克|克)/(?:100)?(?:克|千克|g|kg|毫升|升|mL|L))(?=[，。；、,;]|$)',t,re.I):
        key,x,u=match.groups()
        if key[-1:] in '1234567890' and '维生素' in key:continue
        if u in ('%','％','克/100克','g/100g') and float(x)>100:continue
        if ('维生素C' in key and float(x)>{'毫克/克':7,'毫克/100克':600,'毫克/千克':6000,'mg/g':7,'mg/100g':600,'mg/kg':6000}.get(u,-1)):continue
        if u=='毫克/克' and float(x)>1000:continue
        if u=='克/克' and float(x)>1:continue
        nut.append((key,x+('' if u in ('%','％') else ' ')+u.replace('％','%')))
    counts=Counter(k for k,v in nut)
    return {k:v for k,v in facts.items() if v},[[k,v] for k,v in nut if counts[k]==1]

def parse(root):
    urls=load(root/'notices.json');skipped=[];withdrawn=set();rows=[]
    for y in sorted(urls,key=int,reverse=True):
        u=urls[y]
        if urlsplit(u).hostname!='www.moa.gov.cn':continue
        file=next(root.glob(y+'-*.ofd'),None)
        if not file:continue
        txt=file.with_suffix('.txt')
        if not txt.exists():txt.write_text('\f'.join(pages(file)),'utf8')
        t=txt.read_text('utf8').replace('\f','')
        date=re.search(r'/t(\d{4})(\d\d)(\d\d)_',u)
        notice='农业农村部公告第'+y+'号'
        changes=t.rfind('变更登记信息')
        if changes<len(t)//2:changes=len(t)
        end=max(t.rfind('个品种撤销登记信息'),t.rfind('个撤销登记品种目录'))
        if end>len(t)//2:
            withdrawn.update(unicodedata.normalize('NFKC',s) for s in re.findall(CODE,t[end:]))
            t=t[:end]
        for idx,m in enumerate(re.finditer(r'(?:登记编号[：:]|登记号[：:])('+CODE+r')作物种类[：:](.{1,14}?)品种名称[：:](.{1,28}?)申请者[：:]',t),1):
            code,crop,n=m.groups()
            code=unicodedata.normalize('NFKC',code)
            chunk=t[m.end():m.end()+2500].split('登记编号：')[0]
            if not code.startswith('GPD'+crop.replace('（','(').replace('）',')')+'(') and crop not in ('大麦（青稞）','亚麻（胡麻）'):continue
            if chunk.count('特征特性：')!=1:continue
            desc=chunk.split('特征特性：')[1].split('栽培技术')[0]
            g=route(crop,n,desc)
            if not g:
                skipped.append([y,crop,n,code,'非目标用途或无对应分区',u]);continue
            fields,nut=describe(desc,g)
            name=unicodedata.normalize('NFKC',n)
            if not re.fullmatch(r'[\w·()‐-]{2,24}',name) or 'GPD' in name or name==g:
                skipped.append([y,crop,n,code,'名称需复核',u]);continue
            scope=('品种登记' if m.start()<changes else '登记变更')+' · '+code
            usage=re.match('([鲜食粮油干加工用兼菜淀粉青贮、籽荚粒类型专]{2,14}品种)。',desc)
            if usage:scope+=' · '+usage[1]
            if crop in ('豌豆','蚕豆'):scope+='，成分未列干鲜基准'
            if g in ('瓜子','花生','小米'):scope+='，按原始籽粒材料，非加工后测定'
            row=dict(id='',goods=g,name=name,scope=scope+'，限登记材料',url=u,title=notice+' · '+name,date='-'.join(date.groups()),facts=fields,code=code)
            if not fields or validate(row):
                skipped.append([y,crop,n,code,validate(row) or '缺少核心字段',u]);continue
            rows.append((row,nut))
    buckets=defaultdict(set)
    for r,_ in rows:
        if r['code'] not in withdrawn:buckets[r['goods'],clean(r['name'])].add(r['code'])
    seen=set();facts=[];panels=[]
    for r,nut in rows:
        code=r['code']
        if code in withdrawn or len(buckets[r['goods'],clean(r['name'])])>1:
            skipped.append([r['title'].split(' · ')[0],r['goods'],r['name'],code,'公告已撤销' if code in withdrawn else '同名多编号',r['url']]);continue
        if code in seen:continue
        seen.add(code)
        facts.append(r)
        if nut:panels.append(dict({k:r[k] for k in ('goods','name','title','scope','date','url')},kind='品种资料',items=nut,id=''))
    return facts,panels,skipped,withdrawn
