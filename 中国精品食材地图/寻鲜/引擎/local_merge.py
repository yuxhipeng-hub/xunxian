"""Reproducible, read-through public data layer for the local desktop."""
from collections import Counter,defaultdict
from types import SimpleNamespace
from urllib.parse import urlsplit
from datetime import date
import json,re,os
from local_feeds import HOME,ROOT,load,save,digest,clock,norm
from harvest import D,stamp,SENSITIVE
from harvest_bind import clean,INDEX
from harvest_publish import convert,store_csv,export_details
from harvest_details import summarize,CORE,TITLES,period,PROV
UPDATE=HOME/'公开增补.json.gz'
BASE=ROOT/'公开基础库.json.gz'
BATCH=HOME/'人工核验'
AUDIT=HOME/'核验表'
TITLES.update(registry='名录记录',district='公告县域')
NAMES={d['path'][-1] for d in D}
# 江川大头鱼 is 大头鲤 under its GI annex, not 鳙鱼. Keep it in the separate regional index.
SPECIAL={'乌海葡萄':'葡萄','凤山核桃':'核桃','芍药山核桃':'核桃','连环湖麻鲢鱼':None,'江川大头鱼':None}
ALIAS={
'橙子':'脐橙 甜橙 夏橙 血橙 冰糖橙','橘子':'蜜桔 蜜橘 蜜柑 砂糖桔 砂糖橘 沙糖桔 沙糖橘','杂柑':'耙耙柑 丑柑 不知火 杂交柑','金桔':'金柑 金橘','柚子':'蜜柚 文旦柚 沙田柚 葡萄柚 胡柚 香柚 红柚 白柚 金柚','西梅':'西梅干鲜果','梨':'香梨 雪梨 酥梨 贡梨 砂梨 黄梨 白梨 红梨 秋梨 水晶梨 鸭梨 早酥梨 苹果梨 梨子',
'桃':'水蜜桃 蜜桃 黄桃 雪桃 仙桃 毛桃 冬桃 寿桃 白桃 脆桃 鲜桃 桃子 蟠蜜桃','李子':'蜂糖李 脆李 青脆李 红李 三华李 李果 奈李','杏':'白杏 甜杏 香杏 红杏 鲜杏 金杏 油杏','青梅':'青果梅 梅子','鲜枣':'青枣 鲜食枣 脆枣 鲜枣 长枣','甜瓜':'香瓜 白兰瓜 甜香瓜','葡萄':'鲜食葡萄','菠萝':'凤梨','桑葚':'桑椹 桑果','橄榄':'青橄榄','猕猴桃':'奇异果','释迦':'番荔枝','龙眼':'鲜桂圆',
'土豆':'马铃薯 洋芋','红薯':'地瓜 甘薯 番薯 紫薯 红苕','芋头':'香芋 毛芋 芋艿','番茄':'西红柿 圣女果','秋葵':'黄秋葵','大白菜':'黄芽白 结球白菜','甘蓝':'包菜 卷心菜 圆白菜','西兰花':'青花菜','花椰菜':'菜花','甜椒':'彩椒 青椒 柿子椒','辣椒':'线椒 朝天椒 小米椒 剁椒鲜椒 辣子','莴笋':'莴苣','萝卜':'白萝卜 青萝卜 红萝卜','莲藕':'莲菜 鲜藕 藕带','荸荠':'马蹄','荠菜':'地菜','葱':'小葱 香葱 大葱 分葱','蒜':'大蒜 独头蒜 紫皮蒜','姜':'生姜 大姜 老姜 嫩姜 小黄姜','香菜':'芫荽','香椿':'香椿芽',
'香菇':'花菇','松茸':'松口蘑','金针菇':'金针蘑','黑莓':'黑树莓','木耳':'黑木耳','银耳':'白木耳 雪耳','生蚝':'牡蛎 海蛎 海蛎子','大闸蟹':'河蟹 毛蟹 中华绒螯蟹','青蟹':'锯缘青蟹','鲢鱼':'白鲢 银鲢','鳙鱼':'胖头鱼 花鲢 花鲢鱼 大头鱼','鳜鱼':'桂鱼','黑鱼':'乌鳢','鲈鱼':'花鲈 加州鲈 大口黑鲈','大黄鱼':'大黄花鱼','甲鱼':'中华鳖 生态鳖','蛤蜊':'文蛤 花蛤','河虾':'河青虾','对虾':'南美白对虾 罗氏沼虾 中国对虾','鲅鱼':'马鲛鱼','蛏子':'缢蛏','贻贝':'海虹','章鱼':'八爪鱼','墨鱼':'乌贼','海参':'刺参',
'鸡肉':'乌鸡 土鸡 乌骨鸡 油鸡 草鸡 黄鸡 麻鸡 走地鸡 阉鸡 芦花鸡 三黄鸡 柴鸡 黑鸡 肉鸡','鸭肉':'麻鸭 肉鸭 土鸭 绿头鸭 番鸭','鹅肉':'白鹅 肉鹅 大鹅 狮头鹅','黑猪肉':'黑猪 黑毛猪','白猪肉':'白猪','土猪肉':'土猪 土猪肉 香猪 花猪','山羊肉':'黑山羊 山羊 白山羊 麻羊','绵羊肉':'绵羊 羔羊肉 湖羊 滩羊','黄牛肉':'黄牛','牦牛肉':'牦牛','松花蛋':'皮蛋','腊肉':'腊猪肉',
'粳米':'粳稻米 粳香米','籼米':'籼稻米 籼香米','糯米':'糯稻米','小米':'黄小米','小麦粉':'面粉','玉米':'甜玉米 糯玉米 鲜食玉米 玉米糁','黄豆':'黄大豆','红豆':'赤小豆 红小豆','山茶油':'茶籽油 油茶籽油 茶油','芝麻油':'小磨香油 香油','菜籽油':'油菜籽油 菜油','亚麻籽油':'胡麻油',
'牛奶':'鲜牛乳 鲜牛奶 纯牛奶 纯牛乳','水牛奶':'水牛纯牛奶 水牛乳','奶酪':'干酪 乳扇','酸奶':'酸牛奶 酸乳 发酵乳','豆干':'豆腐干 香干','豆皮':'豆腐皮 千张','巴旦木':'巴旦杏','山核桃':'小核桃','板栗':'栗子','花生':'花生仁 花生米','桂圆干':'龙眼干','枣干':'干枣 干制红枣','南瓜籽':'南瓜子','松子':'红松籽','芝麻':'黑芝麻 白芝麻','蜂蜜':'洋槐蜜 椴树蜜 百花蜜 荔枝蜜 枣花蜜 落叶松蜜 龙眼蜜 紫云英蜜 土蜂蜜','蜂巢蜜':'巢蜜','枸杞':'枸杞子 红枸杞 黑枸杞','花胶':'鱼胶','桂圆肉':'龙眼肉',
'龙井':'龙井茶','碧螺春':'碧螺春茶','工夫红茶':'祁红 工夫茶红茶 祁门红茶','小种红茶':'正山小种','岩茶':'大红袍 岩茶','单丛':'单丛茶','铁观音':'铁观音茶','果汁':'苹果汁 橙汁 葡萄汁 石榴汁 沙棘汁','蔬菜汁':'番茄汁',
'醋':'老陈醋 香醋 米醋 陈醋','盐':'海盐 井盐 食盐','糖':'红糖 白砂糖 冰糖 黑糖','花椒':'青花椒 大红袍花椒','豆瓣酱':'豆瓣','菌菇酱':'香菇酱','粽子':'肉粽 粽子','面条':'手工面 挂面 线面 手擀面','酒酿':'醪糟 孝感米酒','炒货':'炒瓜子'}
ENDS={k:k for k in sorted(NAMES) if len(k)>=2}
for k,v in ALIAS.items():
    if k not in NAMES:raise ValueError(k)
    for a in v.split():ENDS[a]=k
