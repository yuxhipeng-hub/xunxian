"""Extract only located text from known layouts. A lead is not a purchase decision."""
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from urllib.parse import urlsplit
import re
from sources import clean, check, norm, parse, short_hash, visible_date

# title, visible publication date, main article. No whole-page fallback.
LAYOUT = {
 'www.gdaas.cn': ('//div[@class="con" or @class="cont"]/h3','//span[@class="time"]','//div[@class="article"]'),
 'www.jxxf.gov.cn': ('//h1[@class="article-title"]','//dd[contains(@class,"scrq")]/div','//ucapcontent'),
 'www.ay.gov.cn': ('//h1[@class="article-title"]','//publishtime','//ucapcontent'),
 'www.mayang.gov.cn': ('//h2[@class="title"]','//div[@class="property"]/span[contains(.,"发布时间")]','//div[@class="conTxt"]'),
 'www.yzcity.gov.cn': ('//ucaptitle','//publishtime','//ucapcontent'),
 'www.shanghai.gov.cn': ('//meta[@name="ArticleTitle"]/@content','//*[@id="ivs_date"]','//*[@id="ivs_content"]'),
 'www.songjiang.gov.cn': ('//div[@class="ewb-article-tt"]','//div[@class="ewb-article-source"]/span[contains(.,"发布时间")]','//div[@class="ewb-article-detail"]'),
 'hznews.hangzhou.com.cn': ('//h1[@class="tit"]','//div[@class="tit1"]','//article'),
 'www.jdnews.com.cn': ('//span[@class="tt"]','//div[@class="lfb"]/div[@class="info"]/span[1]','//div[@class="lfb"]/div[@class="content"]'),
 'newhort.jaas.ac.cn': ('//p[@class="bt-box-title"]','//span[@class="bt-date"]','//*[@id="bt-box-zoom"]'),
 'zfri.caas.cn': ('//h1[@id="shareTitle"]|//meta[@name="ArticleTitle"]/@content','//div[@class="show_time"]/span','//div[@class="show_main"]'),
 'www.ciae.com.cn': ('//div[@class="title_h3_nzg"]','//meta[@name="publishdate"]/@content','//div[@class="exhibition_xx1"]//div[@class="con"]'),
 'cbgc.scol.com.cn': ('//h1[@class="rwArticleTit"]','//span[@class="articleTime"]','//div[@id="articleContent"]'),
 'www.ganzhou.gov.cn': ('//h1[@class="article-title"]','//publishtime','//ucapcontent'),
 'ny.ganzhou.gov.cn': ('//meta[@name="ArticleTitle"]/@content','//publishtime|//div[@class="data"]/span[1]|//div[@class="display-block"]','//ucapcontent|//div[@class="nnrr"]'),
 'nyncw.sh.gov.cn': ('//meta[@name="ArticleTitle"]/@content','//*[@id="ivs_date"]','//*[@id="ivs_content"]'),
 'nynct.sc.gov.cn': ('//ucaptitle','//publishtime','//ucapcontent'),
 'dara.gd.gov.cn': ('//div[@class="con"]//h3[1]|//meta[@name="ArticleTitle"]/@content','//div[@class="massage clearfix"]/div[@class="left"]','//div[@class="article"]'),
 'www.moa.gov.cn': ('//h1[@class="bjjMTitle"]','//div[@class="bjjMAuthorBox"]','//div[@class="TRS_Editor"]'),
 'scs.moa.gov.cn': ('//h1[@class="sj_xiang_biaoti"]','//div[@class="sj_fuzhuxinxi"]','//div[@class="TRS_Editor"]'),
 'zjnews.zjol.com.cn': ('//h1[@class="artTitle"]','//div[@class="thisInfo"]/div[@class="info"]','//div[@class="artCon"]'),
 'epaper.cnnb.com.cn': ('//*[@id="Title"]','//div[contains(@class,"page-header")]','//*[@id="ozoom"]'),
 'www.cnxsg.cn': ('//div[@class="titleBox"]/div[@class="title"]','//div[@class="postAuthor"]/span[@class="time"]','//div[@class="detailcontent"]'),
 'huacheng.gz-cmc.com': ('//h1[@id="article-title"]','//time[@class="article-time"]','//*[@id="article-content"]'),
 'gx.weather.com.cn': ('(//h1)[1]','(//h3)[1]','//*[@id="mainContent"]'),
 'www.66wz.com': ('//*[@id="artibodytitle"]','//div[@class="subtext"]','//*[@id="artibody"]'),
 'www.chinanews.com': ('//h1[@class="content_left_title"]','//*[@id="pubtime_baidu"]','//div[@class="left_zw"]'),
 'gx.people.com.cn': ('(//h1)[1]','//div[contains(@class,"col-1-1")]','//div[@class="rm_txt_con cf"]'),
 'www.yn.news.cn': ('//h1|//*[@class="h-title"]','//*[@class="date"]|//*[@class="h-time"]','//*[@id="detail"]|//*[@id="detailContent"]')
}

