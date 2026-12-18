"""Use published directory links to locate the ministry's individual, public product cards."""
from __future__ import annotations
import time, subprocess, os, shutil, base64, json, re, sys
from urllib.parse import urlsplit,urljoin
from datetime import date
from collections import defaultdict, Counter
from local_feeds import HOME, CACHE, ROOT, clock, save, load, document, decode, digest, norm, cached_articles
from local_merge import classify, digest_feeds, BASE, UPDATE, validate, NAMES
from harvest_details import period
from harvest import D,SENSITIVE
from food_measures import measure_tables
CARDS=HOME/'商品卡片'
INDEX_URL='https://www.xuguoping.net/mingteyouxinnongchanpin/'
PUBLIC_INDEX=CARDS/'目录.json.gz'
LINK=re.compile(r'https://www\.xuguoping\.net/mingteyouxinnongchanpin/[\w-]+\.html?$',re.ASCII)
CERT=re.compile(r'https?://mtyx\.aqsc\.org/Home/Tpsj/index\?id=[A-Za-z0-9+%_/=-]{5,128}$',re.I)
def read(u,timeout=24):
    if u!=INDEX_URL and not LINK.fullmatch(u) and not CERT.fullmatch(u):raise ValueError('不是公开目录或单品资料')
    curl=(os.environ.get('SystemRoot','C:/Windows')+'/System32/curl.exe') if os.name=='nt' else shutil.which('curl')
    r=subprocess.run([curl,'-q','--compressed','--connect-timeout','7','--max-time',str(timeout),
        '--max-filesize','6500000','-fsS','--proto','=http,https','--user-agent','Xunxian-Local/1.0 (public agriculture information)','--url',u],
        capture_output=True,timeout=timeout+4,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    # Schannel can fail during the handshake on otherwise readable public pages.
    # Keep TLS verification, the same address allow-list and the same size limit.
    if r.returncode==35:
        import urllib.request
        class FixedSource(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args):return None
        req=urllib.request.Request(u,headers={'User-Agent':'Xunxian-Local/1.0 (public agriculture information)'})
        with urllib.request.build_opener(FixedSource).open(req,timeout=timeout) as response:
            buf=response.read(6500001)
            if len(buf)>6500000:raise ValueError('资料超限')
            return decode(buf)
    if r.returncode:raise OSError(r.stderr.decode('utf8','ignore')[:84] or str(r.returncode))
    return decode(r.stdout)
def public_index(raw):
    # Only the published data for the site's public table. Never execute remote scripts.
    match=re.search(r"var DI\s*=\s*JSON\.parse\([^;]{0,140}atob\('([A-Za-z0-9+/=]+)'\)",raw)
    if not match:raise ValueError('公开目录格式已变')
    data=json.loads(base64.b64decode(match[1],validate=True).decode('utf-8'))
    items=[]
    for row in data:
        n,u,code=map(lambda k:norm(row.get(k)),('n','u','cert'))
        if LINK.fullmatch(u) and 2<=len(n)<=36 and re.fullmatch('CAQS-MTYX-[0-9]{7,12}',code):
            items.append([n,u,code])
    if len(items)<100:raise ValueError('目录返回不完整')
    return items

def parse_card(page,url,expected=None):
    if not CERT.fullmatch(url):raise ValueError('非产品来源')
    doc=document(page)
    fields={};sugars=[];measured=None;reports=0;sample=defaultdict(list)
    for tr in doc.xpath('//tr'):
        parts=[norm(x.text_content()).replace('\u3000','') for x in tr.xpath('./td|./th')]
        if parts and parts[0].strip(' :：')=='报告日期':
            reports+=1
            measured=None
        for i in range(0,len(parts)-1,2):
            k=parts[i].strip(' :：')
            if reports and k in ('报告日期','收样日期','样品名称','样品品种','样品状态','样品外在特征描述'):
                sample[k].append(parts[i+1])
            if k in ('证书编号','颁证日期','产品名称','产品类别','品种名称','收获时间','主要产地','产品外在特征','有效日期'):
                fields.setdefault(k,parts[i+1])
        if '实测值' in parts:measured=parts.index('实测值');continue
        if measured is None or len(parts)<=measured or not parts:continue
        label=parts[0].replace(' ','')
        match=re.fullmatch(r'(可溶性固形物|可溶性糖|总糖|总酸|可滴定酸|含糖量)[(（](%|％|g/100g|g/kg)[)）]',label)
        if match and re.fullmatch(r'\d{1,3}(?:\.\d{1,4})?',parts[measured]):
            val=parts[measured];unit=match[2].replace('％','%')
            if unit in ('%','g/100g') and float(val)>100:continue
            sugars.append(match[1]+val+unit)
    # A front-table value cannot stand in for each separately assayed cultivar.
    if reports>1:sugars.clear()
    n=fields.get('产品名称','').replace(' ','')
    number=fields.get('证书编号','').replace(' ','')
    if not n or not re.fullmatch(r'CAQS-MTYX-\d{7,12}',number) or (expected and [n,number]!=list(expected)):
        raise ValueError('证书编号或名称不一致')
    desc=fields.get('产品外在特征','')
    result=dict(name=n,cert=number,date=fields.get('颁证日期','')[:10],url=url,group=fields.get('产品类别',''),
        varieties=fields.get('品种名称','')[:170],region=fields.get('主要产地','')[:520],harvest=fields.get('收获时间','')[:280],
        desc=desc[:780],sugar=sugars[:3],validTo=fields.get('有效日期','')[:10],nutrition=measure_tables(doc,n))
    if reports==1 and not traits(desc).get('taste'):
        hit=single_sample(sample,n,result['varieties'])
        if hit:result['sampleTaste']=hit
    from card_comparison import from_document
    comparison=from_document(result,doc)
    if comparison:result['comparison']=comparison
    return result

def single_sample(meta,name,listed):
    """One unambiguous report can supply a missing sensory observation."""
    def single(key):
        values=meta.get(key,[])
        return values[0].strip() if len(values)==1 else ''
    def stamp(key):
        m=re.fullmatch(r'(\d{4})[年./-](\d{1,2})[月./-](\d{1,2})日?',single(key))
        try:return date(*map(int,m.groups())).isoformat() if m else ''
        except ValueError:return ''
    if single('样品名称')!=name or any(len(v)>1 for v in meta.values()):return
    day,taken=stamp('报告日期'),stamp('收样日期')
    if not taken or not taken<=day<=clock()[:10]:return
    v=single('样品品种')
    if not v or not listed or v!=listed or len(v)>38 or re.search(r'[，、；,;/]|不详|未填|多个|混合|等$|^无$',v):return
    if not single('样品状态'):return
    desc=single('样品外在特征描述')
    if re.search('羊绒|被毛|药效|饲用|衣料|花期|幼苗|分别|品系|参照|对照|相比|比其他',desc):return
    taste=traits(desc).get('taste','')
    if not taste or len(taste)>45 or SENSITIVE.search(taste+v) or re.search(r'[<>]|\d|口感好$|口感佳$|风味佳$',taste):return
    return dict(value=taste,variety=v,date=day,collected=taken)

RELATED={
    '三文鱼':'大西洋鲑 大西洋鲑鱼','全麦粉':'小麦','小麦粉':'小麦','荞麦粉':'荞麦','花生油':'花生',
    '山茶油':'油茶 油茶籽','菜籽油':'油菜籽 油菜','八角':'八角茴香','娃娃菜':'普通白菜 大白菜',
    '海鲜菇':'斑玉蕈 真姬菇','生菜':'莴苣 叶用莴苣','紫甘蓝':'结球甘蓝 甘蓝','红豆':'粮用赤豆 赤豆 红小豆',
    '胡椒':'白胡椒 黑胡椒','豌豆':'粮用豌豆 菜用豌豆','鲳鱼':'鲳鲹 卵形鲳鲹',
    '奶粉':'奶制品 乳制品','水牛奶':'生鲜牛乳 水牛乳','牛奶':'生鲜牛乳 鲜牛乳','羊奶':'生鲜羊乳 山羊乳',
    '单丛':'乌龙茶','铁观音':'乌龙茶','岩茶':'乌龙茶','春笋':'竹笋','冬笋':'竹笋',
    '龙井':'绿茶','毛峰':'绿茶','碧螺春':'绿茶','小种红茶':'红茶','工夫红茶':'红茶',
    '油桃':'桃','蟠桃':'桃','冬枣':'枣 鲜枣','鲜枣':'枣','枣干':'枣','甜瓜':'厚皮甜瓜 薄皮甜瓜',
    '哈密瓜':'厚皮甜瓜 甜瓜','橙子':'柑橘 甜橙','橘子':'柑橘 宽皮柑橘','杂柑':'柑橘','柚子':'柑橘 柚',
    '金桔':'金柑 柑橘','提子':'葡萄','车厘子':'樱桃 甜樱桃','木瓜':'番木瓜','西梅':'欧洲李',
    '山羊肉':'山羊','绵羊肉':'绵羊','黄牛肉':'牛 黄牛 肉牛','牦牛肉':'牦牛','鸡肉':'鸡 肉鸡',
    '黑猪肉':'猪 生猪 肉猪','白猪肉':'猪 生猪 肉猪','土猪肉':'猪 生猪 肉猪','鸭肉':'鸭 肉鸭','鹅肉':'鹅 肉鹅',
    '花胶':'鮸鱼 黄唇鱼','鸡蛋':'鲜鸡蛋','木耳':'黑木耳','银耳':'白木耳','青菜':'普通白菜 上海青',
    '番茄':'樱桃番茄 普通番茄','杏干':'杏','巴旦木':'扁桃 巴旦杏','板栗':'栗','核桃':'普通核桃',
}
# A broader official category is only used together with the specific product suffix.
for _key,_labels in {
    '酸奶':'奶制品','奶酪':'奶制品','黄油':'奶制品','牛奶':'奶制品','双孢菇':'双孢蘑菇',
    '火腿':'肉制品 猪肉','香肠':'肉制品','腊肉':'肉制品 猪肉','黑猪肉':'猪肉','白猪肉':'猪肉',
    '豆腐':'豆制品','豆皮':'豆制品','豆干':'豆制品','腐竹':'豆制品','咸鸭蛋':'蛋制品',
    '松花蛋':'蛋制品','鲢鱼':'鲢','鳙鱼':'鳙','鲫鱼':'鲫','鲤鱼':'鲤','黑鱼':'鳢','鲍鱼':'鲍',
    '鳜鱼':'鳜','鮰鱼':'鮰','蛤蜊':'蛤','甲鱼':'鳖','小龙虾':'克氏原螯虾','蛏子':'蛏',
    '茉莉花茶':'再加工茶叶','菊花茶':'饮用菊花','香米':'籼米 大米','柿饼':'果干 柿',
    '牦牛肉':'牛肉 肉牛','绵羊肉':'肉羊 羊肉','鸡肉':'活鸡','鹅肉':'活鹅','鸭肉':'活鸭',
    '亚麻籽油':'亚麻籽','乳鸽':'鸽肉','开心果':'阿月浑子','甜椒':'辣椒','杂柑':'柑桔',
    '金桔':'柑桔','橘子':'柑桔','橙子':'柑桔','枣干':'干枣','陈皮':'柑桔','河虾':'沼虾',
}.items():RELATED[_key]=(RELATED.get(_key,'')+' '+_labels).strip()
IDENTIFIED={('潜江龙虾','克氏原螯虾'):'小龙虾',('南海桂花鱼','鳜'):'鳜鱼',('平湖双孢蘑菇','双孢蘑菇'):'双孢菇',
    ('南康荷包茄','茄子'):'茄子',('平乡县贡白菜','大白菜'):'大白菜',('旌阳叉尾鮰','鮰'):'鮰鱼',
    ('大罗黄花','黄花菜'):'黄花菜',('永宁香芹','香芹菜'):'芹菜',('东港杂色蛤','蛤'):'蛤蜊'}
IDENTIFIED.update({
    ('阜南芡实','芡'):'芡实',('武胜鲈鱼','鲈（淡水养殖）'):'鲈鱼',('曲周圆茄','茄子'):'茄子',
    ('集安趴参','人参'):'人参',('明溪淮山','山药'):'山药',('双牌虎爪姜','姜'):'姜',('耿马茶花鸡','鸡肉'):'鸡肉',
    ('万宁东星斑','石斑鱼'):'石斑鱼',('上思香糯','糯米'):'糯米',('海阳软枣猕猴桃','猕猴桃'):'软枣猕猴桃',
    ('云县凤梨释迦','释迦果'):'释迦',('七里海河蟹','绒螯蟹'):'大闸蟹',('洪蓝青梅','梅'):'青梅',
    ('肥西甜柿','柿'):'柿子',('潜山桑葚','桑葚（椹）'):'桑葚',('梁园桑葚','桑葚（椹）'):'桑葚',
    ('永定六月红早熟芋','芋'):'芋头',('安丘大黄芽白菜','大白菜'):'大白菜',('衡阳台源乌莲','莲子'):'莲子',
    ('沧山黑山羊','羊肉'):'山羊肉',('岑溪黑山羊','肉羊'):'山羊肉'
})
def group_of(n,label):
    if not n or any(t in n for t in ('杨桃','酒厂','油橄榄','麻鲢鱼','苹果醋','饮料','种苗','苗木','药材','饲料')):return None
    if n.endswith(('盐皮蛋','干豆腐','奶豆腐','奶豆腐干')):return None
    if n=='中江土黑猪' and label in ('生猪','猪肉'):return '土猪肉'
    if (n,label) in IDENTIFIED:return IDENTIFIED[n,label]
    g=classify(n)
    if not g or not label:return None
    if label=='甘蔗' and g=='糖' and n.endswith(('红糖','蔗糖')):return g
    if label==g or label in RELATED.get(g,'').split():return g
    if label in NAMES:return None
    if len(label)>=2 and (n.endswith(label) or classify('登记'+label)==g):return g

def traits(desc):
    facts={}
    # Do not combine properties from descriptions comparing breeds, grades or processing methods.
    if not re.search(r'分别|分为|对比|优于|相比|(?:品种|类型)[一二三123]|[一二三四五六两]个品种|其他品种',desc):
        bits=[x.strip(' （）：:、') for x in re.split('[，,。；;\\n]',desc)]
        bits=[v for v in bits if 2<=len(v)<=31 and not re.search('无异味|营养|最[佳高]|功效|作用|免疫|防治|富含|疾病|保健|疗效|降低|食疗|药用|血糖|抗氧化|健康|养生|含有丰富|适合|适宜|生产|没有|方法|提取|有利于|因此|并非|习性|习惯|种植|病虫|激素|要求|产量|抗病|市场|选择|售价|品种|受欢迎|储存方式|达到|肥料|每亩|叶片上|病害|有害|[<>@]|[，的、与和]$',v)]
        for k,pat in [('taste',r'口感|滋味|酸甜|甜酸|味[甜甘鲜香醇美]|微甜|清甜|清香|甜脆|酥脆|爽脆|鲜嫩|鲜甜|鲜美|细嫩|甘甜|香甜|鲜香|芳香|脆嫩|鲜爽|糯香|软糯|肉质[细嫩紧脆]|风味[浓清酸甜鲜]|香气|柔嫩|滑嫩|多汁|汁多|脆甜|回甘|醇厚|入口即|无渣'),
                      ('appearance',r'果形|果实呈|果型|形状|果皮|色泽|果肉呈|果肉为|果色|果面|外形|表皮|外观|果粒呈|果粒为|椭圆形|圆锥形|无核|无籽|颗粒饱满|粒形|形似|扁圆形|叶片呈|球形|呈[红黄褐白绿金橙紫]'),
                      ('spec',r'(?:平均|单|每|净|单个)?(?:果|穗|粒|株|个|只|条|尾|薯|球|瓜|根|荚|块|支|枚|颗|蛋|头)(?:质量|均重|重|重量|鲜重|平均重量|平均重|长|径|直径|横径|纵径|长度)[^\d]{0,6}\d+(?:\.\d+)?(?:[～~—-]\d+(?:\.\d+)?)?(?:千克|g|kg|cm|mm|克|公分|厘米|毫米|公斤|斤)'),
                      ('shipping',r'耐贮|耐储|耐[长途]*运输|不耐运|保鲜期|货架期|冷藏期|常温下.{0,6}天|耐存放')]:
            ok=[v for v in bits if re.search(pat,v,re.I)]
            if k in ('taste','appearance'):ok=[v for v in ok if not re.search(r'动物|血管|花朵|叶柄|雄性|冠形|须根|毛色|背毛|羽毛|树皮|树冠|耳朵|活泼|眼睛|冠幅|公羊|母羊|公鸡|母鸡|羽色|枝条|树形|株高|花瓣|无香|\d',v)]
            if ok:
                good=[v for i,v in enumerate(ok) if not any(v in other for other in ok[:i])]
                facts[k]='，'.join(good[:2 if k in ('taste','appearance') else 1])
        if 'taste' not in facts:
            hits=[s for s in bits if not re.search(r'\d|无香|无酸|手搓|触感|外观|表面|枝|冠|花瓣|树|闻不到|无味|无异|无明显|要求',s) and
                re.search('有[^，。]{1,9}香味|散发[^，。]{0,6}香|香味[浓醇清]|酸味[浓强]|麻味|粉糯|有弹性|入口[即醇]|肉质[较松软硬]|酥松|麦香|栗香|豆香|肉香|鲜味|茶香|奶香|果香[浓清]|咸香|浓醇|香醇|甜味[明显突出浓]|酸而不涩',s)]
            if hits:facts['taste']='，'.join(hits[:2])
    return facts

def harvest_months(raw):
    # Only this registry column carries an implicit month unit. Never treat
    # unqualified numbers in ordinary articles or a lifespan as calendar dates.
    s=re.split('[。]|最佳|品质期',raw)[0].strip(' ，,；;')
    if re.search('预计|预测|拟于|收获后|贮藏|移栽|栽种|休渔|禁捕|建议|不宜',s):return ''
    if re.search('[；;]',s):
        parts=[harvest_months(x) for x in re.split('[；;]',s) if x.strip()]
        joined='、'.join(parts)
        return joined if parts and all(parts) and len(joined)<=40 and period(joined) else ''
    if s in ('全年','全年产出','全年生产','一年四季','全年均可收获','常年','全年均可采收','全年可采收'):
        return '1月至12月'
    if re.search('播种|定植|休渔|禁|不宜|上市后|月龄|个月|授粉|未成熟|^(?:无|不)',s):return ''
    s=re.sub(r'\s+','',s).replace('月份','月').replace('－','-').replace('下一年','次年')
    s=re.sub(r'^每年(?:的)?|-{2,}',lambda m:'-' if m[0].startswith('-') else '',s)
    s=s.replace('——','—').replace('第二年','次年').replace('翌年','次年')
    month=r'(?:1[0-2]|[1-9])'
    if re.fullmatch(r'[一二三四五六七八九十]{1,2}月[底末][一二三四五六七八九十]{1,2}月初',s):
        nums={a:str(j) for j,a in enumerate('一 二 三 四 五 六 七 八 九 十 十一 十二'.split(),1)}
        s=re.sub('[一二三四五六七八九十]+',lambda m:nums.get(m[0],m[0]),s)
    point=month+r'月(?:[初底末]|[上中下]旬)?'
    if re.fullmatch(point+r'[与和]'+point,s):s=re.sub('[与和]','、',s)
    span=month+r'[-至~～一—]'+month
    if re.fullmatch(span+r'(?:[，,、]'+span+r')*',s):
        s='、'.join(re.sub('[-至~～一—]','月至',v)+'月' for v in re.split('[，,、]',s))
    if re.fullmatch(month+r'[上中下]旬',s):s=s[:-2]+'月'+s[-2:]
    if re.fullmatch(month+r'(?:、'+month+r')+月',s):s=s.replace('、','月、')
    s=re.sub(r'(月(?:底|末))(?='+month+r'月初)',r'\1至',s)
    if re.fullmatch(r'(?:[1-9]|1[0-2])月(?:和?(?:[1-9]|1[0-2])月){1,10}',s):
        s='、'.join(re.findall(r'\d+月',s))
    if not period(s):
        m=re.fullmatch(r'([1-9]|1[0-2])月(?:[1-9]|[12]\d|3[01])日[至到~～—-](次年)?([1-9]|1[0-2])月(?:[1-9]|[12]\d|3[01])日',s)
        if m:s=m[1]+'月'+('至'+(m[2]or '')+m[3]+'月' if m[1]!=m[3] else '')
    return s if '月'in s and len(s)<=40 and period(s) else ''

def card_fact(r):
    n=r['name'];g=group_of(n,r['group'])
    if g not in NAMES:return
    facts={}
    region=r['region']
    if not re.search('地址|联系人|电话|邮编|公司|合作社|[<>]|\\d{5}',region) and len(region)>2:
        value=re.split(r'[，,。;；]|共\d+个',region)[0].strip()
        if len(value)>56:
            cut=[i for i,c in enumerate(value[:54]) if c in '区县镇乡村市']
            value=value[:cut[-1]+1] if cut else ''
        if 2<len(value)<=56 and re.search('省|区|盟|市|县|镇|乡|村|旗|街道',value) and not value.endswith(('及','、','的','和')):
            facts['origin']=value+('等' if len(region.strip('。'))>len(value) and not value.endswith('等') else '')
    season=harvest_months(r['harvest'])
    if season:facts['season']=season
    desc=r['desc']
    facts.update(traits(desc))
    if r['sugar']:facts['sugar']='，'.join(dict.fromkeys(r['sugar']))
    if not facts:return
    row=dict(id='',goods=g,name=n,url=r['url'],date=r['date'],title=n+' · 农产品质量安全中心 '+r['cert'],facts=facts,
             scope='颁证日见日期，实测值限登记样本，收获期可指原料')
    if season and r['harvest']!=season and re.fullmatch(r'[\u4e00-\u9fff0-9至（） ，。~～—－\-、]{1,46}',r['harvest']):
        row['scope']+='。收获时间原文为「'+r['harvest']+'」，不代表实时供应。'
    varieties=r.get('varieties','').strip('。 ')
    if (varieties not in ('无','其他','不详','暂无','未填写','无品种',n,g) and
        re.fullmatch(r'[\w·.、，,（）() -]{1,90}',varieties) and not re.search(r'公司|合作社|基地|联系|手机|地址|\d{7}',varieties)):
        row['registered']=varieties
    if validate(row):return None
    sample=r.get('sampleTaste')
    if sample and not facts.get('taste') and sample['variety']==varieties:
        extra=dict(row,facts=dict(facts,taste=sample['value']),
                   scope=row['scope']+'。风味限'+sample['date']+'鉴定报告的'+varieties+'样品。')
        if not validate(extra):return extra
    return row


STATE=CARDS/'任务记录.json.gz'
PAUSE=HOME/'暂停.flag'

def exclusions(articles):
    excluded=set()
    for a in articles:
        if a['topic']=='注销':
            for row in a['rows']:
                excluded.update(re.sub(r'\s+','',k) for k in row[3:5] if k)
    return excluded

def plan(index, state, articles, old, now=None, *, gaps=None):
    """Rotate through goods. Check incomplete known cards before new or complete ones."""
    now=time.time() if now is None else now
    blocked=exclusions(articles)
    waiting=defaultdict(list)
    sizes=Counter(g for g,_ in old)
    codes=defaultdict(set)
    for a in articles:
        if a['topic']=='名录':
            for r in a['rows']:
                if r[3]:codes[re.sub(r'\s+','',r[3])].add(re.sub(r'\s+','',r[4]))
    visited=set();count=Counter()
    for n,url,k in index:
        if k in visited:continue
        visited.add(k)
        if n in blocked or k in blocked or (k in codes and n not in codes[k]):
            count['conflict']+=1;continue
        g=classify(n)
        if not g:count['unassigned']+=1;continue
        count['eligible']+=1
        prev=state.get(k,{})
        if prev.get('next',0)>now:continue
        waiting[g].append((n,url,k))
    def rank(g,t):
        key=g,t[0]
        if gaps is None:return (0 if key in old else 1,-int(t[2].split('-')[-1]))
        missing=gaps.get(key)
        # One-field gaps first, then empty cards, then partial and new profiles.
        tier={1:0,5:1,4:2,3:2,2:2,None:3,0:4}[missing]
        return tier,-int(t[2].split('-')[-1])
    for g,v in waiting.items():
        v.sort(key=lambda t:rank(g,t))
    queue=[]
    groups=sorted(waiting,key=lambda g:(sizes[g],g))
    for i in range(max(map(len,waiting.values()),default=0)):
        queue.extend(waiting[g][i] for g in groups if i<len(waiting[g]))
    # Once, revisit verified links whose older cache did not include nutrient tables.
    queue.sort(key=lambda row:0 if (state.get(row[2],{}).get('card') and 'nutrition' not in state[row[2]]['card'])
               else 1+(rank(classify(row[0]),row)[0] if gaps is not None else 0))
    count['partitions']=len(groups);count['due']=len(queue)
    return queue,count

def step(item,state):
    n,url,code=item
    prev=state.get(code,{})
    info=dict(prev,name=n,link=url,checked=clock())
    try:
        ref=info.get('ref')
        if not ref or not CERT.fullmatch(ref) or prev.get('fails',0)>1:
            doc=document(read(url))
            from card_inbox import directory_names
            info['listedUnits']=directory_names(n,code,norm(doc.xpath('string(//title)')),norm(' '.join(doc.xpath('//body//text()[not(ancestor::style or ancestor::script)]'))))
            refs={v.strip() for v in doc.xpath('//a[@href]/@href') if CERT.fullmatch(v.strip())}
            if len(refs)!=1:raise ValueError('未定位唯一官方资料')
            ref=info['ref']=refs.pop()
        r=parse_card(read(ref),ref,(n,code))
        info.update(card=r,status='已核对' if card_fact(r) else '待判定',fails=0,next=time.time()+30*86400,error='')
    except Exception as exc:
        num=info.get('fails',0)+1
        error=str(exc)[:120]
        delay=86400*7 if isinstance(exc,ValueError) else min(604800,3600*(3**min(num-1,6)))
        info.update(status='待核对' if isinstance(exc,ValueError) else '读取失败',error=error,fails=num,next=time.time()+delay)
    state[code]=info
    save(STATE,state)
    return info

def available(state,articles):
    blocked=exclusions(articles)
    seen=set()
    for code,info in sorted(state.items(),reverse=True):
        card=info.get('card')
        if not card or code in blocked or card['name'] in blocked or card['cert']!=code or card['name']!=info['name']:continue
        item=card_fact(card)
        if item and (item['goods'],item['name']) not in seen:
            seen.add((item['goods'],item['name']))
            yield item