ENDS.update({'橙':'橙子','柚':'柚子','梨':'梨','杏':'杏','桃':'桃','李':'李子'})
for key in ('罗氏沼虾','藕带','玉米糁','工夫茶红茶','西梅干鲜果','剁椒鲜椒','柑','甜椒粉'):
    ENDS.pop(key,None)
ORDER=sorted(ENDS,key=lambda x:(-len(x),x))
DISALLOW=re.compile('杨桃|阳桃|猕猴桃干|欧李|杏李|海杏|山茱萸|甜杏仁|柑橘蜜|刺梨汁|人参果酒|药品|中药材|核桃油|巴旦木油|油橄榄$|碧根果油|辣椒油|花椒油|香椿油|辣椒酱油|食用菌酱油|芥末油|茶树油|茶花油|沙棘油|果蔬汁饮料|柿子醋|蜂蜜醋|苹果醋|南瓜子油|核桃乳|花生牛奶|木瓜牛奶|鲍鱼菇|茶树菇|金银花|零食|饮料|鹅肝|种鸡|种鸭|种鹅|种猪|苗木|观赏|鸡苗|鱼苗|薏苡|薏米|抱子甘蓝|紫苏|芥蓝苗|莴笋干|刺五加|银杏|山杏仁|扁桃|桃金娘|西府海棠|香水莲|佛手瓜|文玩|蛇果干|药用|青稞面|流心蛋黄|柚子茶|果味酸奶饮品|冰糖葫芦|百合干片|有机肥|果酒|茶酒|鹅蛋菌|瓶装水|红豆杉')
def classify(n):
    if n in SPECIAL:return SPECIAL[n]
    if re.search('赤松茸|姬松茸|大球盖菇|碱地柿子|铁皮柿子|水果柿子|草莓柿子|雉鸡蛋|虹鳟|日照深海三文鱼|血红梨木|白河木瓜|芭蕉木瓜|酸木瓜|白花木瓜',n):return
    if not 3<=len(n)<=34 or DISALLOW.search(n) or not re.fullmatch(r'[\w·（）()®\-]+',n):return
    if n.endswith('荞麦面粉'):return '荞麦粉'
    if n.endswith(('玉米面粉','燕麦面粉','杂粮面粉','青稞面粉','谷物面粉')):return
    if n.endswith('龙虾') and not n.endswith('小龙虾'):return
    if n.endswith('山核桃') and not n.endswith(('临安山核桃','宁国山核桃','天目山山核桃','小核桃')):return
    if n.endswith('海葡萄'):return
    if n.endswith('青菜') and n.endswith(('乌青菜','上海青菜','小青菜')):return '青菜'
    if n.endswith(('青菜','花生','豆腐','火腿','鸡蛋')) and n.endswith(('蔓青菜','黑豆腐','松花鸡蛋','皮鸡蛋','咸鸡蛋','山花生')):return
    for tail in ORDER:
        if n.endswith(tail) and len(n)>len(tail):
            if tail in ('桃','杏','李','梨','柚','橙') and re.search('地名|沙棘|樱桃|核桃|黑桃|刺梨|猕猴桃|扁桃|扁杏|黄皮果|仙人掌|假|番荔枝',n):return
            return ENDS[tail]