def values(root, xpath):
    return [clean(str(x) if isinstance(x,str) else x.text_content()) for x in root.xpath(xpath)]

def agrees(headline, title):
    a,b=norm(headline),norm(title)
    return a==b or (len(a)>=7 and b.startswith(a) and headline.endswith(('...','…'))) or (
        min(len(a),len(b))>=10 and SequenceMatcher(None,a,b).ratio()>=0.95)

def page_info(raw, task, today):
    host=urlsplit(task['url']).netloc
    root=parse(raw,task['url'])
    title_sel,date_sel,body_sel=check(LAYOUT.get(host),'未适配正文格式')
    titles=set(filter(None,values(root,title_sel)))
    check(len(titles)==1,'找不到唯一的文章标题')
    title=titles.pop()
    check(len(title)<180,'标题过长，检查网页结构')
    if task.get('title'):check(agrees(task['title'],title),'标题与栏目不符')
    dates=set(filter(None,[visible_date(s) for s in values(root,date_sel)]))
    check(len(dates)==1,'未找到唯一的正文发布日期')
    stamp=dates.pop()
    check(stamp<=today.isoformat(),'发布日期在未来')
    if task.get('stamp'):check(stamp==task['stamp'],'栏目与正文发文日期不同')
    meta_days={visible_date(s[:10]) for s in values(root,
       '//meta[@name="PubDate" or @name="publishdate" or @property="article:published_time"]/@content')}
    check(not (meta_days-{'',stamp}),'页面元数据和可见日期矛盾')
    ps=set()
    for parent in root.xpath(body_sel):
        paras=values(parent,'.//p[not(.//p)]')
        if host=='www.ciae.com.cn':paras=values(parent,'./div[@class="p"]')
        if host=='www.songjiang.gov.cn':
            paras=values(parent,'.//p[not(.//p)]|./span[not(.//p)]')
        if not any(paras):paras=values(parent,'.//div[not(.//div) and not(.//p)]')
        line=tuple(s for s in paras if s)
        if line:ps.add(line)
    check(len(ps)==1,'未找到唯一的正文区域')
    paragraphs=list(ps.pop())
    if task.get('eventStart'):
        check(any(visible_date(s.split('—')[0])==task['eventStart'] for s in paragraphs if '开闭馆时间' in s),'栏目与正文展期不符')
    check(sum(map(len,paragraphs))>=25,'正文太短，需读原文')
    byline=values(root,'//meta[@name="source"]/@content') or values(root,'//meta[@name="ContentSource"]/@content')
    if host=='zjnews.zjol.com.cn':
        m=re.search(r'来源[：:]\s*([^\s，、]{2,20})',values(root,date_sel)[0])
        if m:byline=[m[1]]
    source=byline[0][:35] if byline and byline[0] and byline[0].lower()!='null' else task.get('site','')
    return {'title':title,'published':stamp,'outlet':source,
            'fingerprint':short_hash(norm(''.join(paragraphs)))}, paragraphs

# Geo vocabulary is deliberately small. A reported place is not an orchard coordinate.
REGIONS={
 '江西':'崇义 龙南 信丰 会昌 定南 安远 赣南 赣州 新余 南丰 石城 瑞金 赣县 龙勾 横水 文英乡',
 '上海':'青浦 白鹤镇 浦东 金山 奉贤 松江 崇明 申城 沪郊',
 '浙江':'建德 嘉兴 秀洲 宁波 象山 温州 三垟 瓯海 临海 永嘉 台州 路桥 横街镇 湖州 杭州 余姚 绍兴 金华',
 '广东':'从化 广州 化州 湛江 廉江 里洞 云浮 茂名 梅州 新兴县 平远 四会 新会 清远 连州 惠州 肇庆 增城',
 '广西':'桂林 融安 西林 柳江 柳州 容县 桂北 桂中 南宁 百色 钦州 崇左',
 '四川':'射洪 遂宁 眉山 蒲江 合江 攀枝花 雅安 成都',
 '重庆':'潼南 奉节 忠县 江津 万州',
 '河北':'青龙满族自治县 石家庄 唐山 秦皇岛',
 '湖南':'桂阳 郴州 永州 怀化 新田 麻阳 道县 道州 江永',
 '云南':'芒市 德宏 遮放 昆明 楚雄 玉溪 大理',
 '海南':'三亚 琼海 陵水 海口 澄迈 儋州',
 '福建':'平和 漳州 福州 福安 宁德 莆田',
 '陕西':'洛川 周至 白水 眉县',
 '辽宁':'丹东 东港 大连 沈阳',
 '贵州':'毕节 遵义 黔南 黔东南 黔西南',
 '山东':'烟台 栖霞 青岛 潍坊 临沂 泰安',
 '新疆':'阿克苏 伊犁 喀什 库尔勒 吐鲁番 哈密',
 '北京':'平谷 密云 昌平',
}
PLACES={x:p for p,items in REGIONS.items() for x in [p]+items.split()}
for k in '江苏 河南 安徽 吉林 黑龙江 山西 内蒙古 湖北 西藏 甘肃 青海 宁夏 天津 台湾 香港 澳门'.split():PLACES[k]=k
PL_REGEX=re.compile('|'.join(sorted(PLACES,key=len,reverse=True)))

