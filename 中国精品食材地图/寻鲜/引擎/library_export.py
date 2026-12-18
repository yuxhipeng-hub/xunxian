"""Export an offline, buyer-readable copy of public facts with row-level provenance."""
from pathlib import Path
from collections import defaultdict,Counter
from contextlib import closing
from hashlib import sha256
from urllib.parse import urlparse
import csv,json,sqlite3,zipfile,re,os,tempfile
from catalog_db import LIVE
from local_feeds import HOME,load
from local_merge import AUDIT
from local_highlights import good

FIELDS={'origin':'地点','appearance':'形态','taste':'风味质地','sugar':'糖酸及固形物','shipping':'贮运','season':'时令','maturity':'熟期','spec':'规格及身份'}
SPECIAL={'获奖记录','非遗技艺','同项对照','特色工艺','品种特色'}
NUTRIENT=re.compile('蛋白|脂肪|维生素|胡萝卜素|花青|叶酸|膳食纤维|赖氨酸|氨基酸|矿物质|硒|铁|锌|钙|钾|多酚|黄酮|番茄红素|茶多酚|粗纤维|抗坏血酸|油酸')
def printable(s):
    t=str(s if s is not None else '').strip()
    return "'"+t if t.startswith(('=','+','-','@')) else t
def sheet(file,header,records):
    with file.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(header)
        for row in records:
            assert len(row)==len(header)
            w.writerow(map(printable,row))
def readrows(file):
    return [json.loads(l) for l in file.read_text('utf-8-sig').splitlines()if l.strip()] if file.is_file()else []
def unique(items):
    return list(dict.fromkeys(items))
def eligibility(rec,f,traits,nut):
    # One number can appear both as a detail and a highlight. It earns no second vote.
    types={r['kind']for r in traits}
    reasons=types&SPECIAL
    if rec['hold']:return '归属待核'
    if not rec['details']:return '缺详情'
    if ('风味质地'in types or reasons) and rec['details']>=3 and (nut or '糖酸指标'in types or '采后表现'in types or len(reasons)>=2 or ('风味质地'in types and reasons)):
        return '可对照'
    if types or nut:return '有部分依据'
    return '基础线索'