def read_facts():
    # Curated cards are promoted to this directory explicitly. Temporary research is never auto-imported.
    for f in sorted(BATCH.glob('*.jsonl')):
        for n,line in enumerate(f.read_text('utf-8-sig').splitlines(),1):
            if not line.strip():continue
            item=json.loads(line)
            item['batch']=f.stem
            yield item

def url_ok(u):
    try:a=urlsplit(u)
    except ValueError:return False
    return bool(a.scheme in ('https','http') and a.hostname and '.' in a.hostname and not a.username and not a.password
                and re.fullmatch(r'[a-zA-Z0-9.-]+\.[a-zA-Z]{2,24}',a.hostname)
                and not re.search(r'[\s<>\"\\]|^https?://localhost|[?&](?:key|token|api[_-]?key)=',u,re.I))
def validate(r):
    n,g=r.get('name',''),r.get('goods','')
    if g not in NAMES or not n or len(n)>80 or not clean(n) or n==g:return '名称或分区无效'
    if not url_ok(r.get('url','')) or not r.get('title'):return '来源无效'
    if not r.get('facts') or set(r['facts'])-set(CORE):return '字段不适用'
    if r.get('date'):
        try:
            if date.fromisoformat(r['date'])>date.fromisoformat(clock()[:10]):return '未来来源'
        except ValueError:return '日期异常'
    if any(not isinstance(s,str) or not s.strip() or len(s)>115 or re.search(r'[\x00-\x1f<>]|https?://',s) for s in r['facts'].values()):return '字段异常'
    checked=r.copy()
    if re.fullmatch('lead-[0-9a-f]{24}',r.get('id') or ''):checked.pop('id')
    if SENSITIVE.search(json.dumps(checked,ensure_ascii=False)):return '来源包含敏感字串'
    if r.get('registered') and (not str(r.get('title','')).startswith(n+' · 农产品质量安全中心 CAQS-') or
            not re.fullmatch(r'[\w·.、，,（）() -]{1,90}',r['registered'])):return '登记原料待核'
    if n in SPECIAL and SPECIAL[n]!=g:return '分区核对'
    return ''
def location(prov,county):
    if prov and not re.fullmatch(r'[\u4e00-\u9fff]{2,16}',prov):return ''
    if county and not re.fullmatch(r'[\u4e00-\u9fff（）()、]{2,38}',county):return ''
    return ' · '.join(dict.fromkeys(x for x in (prov,county) if x))
def digest_feeds(articles):
    # Public notices are not certificates. Never mix a withdrawn or pending application into the certified list.
    articles=sorted(articles,key=lambda a:(a['date'],a['url']),reverse=True)
    canceled={re.sub(r'\s+','',r[3]) for a in articles if a['topic']=='注销' for r in a['rows'] if r[3]}
    removed={re.sub(r'\s+','',r[4]):a['date'] for a in reversed(articles) if a['topic']=='注销' for r in a['rows']}
    registered=set(); proposed=set(); queue=[]; news=[]; priced=[]; repeat=set();out=[]
    urls=[]; seen=set();skipped=[]
    for phase in ('名录','公示','注销'):
        for d in articles:
            if d['topic']!=phase:continue
            for row,prov,county,code,n in d['rows']:
                n=re.sub(r'\s+','',n).strip('“”')
                g=classify(n)
                area=location(prov,county)
                code=re.sub(r'\s+','',code)
                if not g or not area or not prov:
                    skipped.append([d['date'],phase,n,prov,county,code,'暂不归类',d['url'],row]);continue
                if phase=='名录':
                    if code in canceled or (n in removed and removed[n]>=d['date']):
                        skipped.append([d['date'],phase,n,prov,county,code,'有注销记录',d['url'],row]);continue
                    if not re.fullmatch(r'(?:CAQS-)?(?:MTYX|TZNP)-?\d{7,12}',code,re.I):
                        skipped.append([d['date'],phase,n,prov,county,code,'编号待核',d['url'],row]);continue
                    registered.add((n,prov))
                elif phase=='公示':
                    if (n,prov) in registered or (n in removed and removed[n]>=d['date']):continue
                key=(g,n,area,phase)
                if key in seen:continue
                seen.add(key)
                if d['url'] not in urls:urls.append(d['url'])
                out.append([g,n,area,phase,code,d['date'],urls.index(d['url']),row,d['source']])
    for d in articles:
        if d.get('prices'):
            for n,v in d['prices']:
                if d['date'] and 0<float(v)<10000:priced.append([n,d['date'],v,d['url']])
        elif d['topic'] not in ('公示','注销','名录','批发行情') and not d['rows']:
            title=d['title']
            if re.search('不法分子|人员|招聘|招收|招标|工程|项目申报|免疫|病毒|财务|小刀|景泰蓝|禁用|农药|紫杉醇|基因组|申报书|公文',title):continue
            if not re.search('品种|育种|优质|农产|粮食|果|鲜|蔬|茶|米|奶|牛|羊|豆|畜|油|猪|蜂|调味|特色|渔|食用菌|养殖|水产|种业|产销|丰收|推介|展会|地理标志产品保护要求|食品|农业科技',title):continue
            k=d['date'],re.sub(r'^\[.+?\]','',title).strip()
            if k in repeat:continue
            repeat.add(k)
            news.append([d['date'],d['topic'],title,d['url'],d['source']])
    out.sort(key=lambda x:x[5],reverse=True)
    return dict(register=out,urls=urls,prices=sorted(priced,reverse=True),news=news),skipped

def proof(n,r,values):
    scope=norm(r.get('scope',''))
    return dict(title=norm(r['title'])[:140],source=urlsplit(r['url']).hostname,url=r['url'],date=r.get('date') or '',
         paragraph=0,text=' · '.join(z for z in (n,scope,'，'.join(v.removeprefix('时令 · ') for v in values.values())) if z),
         role=scope or '公开资料摘项',kind='持续采集')