def reported_area(title,pars):
    for chunk in [title,*pars[:5]]:
        words=[m[0] for m in PL_REGEX.finditer(chunk) if not chunk[m.end():].startswith(('路口','路','街道办事处'))]
        if words:
            province=PLACES[words[0]]
            name=next((w for w in words if PLACES[w]==province and w not in [province,'赣南','沪郊','广州','梅州','湛江','柳州','温州']),words[0])
            if name in ['沪郊','赣南']:
                local=PL_REGEX.findall(''.join(pars[:4]))
                name=next((w for w in local if PLACES[w]==province and w not in [province,'赣南','沪郊']),name)
            return province,name
    return '待核','待核'

GROUPS={
'草莓':'草莓',
'蓝莓':'蓝莓 树莓',
'柑橘':'脐橙 夏橙 甜橙 红橙 血橙 冰糖橙 红美人 果冻橙 爱媛 蜜桔 蜜橘 青柚 柚子 沙田柚 蜜柚 金桔 金柑 柠檬 砂糖橘 沙糖桔 砂糖桔 橘子 橙子 椪柑 碰柑 柑桔 柑橘 沃柑 耙耙柑 春见 不知火 瓯柑 丑柑 橘红 金橘 真龙柚',
'热带水果':'释迦 凤梨释迦 番荔枝 番石榴 芭乐 火龙果 百香果 荔枝 菠萝 芒果 榴莲 木瓜 香蕉 莲雾 牛油果 杨桃 龙眼 桂圆',
'苹果梨':'苹果 雪梨 香梨 酥梨 早熟梨 秋月梨',
'葡萄':'葡萄 提子',
'其他水果':'猕猴桃 奇异果 杨梅 枇杷 西梅 桃子 水蜜桃 冬桃 油桃 车厘子 樱桃 石榴 鲜枣 青枣 冬枣 柿子 甜柿 山楂 无花果 甜瓜 哈密瓜 西瓜 蜜瓜',
}
TYPES={x:n for n,s in GROUPS.items() for x in s.split()}
PRODUCTS=re.compile('|'.join(sorted(TYPES,key=len,reverse=True)))
def detect_product(title,pars):
    intro=''.join(pars[:4])
    all_text='\n'.join(pars)
    matches=set(PRODUCTS.findall(title+' '+all_text))
    if not matches:return '', ''
    # Avoid classifying a second fruit listed only in passing as the main subject.
    def rank(x):
        return ((28 if x in title else 0)+min(10,all_text.count(x))+min(6,intro.count(x))*2+
               (6 if x not in ('柑橘','柑桔','橙子','柚子','橘子') else 0),len(x),x)
    best=max(matches,key=rank)
    if '草莓' in title:best='草莓'
    if '释迦' in best and '凤梨释迦' in all_text:best='凤梨释迦'
    if '柑橘' in title and '寒冻' in title:best='柑橘'
    if re.search('果品|冬令水果',title) and len(matches)>2:return '多种水果','综合'
    return best,TYPES[best]