def generate(dest,extra,live=LIVE):
    dest.mkdir(exist_ok=True,parents=True)
    database=dest/'寻鲜产品库.sqlite3'
    if database.exists():raise FileExistsError('请使用新目录保存独立快照')
    with closing(sqlite3.connect(database,uri=True))as db:
        db.row_factory=sqlite3.Row
        q=db.execute
        q('ATTACH DATABASE ? AS live',(live.resolve().as_uri()+'?mode=ro',))
        q('PRAGMA trusted_schema=OFF')
        q('BEGIN')
        snap=q('SELECT * FROM live.snapshot order by rowid desc limit 1').fetchone()
        extended=bool(q("SELECT 1 FROM live.sqlite_master WHERE type='table' AND name='reviewed_pair'").fetchone())
        extra_tables=('completeness','supplement','reviewed_pair') if extended else ()
        for table in ('catalogue','detail','trait','nutrient','alias','partition','region','snapshot',*extra_tables):
            ddl=q("SELECT sql FROM live.sqlite_master WHERE type='table' and name=?",(table,)).fetchone()[0]
            q(ddl)
            q(f'INSERT INTO main.{table} SELECT * FROM live.{table}'+(' ORDER BY rowid DESC LIMIT 1' if table=='snapshot'else''))
        db.commit()
        q('DETACH DATABASE live')
        assert q('select count(*) from partition').fetchone()[0]==snap['areas']==327
        assert q('select count(*) from catalogue').fetchone()[0]==snap['entries']
        for table in ('detail','trait','nutrient','alias','region'):
            assert q(f'select count(*) from {table} t left join catalogue c using(id) where c.id is null').fetchone()[0]==0
        db.executescript("""
        CREATE TABLE readiness(id TEXT PRIMARY KEY,status TEXT,has_specific_metric INT,has_distinctive_trait INT,source_count INT,review TEXT);
        CREATE INDEX trait_idx ON trait(id);
        CREATE INDEX nutrient_idx ON nutrient(id,metric);
        CREATE INDEX name_idx ON catalogue(goods,name);
        CREATE INDEX alias_idx ON alias(alias);
        CREATE INDEX place_idx ON region(province,city,county);
        CREATE TABLE regional_file(name TEXT PRIMARY KEY,area TEXT,cultivars TEXT,sensory TEXT,metrics TEXT,url TEXT,product_id TEXT);
        CREATE TABLE leads(id TEXT,kind TEXT,clue TEXT,scope TEXT,title TEXT,url TEXT);
        CREATE VIEW selection AS SELECT c.*,r.status,r.has_specific_metric,r.has_distinctive_trait,r.review FROM catalogue c join readiness r using(id);
        CREATE VIEW shortlist AS SELECT * FROM selection WHERE status='可对照' ORDER BY category,subcategory,goods,priority desc,name;
        """)
        products={p['id']:p for p in q('select * from catalogue order by category,subcategory,goods,priority desc,name')}
        byname=defaultdict(list)
        for p in products.values():byname[p['name']].append(p['id'])
        pending=set(load(extra/'cohort.json',[]))
        archive=[]
        for r in readrows(extra/'regional.jsonl'):
            ids=byname.get(r['name'],[])
            if len(ids)>1:continue
            if not ids and not r['extra']:continue
            i=ids[0] if ids else ''
            if i and products[i]['hold']:continue
            # Keep passages together. The figures may refer to different grades in one annex.
            archive.append([r['name'],r['area'],r['cultivars'],r['sensory'],r['metrics'],r['url'],i])
        db.executemany('insert into regional_file values(?,?,?,?,?,?,?)',archive)
        sheet(dest/'04 目录外线索.csv',['产品','原保护范围','品种或种源','感官要求摘录','理化要求摘录（含等级）','原文'],(a[:-1] for a in archive if not a[-1]))
        links=[]
        for r in readrows(extra/'leads.jsonl'):
            p=products.get(r['id'])
            if not p or p['goods']!=r['goods']or p['name']!=r['name']or p['hold']:continue
            if 'organisation'in r:kind='展会或推介线索';place=r['organisation']
            else:kind='地标文件列名';place=r['area']+' · '+r['product']
            links.append([r['id'],kind,place,r['scope'],r['title'],r['url']])
        if extended:
            links.extend(list(r) for r in q("SELECT * FROM supplement WHERE kind IN ('生产经营单位','申请机构','名录经营单位') ORDER BY kind DESC,id"))
        db.executemany('insert into leads values(?,?,?,?,?,?)',links)
        sheet(dest/'05 寻访线索.csv',['分区','名称','线索类别','公开单位或地方产品','适用范围','资料','链接','编号'],([products[i]['goods'],products[i]['name'],*item,i] for i,*item in links))
        fields=defaultdict(dict);ts=defaultdict(list);ns=defaultdict(list);aliases=defaultdict(list)
        for r in q('select * from detail'):fields[r['id']][r['field']]=r
        for r in q('select * from trait'):ts[r['id']].append(r)
        for r in q('select * from nutrient'):ns[r['id']].append(r)
        for r in q('select * from alias'):aliases[r['id']].append(r)
        neighbours=defaultdict(set)
        pairs={}
        def relate(i,j,why,url):
            if i==j:return
            key=tuple(sorted((i,j)))
            pairs.setdefault(key,(why,url))
            if key in distinct:return
            neighbours[i].add(j);neighbours[j].add(i)
        distinct={tuple(sorted((r['a'],r['b'])))for r in q("SELECT a,b FROM reviewed_pair WHERE decision='明确分开'")}if extended else set()
        scoped={(p['goods'],p['name']):p['id'] for p in products.values()}
        for i,p in products.items():
            for link in aliases[i]:
                j=scoped.get((p['goods'],link['alias']))
                if j:relate(i,j,'同分区原文关联名 · '+str(link['relation']),link['url'])
            for j in byname[p['name']]:
                if products[j]['category']==p['category']:relate(i,j,'同大类跨分区同名，需检查是否同物','')
            name=p['name'];g=p['goods']
            if name.endswith(g)and len(name)>len(g)+1:
                j=scoped.get((g,name[:-len(g)]))
                if j:relate(i,j,'去掉品类后缀后同名，需查原始编号','')
        db.execute('create table name_review(left_id TEXT,right_id TEXT,basis TEXT,link TEXT,primary key(left_id,right_id))')
        db.executemany('insert into name_review values(?,?,?,?)',((a,b,why,u) for (a,b),(why,u) in pairs.items()))
        sheet(dest/'10 同名及别名核对.csv',['分区甲','名称甲','分区乙','名称乙','核查缘由','关联证据','原出处甲','原出处乙','编号甲','编号乙'],([products[i]['goods'],products[i]['name'],products[j]['goods'],products[j]['name'],why,u,products[i]['source'],products[j]['source'],i,j]for (i,j),(why,u)in pairs.items()))
        picked=set()
        def proofrows():
            for i,p in products.items():
                for table,arr in [('基础资料',fields[i].values()),('选品依据',ts[i]),('指标',ns[i]),('原文关联名',aliases[i])]:
                    for r in arr:
                        z=dict(r)
                        field=FIELDS.get(z.get('field')) or z.get('kind') or z.get('relation')
                        yield [p['goods'],p['name'],table,field,z.get('metric',''),z.get('value',z.get('alias','')),z.get('scope',''),z.get('published',''),z.get('title',''),z['url'],i]
        sheet(dest/'03 逐项出处.csv',['分区','产品','资料','类型','指标','内容（保留原单位）','适用范围','来源日期','来源','原文','编号'],proofrows())
        totals=Counter();coverage=defaultdict(Counter);pick=[];allrows=[];needs=[];check=[];original=Counter();cats=defaultdict(Counter)
        counts=Counter()
        for i,p in products.items():
            f={k:r['value']for k,r in fields[i].items()};t=ts[i];nut=ns[i]
            level=eligibility(p,f,t,nut)
            top=[r for r in t if r['kind'] in SPECIAL and good(r['value'])]
            verified=[r for r in nut if NUTRIENT.search(r['metric'])]
            sources=unique(r['url'] for r in [*top,*fields[i].values(),*nut] if r['url'])
            target=p['goods'];name=p['name'];why=p['hold']or''
            if not why and not p['details']:why='查原文、别名和分区'
            if not why and not t:why='补风味或选品差异'
            if not why and not (p['origin'] or f.get('season')):why='补产地和上市窗口'
            if not why and not nut:why='缺带口径的指标'
            alias=' / '.join(unique(r['alias']for r in aliases[i]))
            summary=' ｜ '.join(unique(r['value']for r in top)[:3])
            if not summary:
                summary=' ｜ '.join(unique(r['value']for r in t if r['kind']not in ('辨识特征','成分指标'))[:2])
            figures=' ｜ '.join(unique('【'+r['kind']+'】'+r['metric']+' '+r['value']for r in [*verified,*nut])[:5])
            limits=' ｜ '.join(unique(r['scope']for r in [*top,*verified,*nut] if r['scope'])[:4])
            key=[p['category'],p['subcategory'],target]
            part=coverage[tuple(key)]
            for c in (totals,part,cats[p['category']]):
                c['档案']+=1;c[level]+=1;c['有详情']+=int(bool(p['details']));c['有选品依据']+=int(bool(t))
                c['有明确特色']+=int(bool(top));c['有成分或理化指标']+=int(bool(nut));c['有营养或特征成分']+=int(bool(verified));c['有地点']+=int(bool(p['origin']));c['有时令']+=int('season'in f)
            if i in pending:
                original[level]+=1
                if p['details']:
                    original['已补字段']+=1
                    if set(f)<=set(('origin','spec')) and not top and not nut:original['仅身份地点等']+=1
                    if t:original['增加选品依据']+=1
            q('insert into readiness values(?,?,?,?,?,?)',(i,level,int(bool(verified)),int(bool(top)),len(sources),why))
            row=[*key,name,level,summary,f.get('taste',''),figures,limits,p['origin'],f.get('season','').removeprefix('时令 · '),f.get('maturity',''),f.get('shipping',''),f.get('appearance',''),f.get('sugar',''),f.get('spec',''),alias,len(sources),why,next(iter(sources),p['source']),i]
            allrows.append(row)
            if level=='可对照' and counts[target]<4 and not picked.intersection(neighbours[i]):
                counts[target]+=1;pick.append(row);picked.add(i)
            if p['details']==0:
                needs.append([*key,name,level,why,alias,p['source'],i])
            if i in pending:check.append(row)
        cols=['大类','二级','商品分区','产品名称','资料状态','选品依据','风味质地','指标摘选','指标或特色适用范围','地点（含试种、保护范围）','时令','熟期','贮运','形态','糖酸及固形物','规格及身份','关联名','资料网址数','下一步核对','首条依据','编号']
        sheet(dest/'01 先看这些.csv',cols,pick)
        sheet(dest/'02 选品总表.csv',cols,allrows)
        sheet(dest/'06 缺详情及待核.csv',['大类','二级','分区','名称','状态','复核原因','关联名','原出处','编号'],needs)
        headings=['档案','可对照','有部分依据','基础线索','缺详情','归属待核','有详情','有选品依据','有明确特色','有成分或理化指标','有营养或特征成分','有地点','有时令']
        sheet(dest/'07 分区覆盖.csv',['大类','二级','商品分区',*headings],([*key,*[v[h]for h in headings]] for key,v in coverage.items()))
        if check:sheet(dest/'08 原缺项跟进.csv',cols,check)
        sheet(dest/'09 大类覆盖.csv',['大类',*headings],([key,*[v[h]for h in headings]]for key,v in cats.items()))
        db.commit()
        assert len(coverage)==327 and len(allrows)==snap['entries'] and totals['有详情']==snap['details']
        assert q('pragma integrity_check').fetchone()[0]=='ok'
        assert q("select count(*) from readiness where status='可对照'").fetchone()[0]==totals['可对照']
        assert not q("select 1 from catalogue where goods='鳙鱼' and name='江川大头鱼'").fetchone()
        assert q("select count(*) from trait where value like '%单果重%'").fetchone()[0]==0
        extra_n=sum(not a[-1] for a in archive)
        n_rows=q('select count(*) from nutrient').fetchone()[0]
        print('pairs',len(pairs),'snapshot',dict(snap),'rows',totals,'old',original,'sections',len(counts),'picks',len(pick),'thin',sum(v['有详情']<=1 for v in coverage.values()),'regional',len(archive),'extra',extra_n,'leads',len(links),'measures',n_rows)
        print('fruit',cats['水果'],'deep',len([x for x in coverage.values()if x['有营养或特征成分']]),'distinct',len([x for x in coverage.values()if x['有明确特色']]))
        info=f"""寻鲜  |  选品资料库
{snap['created'][:10]} 本地快照    共 {len(cats)} 大类、{len(coverage)} 个商品分区

先打开「01 先看这些.csv」。每个具备可对照资料的分区最多取前四条，本版共 {len(pick):,} 条，涉及 {len(counts)} 个分区。可在 Excel 里按分区筛选。顺序侧重差异、工艺、荣誉和资料充分程度，克重不计作卖点。品质好坏和是否在售仍需通过样品与供应商核实。

「02 选品总表」有 {len(allrows):,} 条档案。档案按名称及分区组织，地方商品、品种、育种材料、别称可能重叠，不能当作全国独立商品数。用末列编号在「03 逐项出处」查每项依据与适用范围。不同名称共享来源时，不要直接合并品种。

如何读状态
  可对照  {totals['可对照']:,} 条。至少三个基础字段，有风味或特色，并有成分、糖酸、贮运数据或其他差异依据。
  有部分依据  {totals['有部分依据']:,} 条。有至少一项选品依据或成分记录，仍欠关键资料。
  基础线索  {totals['基础线索']:,} 条。只有基础描述、产地、身份或规格等信息。
  缺详情  {totals['缺详情']:,} 条。保留原链接供追查。
  归属待核  {totals['归属待核']:,} 条。优先核实名称与食用类型，暂不要选用。

如何读数据
  {totals['有明确特色']:,} 条带有品种特色、明确对照、获奖、非遗或工艺依据。非遗须核对具体项目和技艺主体。产量名次不能外推到风味。
  {totals['有成分或理化指标']:,} 条有成分或理化指标，共 {n_rows:,} 个数值，含标准限值、登记资料和研究数据。按指标名筛选，有 {totals['有营养或特征成分']:,} 条涉及维生素、蛋白、脂肪、矿物质、纤维、多酚等。可溶性固形物不能直接当成总糖。对照前核实鲜干基、试验年份、部位、品级和单位。
  地点包括试种、原产地及保护地域。历史登记、推广、参展、名录和地理标志保护要求均不能证明当季有货或已获得标志使用权。
  品种专属成分与品类通用参考分开。本包只带具体对象的资料。跨产地、季节、批次的实测值不能互换。

继续找货
  「04 目录外线索」另有 {extra_n} 个未按名称匹配到固定目录的地方产品。保留原文范围及分级要求，未计入总表。可能含同物异名。
  「05 寻访线索」有 {len(links)} 条推介单位或文件列名，适合进一步联系或核对。未作为供货确认。
  「06 缺详情及待核」列出仍未取得详情的 {len(needs):,} 条。「07 分区覆盖」与「09 大类覆盖」可按可对照数升序找薄弱品类。「08 原缺项跟进」保留本轮开始前的 {len(check):,} 个编号及最新状态。

  「10 同名及别名核对」列出 {len(pairs):,} 对可能有关联的记录供核查。优先表尽量避免重复展示，主库独立保留来源、品种和产区。

技术交接
  SQLite 文件可独立查询。catalogue 为档案，detail 为逐项详情，nutrient 为检测和标准，trait 为特色及依据，alias 为关联名，region 为地点，partition 为分区，leads 为寻访线索。以 id 联结。selection 视图含资料状态，shortlist 视图含全部可对照记录。regional_file 为地方保护文件摘录，product_id 为空表示目录外线索。文件不含账号配置、密钥、采购笔记或个人品评。
  所附原文链接指向文件或页面，联网可查。采集范围和公开资料仍有缺口。使用资料时请核查最新公告和原文件。
  数据批次 {snap['release']}
"""
        if extended:
            from product_quality import DIMENSIONS
            counts=Counter(r['decision'] for r in q('SELECT decision FROM reviewed_pair'))
            sheet(dest/'11 同名及别名复核结论.csv',['分区甲','名称甲','分区乙','名称乙','处置','关系范围','判据','可定向回查','复核依据','原出处甲','原出处乙','编号甲','编号乙'],
                ([products[i]['goods'],products[i]['name'],products[j]['goods'],products[j]['name'],decision,relation,why,'是' if lookup else '否',u,products[i]['source'],products[j]['source'],i,j] for i,j,decision,relation,why,u,lookup in q('SELECT * FROM reviewed_pair ORDER BY decision DESC,rowid')))
            sheet(dest/'12 分区五项覆盖.csv',['大类','小类','商品分区','档案总数','五项齐全','完整率',*DIMENSIONS,'还缺一项'],
                ([a,b,g,n,m,f'{100*m/n:.2f}%',*values]for a,b,g,n,m,*values in q("""SELECT c.category,c.subcategory,c.goods,count(*),sum(h.mask=31),sum(h.origin),sum(h.taste),sum(h.season),sum(h.feature),sum(h.nutrition),sum(h.mask IN (15,23,27,29,30)) FROM catalogue c JOIN completeness h USING(id) GROUP BY c.category,c.subcategory,c.goods ORDER BY 1,2,3""")))
            masks=dict(q('SELECT id,mask FROM completeness'))
            assert set(masks)==set(products)
            sheet(dest/'13 逐品五项复核.csv',['大类','分区','名称','实有项数','缺项或待核',*DIMENSIONS,'需复核原因','原文','编号'],
                ([p['category'],p['goods'],p['name'],m.bit_count(),'、'.join(k for j,k in enumerate(DIMENSIONS) if not m&(1<<j)),*['有' if m&(1<<j) else ''for j in range(5)],p['hold'],p['source'],i]for i,m in sorted(masks.items(),key=lambda x:-x[1].bit_count())for p in (products[i],)))
            sheet(dest/'14 选样与栽培依据.csv',['大类','商品分区','名称','资料类型','摘项','适用范围','来源标题','原文','编号'],
                ([products[i]['category'],products[i]['goods'],products[i]['name'],*fields,i]for i,*fields in q("SELECT * FROM supplement WHERE kind NOT IN ('生产经营单位','申请机构','名录经营单位') ORDER BY id,kind")))
            db.execute('CREATE INDEX by_supplement ON supplement(id,kind)')
            db.execute('CREATE VIEW full_profiles AS SELECT c.* FROM catalogue c JOIN completeness v USING(id) WHERE v.mask=31')
            db.commit()
            full=sum(m==31 for m in masks.values())
            info=f"""五项核对
本批共 {len(masks):,} 份档案，其中 {full:,} 份五项齐全，完整率 {full/len(masks):.2%}。目标为全库 95%。分区数量、单项详情数和可对照状态都不能替代完整率。
完整记录需同时有产地、风味质地、明确月份、独立特色和定量营养资料。试验地点、适种区、克重、成熟天数、品类参考及单独的可溶性固形物均不能替代相应字段。不同来源可能对应不同年份、地域和样品。标准限值不代表实测。
「11」列出上一批 {sum(counts.values())} 对逐对复核结论。其中 {counts['明确同物']} 对在所列范围内同物，{counts['明确分开']} 对应分开，{counts['待复核']} 对证据不足。仅限同一地区产品或同类名称的关系，不推断具体品种相同。表 10 是当前数据库按名称规则重新生成的候选，包含已判定对象。
「12」列出全部 327 个分区，「13」逐条列出具体缺项，「14」单列品质对照、适种区域及采收验样依据。表 05 区分申请机构和生产经营单位，均需另核供货情况。
数据库补充表为 completeness、reviewed_pair 和 supplement。full_profiles 视图可直接查询五项齐全的档案。

"""+info
        (dest/'00 阅读说明.txt').write_text(info,'utf-8-sig')
    files=sorted(dest.iterdir())
    assert len(files)>=10
    (dest/'校验.sha256').write_text(''.join(sha256(x.read_bytes()).hexdigest()+'  '+x.name+'\n' for x in files),'utf8')
def package(out,extra):
    out.parent.mkdir(exist_ok=True,parents=True)
    if out.exists() or out.with_suffix('.zip').exists():raise FileExistsError('输出已存在，请更换批次名')
    with tempfile.TemporaryDirectory(dir=out.parent)as temp:
        folder=Path(temp)/out.name
        generate(folder,extra)
        z=Path(temp)/'source.zip'
        with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=5)as a:
            for f in sorted(folder.iterdir()):a.write(f,out.name+'/'+f.name)
        with zipfile.ZipFile(z)as a:assert a.testzip()is None
        folder.rename(out);z.rename(out.with_suffix('.zip'))
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    package(parser.parse_args().directory,HOME/'补充索引')