def addfields(p,fields,ev,tag):
    patch={k:v for k,v in fields.items() if k not in p['layers']}
    if not patch:return
    if ev not in p['evidence']:p['evidence'].append(ev)
    index=p['evidence'].index(ev)
    for k,v in patch.items():
        p['layers'][k]=dict(value=v,index=index,rank=8 if tag=='facts' else 3)
    m=p['lead']
    m['localFields']=list(dict.fromkeys([*m.get('localFields',[]),*patch]))
    if tag=='facts':m['localFacts']=True

def preserve_maturity(facts):
    """A relative harvest date is useful even when no month can be inferred."""
    value=facts.get('season','')
    if not value or period(value) or not re.search('早熟|晚熟|成熟|采收|收获期|收获季',value):
        return facts
    fields=facts.copy()
    fields.setdefault('maturity',fields.pop('season').removeprefix('时令 · '))
    return fields

def repair_area(p,r):
    """Correct only a known truncation of the same public record; never replace newer evidence."""
    field=p.get('layers',{}).get('origin')
    if (not field or p.get('id')!=r.get('id') or (p['goods'],p['name'])!=(r.get('goods'),r.get('name'))
        or field['value']!=r.get('was') or p['lead'].get('ambiguous') or p['lead'].get('otherCard')
        or set(r.get('facts',{}))!={'origin'} or validate(r)):return False
    old=p['evidence'][field['index']]
    if old['url']!=r['url'] or urlsplit(old['url']).hostname not in ('www.cnipa.gov.cn','www.ahs.ac.cn'):return False
    new=r['facts']['origin']
    if new==field['value']:return False
    p['evidence'].append(proof(p['name'],r,{'origin':new}))
    p['layers']['origin']=dict(field,value=new,index=len(p['evidence'])-1)
    p['origin']=new
    return True

# An agency's single-name *fresh product* card can identify one local lot.
# A list of varieties, a brand name, a processing ingredient or a synonym cannot.
def county_lot(row):
    n,g,crop=row.get('name',''),row.get('goods',''),row.get('registered','')
    if not (isinstance(crop,str) and 2<=len(crop)<=32 and crop in n and crop not in (g,n)):return
    if g not in {'苹果','梨','桃','葡萄','鲜枣','冬枣','樱桃','西瓜','甜瓜','草莓','猕猴桃','杨梅','柠檬','番石榴','黄皮','莲雾','枇杷','橙子','金桔','柚子','荔枝','枣','李子','杏','芒果','番茄','辣椒','黄瓜','茄子','西兰花','豌豆','大白菜','萝卜','红薯','马铃薯','土豆','甘蓝','花椰菜','莲藕','茭白','芋头'}:return
    if re.search(r'、|等|[和及与或，,。/]|加工|干品|果汁|脆片|蜜饯|罐头|酿造|腌制|种苗|原料|品种群|系列|组合|其他|试验|示范',n+crop):return
    if not re.fullmatch(r'.{1,90} · 农产品质量安全中心 CAQS-[A-Za-z0-9-]+',row.get('title','')):return
    if not re.fullmatch(r'https?://mtyx\.aqsc\.org/Home/Tpsj/index\?id=[A-Za-z0-9+%_/=-]{5,128}',row.get('url',''),re.I):return
    if validate(row):return
    facts=row['facts'];region=facts.get('origin','')
    if not re.search(r'[县区旗乡镇村]|自治州|街道',region) or re.search('试验|推广|选育|适种|适宜|建议|示范',region):return
    patch={'origin':region}
    s=facts.get('season','').removeprefix('时令 · ')
    if (s and len(s)<=28 and 1<=len(period(s))<=4 and
        re.fullmatch(r'[0-9一二三四五六七八九十年月日上中下旬初末底至到次翌~～—－\-、\s]+',s)):
        patch['season']='时令 · '+s+'（'+n+'登记收获期）'
    return dict(row,scope='仅限'+n+'登记产区，品种栏单列'+crop+'。不推及其他产地。',facts=patch)