# Rules assign a reading topic. They never assert available stock, actual sweetness or an order price.
RULES={
 '采收上市': r'开摘季|新鲜上市|抢鲜上市|迎来采收|采摘上市|采收上市|采收季|进入采收|集中采摘|集中开摘|采收旺季|陆续成熟|丰收采摘期|上市季|批量上市|陆续上市|丰产期|头茬|首茬|果农.{0,9}采摘|抢“鲜”上市|采摘乐趣|采摘期|刚采摘|苹果熟了|丰收季|集中上市|采摘回|采摘下|采摘、|果子成熟|摘下|开园采摘',
 '风味与贮藏':r'口感期|最佳赏味|贮藏|储存并售卖|冬藏期|转甜|口感最佳|进入冬藏',
 '产销动态':r'全订出|订走|库存|已订完|售罄|订购|签约|销售进度|销售市场|产销对接|果园直发|助销|带货|认购|销路|采购|外销|展销|直播|推介活动',
 '天气与物候':r'寒冻害|防冻|霜冻|冻害|防寒|御寒|花期|越冬|树冠覆膜',
 '市场行情':r'批发市场|零售店|均价|收购价|批发价|零售价|一公斤|每公斤|价格',
 '产地观察':r'品种|主产区|生产基地|种植基地|选育|化渣|产业园|果园|标准化种植|高质量发展|品质|分级|果业|基地',
}
SKIP_TITLE=r'苹果糖|烤炉|创意甜品|饮品配方|奶茶|果汁配方|手机|苹果公司|奶油蛋糕|青瓜|柚子皮|调度常态化|人物专访|剪.{0,3}出满园|调研指导|领导调研'
GUIDE={
 '采收上市':'向基地问清采摘日、具体品种和本周可发量，再约普通出货箱。',
 '风味与贮藏':'对比采摘日和贮藏天数，用同规格到货样盲评风味与损耗。',
 '产销动态':'找实际供货方确认剩余批次。签约、销量与可供量分别记录。',
 '天气与物候':'对照果园位置和预报时段，另向产地核实影响，不推断受灾。',
 '市场行情':'核对品种、等级、重量与交易环节，再询同规格到货价。',
 '产地观察':'先确认基地、品种与当季产量，再判断是否值得约样。'
}
# Return short, literal strings only. These can be orchards, intermediaries, or buyers.
def lead_names(paragraphs):
    hits=[]
    for n,p in enumerate(paragraphs,1):
        pieces=re.split(r'[\s【】“”\'‘’；：（），。、！?？,();:]+',p)
        for part in pieces:
            for seg in re.split(r'签订|以及|走进|成立|(?<=合作社)和(?=.{4,14}公司)',part):
                m=re.search(r'([\u4e00-\u9fff]{2,20}?(?:种植专业合作社|专业合作社|种植合作社|家庭农场|脐橙驿站|果业(?:发展)?有限公司|农业(?:发展|科技)?有限公司|果业脐橙园|种植基地|草莓园|农场|果业发展中心))',seg)
                if not m:continue
                literal=m[1]
                # Keep useful location words, and avoid generic labels or descriptive clauses.
                literal=re.split(r'依托|来到|走访|联系|对接|带动|作为|据悉|负责人|记者|联合|来自|的是|前往|在|成立|创办|^含|^其中|^(?:据|由)',literal)[-1]
                if len(literal)<4 or len(literal)>20:continue
                if re.search('广大|该镇|相关|有的|众多|的|多家|等|多个|作为|一座|本地|合作社和|这些|建设|组织|大型|过去|我们|通过|原来|打造|期间|他们|今年|参观|里有|以及|均为|涉及|首个|当地|多个|农村|重点|人员|单位|定期|走访|服务团|座谈|深入|以上|核心区|^种养专业合作社|^柠檬种植基地|农民专业合作社',literal):continue
                if not re.search(r'[\u4e00-\u9fff]{2}(?:农场|合作社|农业.*公司|果业.*公司|驿站|种植基地|草莓园|果业发展中心|果业脐橙园)',literal):continue
                if literal in p and not any(x['name'].endswith(literal) for x in hits):
                    hits.append(dict(name=literal,paragraph=n))
        for m in re.finditer(r'[\u4e00-\u9fff]{2,3}驿站',p):
            q=m.group()
            if q.endswith('脐橙驿站'):q='脐橙驿站'
            if q=='脐橙驿站' and q not in [x['name'] for x in hits]:
                hits.append(dict(name=q,paragraph=n))
    return hits[:4]