def amend_projection(c,changes):
    """Apply at read time. An existing claim, buyer sample or paid enrichment always wins."""
    pp=c['discoveries']; reviews=[]
    misfiled={('菠萝蜜','桂粉龙2号'):'火龙果',('甜瓜','苏梦5号'):'西瓜',('甜瓜','苏梦6号'):'西瓜',
             ('橘子','龙回红脐橙'):'橙子',('黑莓','红树莓'):'树莓',**{('树莓',n):'黑莓' for n in ('Hull','Triple Crown','Shawnee','Kiowa')}}
    for p in list(pp):
        correct=misfiled.get((p['goods'],p['name']))
        if correct and not p['lead']['dimensions']:
            reviews.append([p['id'],p['name'],p['ref'],p['goods']+'分区存疑，转入复核，候选分区为'+correct])
            pp.remove(p)
            continue
        if p['name']=='乌海葡萄' and p['goods']=='海葡萄':
            path=D[INDEX['葡萄']]['path']
            p['category'],p['sub'],p['goods']=path
            p['selection']['path']=path
            p['lead']['issue']='已核改为水果葡萄，乌海为地名。'
        if p['name']=='连环湖麻鲢鱼' and p['goods']=='鲢鱼':
            reviews.append([p['id'],p['name'],p['ref'],'标准为翘嘴红鳍鲌，暂不归入普通鲢鱼。'])
            pp.remove(p)
    byid={p['id']:p for p in pp}
    for r in changes.get('areaCorrections',[]):
        p=byid.get(r.get('id'))
        if p and repair_area(p,r):reviews.append([p['id'],p['name'],r['url'],'据同页产地范围校正截短字段'])
    pairs={(p['goods'],clean(p['name'])):p for p in pp}
    for r in changes.get('varieties',{}).get('reclassify',[]):
        p=byid.get(r['id'])
        if not p or (p['name'],p['goods'])!=(r['name'],r['old']) or r['goods'] not in INDEX:continue
        new=(r['goods'],clean(r['name']))
        if new in pairs or p['lead'].get('ambiguous') or p['lead'].get('otherCard'):continue
        path=D[INDEX[r['goods']]]['path']
        if p['category']!=path[0]:continue
        pairs.pop((p['goods'],new[1]),None)
        p['category'],p['sub'],p['goods']=path
        p['selection']['path']=path
        pairs[new]=p
        reviews.append([p['id'],p['name'],r['url'],r['old']+' → '+r['goods']+'，据 '+r['code']+' 复核，保留原编号'])
    for transfer in changes.get('varieties',{}).get('transfers',[]):
        p=byid.get(transfer['id'])
        owner=byid.get(transfer['parentId'])
        if not p or p['name']!=transfer['name'] or p['goods']!=transfer['goods']:continue
        if transfer['parentId'] and (not owner or owner['goods']!=p['goods'] or owner['name']!=transfer['parent']):continue
        for k,v in list(p['layers'].items()):
            ev=p['evidence'][v['index']]
            if (ev['url']!=transfer['url'] or ev.get('role')!='产品信息表'
                or not ev['text'].startswith('品种名称 | '+p['name']+'　') or k not in (*CORE,'organisation')):continue
            if owner and not (owner['lead'].get('ambiguous') or owner['lead'].get('otherCard')):
                caption=ev['text'].split('　',1)[1]
                addfields(owner,{k:v['value']},dict(ev,text='产品名称 | '+owner['name']+'　'+caption),'register')
            del p['layers'][k]
            if k=='origin':
                p.update(origin='',province='')
                p['selection']['area']={}
            if k=='season':p['referenceMonths']=[]
            if k in CORE:p['lead']['stage']=p['stage']='名称待核'
    def block(p):
        m=p['lead']
        return m.get('otherCard') or m.get('ambiguous')
    rejects=[]
    # Resolve ID-targeted follow-ups after the rows that create their targets,
    # irrespective of the alphabetical order of the input filenames.
    direct=[];deferred=[]
    reviewed=set(changes.get('varieties',{}).get('reviewed',[]))
    for r in changes['facts']:
        (deferred if r.get('id') and r['id'] not in byid else direct).append(r)
    for r in direct+deferred:
        n,g=r['name'],r['goods'];key=(g,clean(n))
        p=byid.get(r.get('id')) if r.get('id') else pairs.get(key)
        # A reviewed registration may only become a card during associate(). A new
        # keyed detail can create it now, but only with the identical scoped ID.
        if (not p and key not in pairs and r.get('id') in reviewed
                and r['id']=='lead-'+stamp([D[INDEX[g]]['path'],key[1]])):
            r=dict(r,id='')
        if r.get('id') and (not p or p['name']!=n or p['goods']!=g):
            rejects.append([g,n,'编号或分区不符',r['url']]);continue
        if p and (block(p) or p['name']!=n):
            rejects.append([g,n,'归属待核或名称不唯一',r['url']]);continue
        fields={}
        normalized=preserve_maturity(r['facts'])
        for k,v in normalized.items():
            if p and k in p['layers']:continue
            v=norm(v)
            if k=='season':
                if not period(v):continue
                v='时令 · '+v.removeprefix('时令 · ')
            if k=='maturity' and ('season' in normalized or (p and 'season' in p['layers'])):continue
            fields[k]=v
        if not fields:continue
        ev=proof(n,r,fields)
        if not p:
            record=dict(evidence=ev,name=n,fields={},latest=False,mode='公开资料',channel='持续采集',cycle='本地')
            p=convert(INDEX[g],key[1],[record],SimpleNamespace(tag='local-monitor'))
            if p['id'] in byid:continue
            pp.append(p);byid[p['id']]=p;pairs[key]=p
            if '初审' in r.get('scope','') or '公示' in r.get('scope',''):
                p['lead']['stage']=p['stage']='公示待核'
        addfields(p,fields,ev,'facts')
    for r in changes['facts']:
        names=r.get('registered')
        if not names:continue
        g,n=r['goods'],r['name']
        p=pairs.get((g,clean(n)))
        if p and p['name']==n and not block(p):
            fields={'registered':names}
            addfields(p,fields,proof(n,r,fields),'register')
        if changes.get('varieties'):continue
        for raw in re.split('[、，,]',names):
            raw=raw.strip()
            if len(raw)<3 or raw in (n,g):continue
            related=pairs.get((g,clean(raw)))
            if not related or related['name']!=raw or block(related):continue
            # Do not inherit any geographical product measurements or dates across names.
            fields={'regionalRef':n+'的登记品种或原料列有'+raw+'，其余指标仅适用于登记产品。'}
            addfields(related,fields,proof(n,r,fields),'register')
    if changes.get('varieties'):
        from local_varieties import associate
        associate(c,changes['varieties'],block)
        pairs={(p['goods'],clean(p['name'])):p for p in pp}
    # More specific evidence entered above takes precedence. Never infer a new SKU.
    for r in changes['facts']:
        if not r.get('registered'):continue
        lot=county_lot(r)
        if not lot:continue
        g,n=lot['goods'],lot['registered']
        p=pairs.get((g,clean(n)))
        if not p or p['name']!=n or block(p):continue
        source=pairs.get((g,clean(r['name'])))
        if not source or source['name']!=r['name'] or source is p or block(source):continue
        if p['layers'].get('origin',{}).get('value',lot['facts']['origin'])!=lot['facts']['origin']:continue
        if 'season' in p['layers'] and 'origin' not in p['layers']:continue
        addfields(p,lot['facts'],proof(n,lot,lot['facts']),'facts')
    # Older layers may have created reverse links or cultivar search aliases.
    # Preserve their original articles, but don't resolve a rejected edge as identity.
    for p in pp:
        deny=changes.get('excludedAliases',{}).get(p['id'],[])
        if not deny:continue
        sel=p['selection'];m=p['lead']
        for key in ('aliases','cultivarAliases'):
            if key in sel:sel[key]=[v for v in sel[key] if v not in deny]
        if 'nameSources' in m:m['nameSources']=[row for row in m['nameSources'] if row.get('alias') not in deny]
    feed=changes['feed']
    for g,n,area,phase,cert,day,j,line,src in feed['register']:
        p=pairs.get((g,clean(n)))
        if not p or p['name']!=n or block(p) or phase!='名录':continue
        # County of registration is not automatically a growing region.
        value=' · '.join([src,cert,'名录所属地 '+area])
        ev=dict(source='农业农村部农产品质量安全中心',url=feed['urls'][j],title=src+'名录公告',
            date=day,text=n+' · '+value,role='公告名录，当前证书有效性另核',paragraph=int(line),kind='持续采集')
        addfields(p,{'registry':value},ev,'register')
    counts=Counter(tuple(p['selection']['path']) for p in pp)
    for cov in c['coverage']:cov['candidates']=counts[tuple(cov['path'])]
    pages={d['url']:d for d in c['pages']}
    for p in pp:
        if not p['lead'].get('localFields'):continue
        for e in p['evidence']:
            if e['url'] in pages:continue
            pages[e['url']]=dict(id=len(pages)+1,title=e['title'],url=e['url'],date=e['date'],site=e['source'],
                   status='持续采集',error='',reasons=[],dateOk=bool(e['date']),titleOk=True)
    c['pages']=list(pages.values());c['counts']['pagesWithText']=len(pages)
    # A national product average stays on the matching reference card, never a specific cultivar or farm.
    mkt='农业农村部 · 全国批发市场'
    for p in c['products']:
        food={'鸡蛋':'鸡蛋','鲫鱼':'鲫鱼','鲢鱼':'白鲢鱼','带鱼':'大带鱼','鸡肉':'白条鸡'}.get(p['goods'])
        if not food:continue
        market=p.get('market',{})
        points={d:dict(date=d,price=float(v),url=u) for n,d,v,u in feed['prices'] if n==food}
        if not points or (market.get('series') and market.get('source')!=mkt):continue
        series=sorted(points.values(),key=lambda x:x['date'])
        p['market']=dict(market,spec=food+' · 全国均价（元/公斤）',source=mkt,series=series,url=series[-1]['url'])
    for fix in changes.get('quarantinedValues',[]):
        p=byid.get(fix['id'])
        if not p or (p['goods'],p['name'])!=(fix['goods'],fix['name']):continue
        key=fix['field']
        layer=p['layers'].get(key)
        if (key in ('spec','taste') and layer and layer['value']==fix['was'] and
                p['evidence'][layer['index']]['url']==fix['url']):
            del p['layers'][key]
            p['lead']['issue']=fix['reason']
            reviews.append([p['id'],p['name'],fix['url'],fix['reason']])
    # Revisions only supersede the exact source and value that were inspected.
    # Keep the previous evidence intact, including e.g. storage or planting notes.
    for fix in changes.get('reviewedFields',[]):
        p=byid.get(fix.get('id'))
        if not p or (p['goods'],p['name'])!=(fix.get('goods'),fix.get('name')):continue
        key=fix.get('field')
        if key not in ('origin','taste','season') or set(fix.get('facts',{}))!={key} or validate(fix):continue
        layer=p['layers'].get(key)
        if not layer or layer['value']!=fix.get('was') or p['evidence'][layer['index']]['url']!=fix.get('priorUrl'):continue
        v=norm(fix['facts'][key])
        if key=='season':
            if not period(v):continue
            v='时令 · '+v.removeprefix('时令 · ')
        evidence=proof(p['name'],fix,{key:v})
        if evidence not in p['evidence']:p['evidence'].append(evidence)
        p['layers'][key]=dict(layer,index=p['evidence'].index(evidence),value=v)
    summarize(c)
    d=c['discovery'];d.update(total=len(pp),pages=len(pages),latest=sum(bool(p['lead'].get('latest')) for p in pp))
    d['monitor']=dict(changes['stats'],cards=sum(bool(p['lead'].get('localFacts')) for p in pp),quarantine=reviews)
    c['localFeed']=feed
    return rejects

def library_index(folder,products):
    """Keep unmatched local specialties and sourcing clues out of the product counts."""
    byid={p['id']:p for p in products}
    names={p['name']for p in products}
    output={}
    for key,fn in [('outside','regional.jsonl'),('visits','leads.jsonl')]:
        file=folder/fn
        if not file.is_file():continue
        rows=[]
        with file.open(encoding='utf-8-sig')as f:
            for line in f:
                if not line.strip():continue
                r=json.loads(line)
                if not url_ok(r.get('url','')):continue
                if key=='outside':
                    if not r.get('extra') or r['name']in names or urlsplit(r['url']).hostname!='www.cnipa.gov.cn':continue
                    fields=('name','area','cultivars','sensory','metrics','url')
                else:
                    p=byid.get(r.get('id'))
                    if not p or (p['name'],p['goods'])!=(r.get('name'),r.get('goods')):continue
                    if p['lead'].get('ambiguous') or p['lead'].get('otherCard'):continue
                    fields=('id','name','goods','area','product','organisation','scope','title','url')
                rows.append({k:r.get(k,'')for k in fields})
        output[key]=sorted(rows,key=lambda a:a['name'])
    return output

def fact_priority(rows):
    """A separate planting-area notice must not erase a reviewed profile or vice versa."""
    def provisional(r):
        return bool(re.search('初审|公示',r.get('scope','')))
    finished=defaultdict(set)
    identities=defaultdict(set)
    for r in rows:
        if provisional(r) or validate(r):continue
        key=r['goods'],r['name']
        finished[key].update(r['facts'])
        if r.get('id'):identities[key].add(r['id'])
    follow=[]
    for r in rows:
        key=r.get('goods'),r.get('name')
        if not provisional(r) or key not in finished or validate(r):
            yield r
            continue
        if r.get('id') and identities[key] and r['id'] not in identities[key]:continue
        # Only re-attach an individually keyed, reviewed observation. Never apply a
        # provisional registration merely because an unrelated SKU shares its name.
        if not r.get('id') and not identities[key]:continue
        fields={k:v for k,v in r['facts'].items() if k not in finished[key]}
        if fields:follow.append(dict(r,facts=fields))
    yield from follow