def signals(title,pars):
    text='\n'.join(pars)
    if re.search('越野赛|机车嘉年华|气氛感|领[导袖]调研|执法检查',title) and '采摘季' not in title:return None,'赛事或监管动态，未作为供货证据'
    # Prefer concrete events over promotional language. Use date phrases only as printed.
    if re.search(SKIP_TITLE,title):return None,'题目偏向加工、宣传或非水果场景'
    if re.search('进口|越南.*直达|海关通关',title):return None,'涉及进口流通，未作为国内产地候选'
    if re.search('更正|撤销|撤回|辟谣|勘误',title):return None,'疑似更正，需回看前文'
    food,group=detect_product(title,pars)
    if not food:return None,'正文和标题未识别到水果品名'
    if not PRODUCTS.search(text):return None,'正文缺少水果品名'
    if re.search('到货|到港|果二代|批发市场|分拣车间',title) or re.search('(?:抵达|到货|批发市场).{0,65}(?:冷库|批发市场|卖完)',text[:400].replace('\n','')):types=['市场行情','产销动态']
    elif re.search('防冻|越冬|寒冻|遮阳网|御寒|防寒|花期',title):types=['天气与物候']
    elif re.search('冬令水果|市场价|价格走势|批发价格',title):types=['市场行情']
    elif re.search('冬藏期|储存并售卖|最佳口感期|最佳赏味期',text):types=['风味与贮藏']
    elif re.search('推介会|推介活动|签约|开麦|助农|拓销路|促脐橙销售|产销对接',title):types=['产销动态','产地观察']
    elif re.search('生产版图|标准建设|技术推广|专项监测',title):types=['产地观察']
    else:types=['采收上市','风味与贮藏','产销动态','产地观察']
    for topic in types:
        scored=[]
        for pos,para in enumerate(pars,1):
            for m in re.finditer(RULES[topic],para):
                around=para[max(0,m.start()-34):m.end()+22]
                if topic=='采收上市' and re.search(r'(?:(?:预计|计划|尚未|暂未|还未|并未|未能|明年|去年|去年同期|有望|还没有|即将)[^。！？”]{0,12})$',para[:m.start()]):continue
                score= max(0,6-pos) + 4*bool(food in around) + 2*bool(PL_REGEX.search(around)) + 2*bool(re.search('眼下|当下|近日|目前|正值|近期|入冬|这几天',around))
                if re.search('采收旺季|集中采摘|全订出|订走|采收上市|批量上市|头茬|采摘上市|口感期|冬藏期|签约|陆续成熟|花期|储存并售卖|刚采摘',m[0]):score+=8
                if re.search(r'提及|比如|回忆|去年|明年|预计|有望',around) and topic=='采收上市':score-=5
                scored.append((score,-pos,-m.start(),m[0]))
        if scored:
            _,j,b,word=max(scored)
            para=pars[-j-1]
            point=-b
            # A short literal excerpt; no summary or invented number.
            # Prefer complete sentences/clauses. Don't show half a date or a cropped quantity.
            breaks=[0]+[m.end() for m in re.finditer('[。！？；]',para)]
            prior=[b for b in breaks if b<=point]
            ahead=[b for b in breaks if b>=point+len(word)]
            start=prior[-1]
            end=ahead[0] if ahead else len(para)
            if end-start<23 and len(prior)>1 and end-prior[-2]<=58:start=prior[-2]
            if point-start>46:
                options=[m.end() for m in re.finditer('[，,、]',para) if point-42<=m.end()<=point-3]
                start=options[0] if options else max(0,point-30)
            if end-start>62:
                stops=[m.start() for m in re.finditer('[，,；。]',para) if point+len(word)+2<=m.start()<=start+61]
                end=stops[-1] if stops else min(len(para),start+60)
            while start and para[start-1].isdigit():start-=1
            if end<len(para) and para[end].isdigit():
                while end>point+len(word) and para[end-1].isdigit():end-=1
            if para[end:end+1] in ('”','」','’'):end+=1
            excerpt=para[start:end].strip()
            check(word in excerpt and excerpt in para,'原文定位失败')
            province,area=reported_area(title,pars)
            names=['巨峰葡萄','石灰脐橙','卡拉红肉脐橙','红肉脐橙','甜查理','白雪公主','红颜','章姬','冰糖心','越心','奶油草莓','脆蜜金桔','滑皮金桔','凤梨释迦','春见','不知火','纽荷尔','阳光玫瑰','芯塘红','脆蜜金柑']
            cues=[x for x in names+['大棚','设施栽培','露地','预冷','库存','分选','分级','合作社','预订','冬藏','冷链','驿站','盲评','客商','化渣','开市','果农','果园'] if x in text]
            terms=[]
            for x in [food,area,*cues]:
                if x in terms or any(x in y for y in terms if y!=x):continue
                if x in text:terms.append(x)
            refs=[dict(term=x,paragraph=next(k for k,p in enumerate(pars,1) if x in p)) for x in terms]
            return dict(product=food,group=group,kind=topic,clue=word,excerpt=excerpt,
                  paragraph=-j,before=start>0,after=end<len(para),tags=cues,area=area,
                  province=province,next=GUIDE[topic],terms=refs,prospects=lead_names(pars)),''
    return None,'未找到兼容的时令或产销信号'