def build_update(articles, extra=(), summary=None):
    feed,skipped=digest_feeds(articles)
    facts=[];bad=[];seen=set()
    candidates=[*read_facts(),*extra]
    for item in fact_priority(candidates):
        reason=validate(item)
        if reason:
            bad.append([item.get('goods',''),item.get('name',''),reason,item.get('url','')]);continue
        h=stamp([item['name'],item['goods'],item['facts'],item['url']])
        if h in seen:continue
        seen.add(h);facts.append(item)
    stats=dict(checked=clock(),sources=len(articles),registry=len(feed['register']),bulletins=len(feed['news']),
               official=sum(x[3]=='名录' for x in feed['register']),pricePoints=len(feed['prices']),network=summary or {})
    delta=dict(schema=1,feed=feed,stats=stats,facts=facts,varieties=load(HOME/'品种复核.json.gz',{}))
    fixes=load(HOME/'补充索引'/'原件勘误.json.gz',{})
    if fixes:
        removed={(r['goods'],r['name'],r['alias'],r['url'])for r in fixes.get('removeAliases',[])}
        if delta['varieties']:
            delta['varieties']['aliases']=[r for r in delta['varieties']['aliases'] if
                (r['goods'],r['name'],r['alias'],r['url'])not in removed]
        delta['quarantinedValues']=fixes.get('quarantinedValues',[])
        delta['reviewedFields']=fixes.get('reviewedFields',[])
        delta['excludedAliases']=fixes.get('excludedAliases',{})
    corrections=load(HOME/'产地原文复核.json.gz',[])
    if corrections:delta['areaCorrections']=corrections
    c=load(BASE)['catalogue']
    baseline={p['id']:p['lead']['dimensions'] for p in c['discoveries']}
    refused=amend_projection(c,delta)
    pp=c['discoveries']
    feed.update(library_index(HOME/'补充索引',pp))
    assert len(pp)==len(set(p['id'] for p in pp))
    assert len(c['coverage'])==len(D)==327 and all(x['candidates'] for x in c['coverage'])
    corrected={r['id'] for r in delta['varieties'].get('transfers',[])}
    corrected.update(r['id'] for r in delta.get('quarantinedValues',[]) if r['field'] in ('spec','taste'))
    assert not any(p['lead']['dimensions']<baseline.get(p['id'],0) and p['id'] not in corrected for p in pp)
    for p in pp:
        assert p['selection']['path']==D[INDEX[p['goods']]]['path']
        for k,v in p['layers'].items():
            assert 0<=v['index']<len(p['evidence']) and p['evidence'][v['index']]['url']
    updates=[p for p in pp if p['lead'].get('localFields')]
    concrete=[p for p in updates if p['lead'].get('localFacts')]
    stats.update(cards=len(concrete),linked=sum('registry' in p['lead']['localFields'] for p in updates),
                 added=sum(p['id'] not in baseline for p in pp),
                 filled=sum(baseline.get(p['id'])==0 and p['lead']['dimensions']>0 for p in pp),
                 total=len(pp),details=c['discovery']['details'],rich=c['discovery']['rich'],
                 ready=sum(bool(p['origin'] and p['layers'].get('taste') and p['referenceMonths']) for p in pp),
                 categories=len({p['category'] for p in concrete}),partitions=len({p['goods'] for p in concrete}),
                 fields=sum(k in CORE for p in updates for k in p['lead']['localFields'] if k in p['layers']),
                 rejected=len(refused)+len(bad))
    if delta['varieties']:
        new=[p for p in pp if p['lead'].get('recovered')]
        stats['recall']=dict(covered=len(delta['varieties']['sections']),original=len(delta['varieties']['before']),
            detailed=sum(bool(p['lead']['dimensions']) for p in new),registeredOnly=sum(not p['lead']['dimensions'] for p in new),
            enhanced=sum(bool(p['lead'].get('recoveredFields')) for p in pp),
            aliases=sum(len(p['selection'].get('cultivarAliases',[])) for p in pp),
            relations=sum(len(p['lead'].get('registerLinks',[])) for p in pp))
        c['discovery']['monitor']['recall']=stats['recall']
    return delta,c,skipped,bad+refused

def publish(articles, extra=(), summary=None):
    result,c,skipped,bad=build_update(articles,extra,summary)
    feed=result['feed']; stats=result['stats']
    # Publish one complete, validated file atomically. Reader never sees a partially written snapshot.
    previous=load(UPDATE)
    if previous and previous.get('stats',{}).get('details',0)>stats['details']:
        # A removal backed by a withdrawal notice or a corrected source category must take effect.
        withdrawn={re.sub(r'\s+','',s) for a in articles if a['topic']=='注销' for r in a['rows'] for s in r[3:5] if s}
        current={(r['goods'],r['name']) for r in result['facts']}
        allowed={(r['goods'],r['name']) for r in previous['facts']
             if (r['goods'],r['name']) not in current and (
                (urlsplit(r['url']).hostname=='mtyx.aqsc.org' and
                  (classify(r['name'])!=r['goods'] or r['name'] in withdrawn or r['title'].split()[-1] in withdrawn))
                or ((r['goods'],r['name'])==('鳙鱼','江川大头鱼') and urlsplit(r['url']).hostname=='www.cnipa.gov.cn'))}
        if previous['stats']['details']-stats['details']>len(allowed):
            raise RuntimeError('核心详情数异常下降，已保留原版，请核实来源。')
    if previous and previous.get('stats',{}).get('sources',0)>stats['sources']:
        raise RuntimeError('来源缓存数下降，已保留原版。')
    if previous and (previous['feed']!=feed or previous['facts']!=result['facts']):save(HOME/'上次增补.json.gz',previous)
    save(UPDATE,result)
    AUDIT.mkdir(exist_ok=True,parents=True)
    def csv(name,header,data):
        tmp=AUDIT/(name+'.tmp')
        store_csv(tmp,header,data)
        try:os.replace(tmp,AUDIT/(name+'.csv'))
        except PermissionError:os.replace(tmp,AUDIT/(name+'-最新.csv'))
    pp=c['discoveries']
    csv('档案更新',['编号','大类','分区','商品','字段','新增内容','适用范围','日期','来源标题','网址'],
         ([p['id'],p['category'],p['goods'],p['name'],TITLES[k],p['layers'][k]['value'],ev['role'],ev['date'],ev['title'],ev['url']]
         for p in pp for k in p['lead'].get('localFields',[]) if k in p['layers'] for ev in [p['evidence'][p['layers'][k]['index']]]))
    csv('正式名录与公示',['大类','分区','名称','名录所属地','状态','编号','来源日期','网址','序号','栏目'],
         ([D[INDEX[g]]['path'][0],g,n,a,s,k,d,feed['urls'][j],i,src] for g,n,a,s,k,d,j,i,src in feed['register']))
    csv('展会科研动态',['日期','方向','标题','网址','栏目'],feed['news'])
    csv('全国批发行情',['品项','日期','全国批发均价（元/公斤）','来源'],feed['prices'])
    csv('待判定名录',['日期','类型','名称','省份','县域','证书编号','原因','网址','序号'],skipped)
    csv('待核字段',['分区','名称','原因','网址'],bad)
    csv('分区纠错',['原编号','名称','来源','说明'],c['discovery']['monitor']['quarantine']+[[p['id'],p['name'],p['ref'],'乌海为地名，已从海葡萄移至葡萄'] for p in pp if p['name']=='乌海葡萄'])
    by=defaultdict(list)
    for p in pp:by[p['goods']].append(p)
    regs=Counter(x[0] for x in feed['register'] if x[3]=='名录')
    rows=[]
    for item in D:
        g=item['path'][2];ps=by[g]
        rows.append([*item['path'],len(ps),sum(bool(p['lead'].get('localFacts')) for p in ps),
                sum(p['lead']['first']=='local-monitor' for p in ps),sum(p['lead']['dimensions']>0 for p in ps),
                sum(p['lead']['dimensions']>=3 for p in ps),sum(not p['lead']['dimensions'] for p in ps),
                regs[g],*[sum(k in p['layers'] for p in ps) for k in CORE]])
    csv('全部327分区',['大类','小类','分区','线索','本期有新增核心详情','本期新增','有详情','至少三项','无详情','历史正式名录',*[TITLES[k] for k in CORE]],rows)
    csv('大类汇总',['大类','商品分区','本期补到详情的分区','线索','本期有新增核心详情','本期新增','有详情','至少三项','无详情','历史正式名录'],
        ([group,len(part),sum(r[4]>0 for r in part),*[sum(r[k] for r in part) for k in range(3,10)]]
         for group in dict.fromkeys(r[0] for r in rows) for part in [[r for r in rows if r[0]==group]]))
    csv('分区缺项',['大类','小类','分区','线索','尚无核心详情',*['缺'+TITLES[k] for k in CORE]],
        ([*r[:4],r[8],*[r[3]-x for x in r[10:]]] for r in rows))
    csv('商品详情',['编号','大类','分区','商品','核心详情数',*[TITLES[k] for k in CORE],'登记品种与原料','名录记录','归属说明','原始资料'],
        ([p['id'],p['category'],p['goods'],p['name'],p['lead']['dimensions'],
           *[p['layers'].get(k,{}).get('value','') for k in (*CORE,'registered','registry')],
           p['lead'].get('issue',''),p['ref']] for p in pp))
    csv('待补详情',['编号','大类','分区','名称','状态','原来源'],([p['id'],p['category'],p['goods'],p['name'],p['stage'],p['ref']] for p in pp if not p['lead']['dimensions']))
    if result.get('varieties'):
        from local_varieties import audit
        audit(c,result['varieties'],csv)
    save(HOME/'更新统计.json',stats)
    if (ROOT/'local_nutrition.py').is_file():
        from local_nutrition import release
        release(c,articles)
    return stats
