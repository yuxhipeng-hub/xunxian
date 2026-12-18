"""Atomic public catalogue. No connection settings, vault data, or buyer notes enter SQLite."""
from pathlib import Path
from contextlib import closing
from hashlib import sha256
from collections import Counter
import gzip,json,os,sqlite3,zlib
ROOT=Path(__file__).resolve().parent
LIVE=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Xunxian-Public'/'public'/'寻鲜.sqlite3'
CLIENT=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Programs/Xunxian-Public/应用文件/中国精品食材地图/寻鲜'
PUBLIC_KEYS=('公开增补.json.gz','营养资料.json.gz','专项核验.json.gz','更新统计.json','营养统计.json')
SCHEMA="""
CREATE TABLE IF NOT EXISTS snapshot(release TEXT PRIMARY KEY,created TEXT,entries INT,details INT,highlights INT,nutrition INT,areas INT);
CREATE TABLE IF NOT EXISTS file_blob(release TEXT,name TEXT,digest TEXT,packed BLOB,PRIMARY KEY(release,name));
CREATE TABLE IF NOT EXISTS catalogue(id TEXT PRIMARY KEY,category TEXT,subcategory TEXT,goods TEXT,name TEXT,details INT,priority INT,origin TEXT,source TEXT,hold TEXT);
CREATE INDEX IF NOT EXISTS product_key ON catalogue(goods,name);
CREATE TABLE IF NOT EXISTS detail(id TEXT,field TEXT,value TEXT,scope TEXT,published TEXT,title TEXT,url TEXT,PRIMARY KEY(id,field));
CREATE TABLE IF NOT EXISTS nutrient(id TEXT,scope TEXT,kind TEXT,metric TEXT,value TEXT,published TEXT,title TEXT,url TEXT);
CREATE INDEX IF NOT EXISTS by_metric ON nutrient(id,metric);
CREATE TABLE IF NOT EXISTS alias(id TEXT,alias TEXT,relation TEXT,scope TEXT,url TEXT,PRIMARY KEY(id,alias,url));
CREATE INDEX IF NOT EXISTS alias_key ON alias(alias);
CREATE TABLE IF NOT EXISTS region(id TEXT,province TEXT,city TEXT,county TEXT,code TEXT,PRIMARY KEY(id,code));
CREATE INDEX IF NOT EXISTS by_region ON region(province,city,county);
CREATE TABLE IF NOT EXISTS trait(id TEXT,kind TEXT,value TEXT,scope TEXT,title TEXT,url TEXT);
CREATE INDEX IF NOT EXISTS by_trait ON trait(id,kind);
CREATE TABLE IF NOT EXISTS completeness(id TEXT PRIMARY KEY,mask INT CHECK(mask BETWEEN 0 AND 31),origin INT,taste INT,season INT,feature INT,nutrition INT);
CREATE TABLE IF NOT EXISTS supplement(id TEXT,kind TEXT,value TEXT,scope TEXT,title TEXT,url TEXT);
CREATE INDEX IF NOT EXISTS by_supplement ON supplement(id,kind);
CREATE TABLE IF NOT EXISTS reviewed_pair(a TEXT,b TEXT,decision TEXT,relation TEXT,reason TEXT,url TEXT,lookup INT,PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS partition(category TEXT,subcategory TEXT,goods TEXT,entries INT,details INT,PRIMARY KEY(category,subcategory,goods));
CREATE TABLE IF NOT EXISTS check_queue(id TEXT PRIMARY KEY,prior TEXT,reason TEXT,query_count INT,url_count INT,updated TEXT);
CREATE TABLE IF NOT EXISTS search_log(id TEXT,query TEXT,url TEXT,title TEXT,match INT,read_ok INT,PRIMARY KEY(id,query,url));
CREATE TABLE IF NOT EXISTS local_lead(region TEXT,query TEXT,title TEXT,url TEXT,PRIMARY KEY(region,query,url));
"""
def read_pair(path=None):
    path=path or LIVE
    if not path.is_file():return None
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            rows=db.execute("SELECT name,digest,packed,release FROM file_blob WHERE release=(SELECT release FROM snapshot ORDER BY rowid DESC LIMIT 1) AND name IN (?,?)",PUBLIC_KEYS[:2]).fetchall()
        if len(rows)!=2 or any(sha256(b).hexdigest()!=d for k,d,b,rev in rows):return None
        values={k:json.loads(gzip.decompress(b))for k,d,b,rev in rows}
        delta,nut=(values[k] for k in PUBLIC_KEYS[:2])
        if delta.get('schema')!=1 or delta['stats']['total']!=nut['stats']['total'] or delta['stats']['partitions']!=327:return None
        return rows[0][3],delta,nut
    except (ValueError,sqlite3.Error,EOFError,KeyError,TypeError,zlib.error,OSError):return None

def installed():
    return (ROOT/'体验版.flag').exists() and ROOT.resolve()==(CLIENT/'引擎').resolve()

def release(c,home,path=None,*,mirror=True):
    from local_feeds import atomic,clock
    from regions import region_paths,regions
    from local_highlights import export_rows
    from harvest_details import CORE
    target=path or LIVE
    target.parent.mkdir(parents=True,exist_ok=True)
    files={k:(home/k).read_bytes()for k in PUBLIC_KEYS}
    pp=c['discoveries']
    nut=json.loads(gzip.decompress(files[PUBLIC_KEYS[1]]))
    stats=json.loads(files['更新统计.json'])
    sanity=json.loads(gzip.decompress(files[PUBLIC_KEYS[0]]))['stats']
    if stats!=sanity or len(pp)!=stats['total'] or len(pp)!=nut['stats']['total'] or stats['partitions']!=327 or stats['details']!=sum(bool(x['lead']['dimensions']) for x in pp):
        raise ValueError('公开资料跨批次，取消同步')
    sig=sha256(b''.join(files.values())).hexdigest()
    names=regions()[0];hold=nut['focusNotes']
    counts=Counter();details=Counter()
    with closing(sqlite3.connect(target,timeout=40))as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM snapshot WHERE release=?',(sig,)).fetchone():
            for t in ('catalogue','detail','nutrient','region','alias','trait','partition','completeness','supplement'):db.execute('DELETE FROM '+t)
            if 'integrity' in nut:
                if set(nut['integrity'])!={p['id']for p in pp}:raise ValueError('完整度与商品编号不匹配')
                checks=json.loads(gzip.decompress(files['专项核验.json.gz'])).get('reviewedPairs',[])
                if any(pair[0] not in nut['integrity'] or pair[1] not in nut['integrity'] for pair in checks):raise ValueError('同名复核发现缺失编号')
                db.execute('DELETE FROM reviewed_pair')
                db.executemany('INSERT INTO reviewed_pair VALUES(?,?,?,?,?,?,?)',checks)
                db.executemany('INSERT INTO completeness VALUES(?,?,?,?,?,?,?)',((i,mask,*[(mask>>j)&1 for j in range(5)]) for i,mask in nut['integrity'].items()))
                db.executemany('INSERT INTO supplement VALUES(?,?,?,?,?,?)',((i,*r)for i,rows in nut.get('depth',{}).items()for r in rows))
            db.executemany('INSERT INTO file_blob VALUES (?,?,?,?)',((sig,k,sha256(v).hexdigest(),v)for k,v in files.items()))
            for p in pp:
                i=p['id'];m=p['lead'];k=(p['category'],p['sub'],p['goods'])
                counts[k]+=1;details[k]+=bool(m['dimensions'])
                db.execute('INSERT INTO catalogue VALUES(?,?,?,?,?,?,?,?,?,?)',(i,*k,p['name'],m['dimensions'],nut['featured'].get(i,{}).get('priority',0),p['origin'],p['ref'],hold.get(i,'')))
                for field in CORE:
                    x=p['layers'].get(field)
                    if not x:continue
                    e=p['evidence'][x['index']]
                    db.execute('INSERT INTO detail VALUES(?,?,?,?,?,?,?)',(i,field,x['value'],e.get('role',''),e.get('date',''),e['title'],e['url']))
                if i in hold or m.get('ambiguous') or m.get('otherCard'):continue
                for path0 in region_paths(p['origin'],p.get('province','')):
                    geo=[names[v]for v in path0]+['','']
                    db.execute('INSERT OR IGNORE INTO region VALUES(?,?,?,?,?)',(i,*geo[:3],path0[-1]))
                for link in [*m.get('nameSources',[]),*nut.get('verifiedAliases',{}).get(i,{}).get('items',[])]:
                    if link.get('alias') and link.get('url'):db.execute('INSERT OR IGNORE INTO alias VALUES(?,?,?,?,?)',(i,link['alias'],link.get('relation',''),link.get('scope',''),link['url']))
            db.executemany('INSERT INTO partition VALUES(?,?,?,?,?)',((*k,v,details[k]) for k,v in counts.items()))
            db.executemany('INSERT INTO nutrient VALUES(?,?,?,?,?,?,?,?)',((i,r['scope'],r['kind'],k,v,r.get('date',''),r['title'],r['url'])for i,panels in nut['products'].items()for r in panels for k,v in r['items']))
            db.executemany('INSERT INTO trait VALUES(?,?,?,?,?,?)',((r[0],r[4],r[5],r[6],r[8],r[9])for r in export_rows(pp,nut['products'],nut['featured'])))
            db.execute('INSERT INTO snapshot VALUES(?,?,?,?,?,?,?)',(sig,clock(),len(pp),stats['details'],len(nut['featured']),len(nut['products']),len(counts)))
            db.execute("DELETE FROM file_blob WHERE release NOT IN(SELECT release FROM snapshot ORDER BY rowid DESC LIMIT 2)")
            if len(counts)!=327 or db.execute('SELECT count(*) FROM catalogue WHERE details>0').fetchone()[0]!=stats['details']:raise ValueError('目录核验失败')
        db.commit()
    if mirror and (CLIENT/'引擎/体验版.flag').is_file():
        public=CLIENT/'本地采集'
        if public.resolve().parent!=CLIENT.resolve():raise OSError('安装目录已重定向')
        # Compatibility for a window started before the SQLite reader was deployed.
        for name in ('专项核验.json.gz','营养资料.json.gz','营养统计.json','更新统计.json','公开增补.json.gz'):
            dst=public/name
            if not dst.is_file() or dst.read_bytes()!=files[name]:atomic(dst,files[name])
        atomic(public/'运行进度.json',json.dumps(dict(最近心跳=clock(),状态='本地数据库已同步',有详情=stats['details']),ensure_ascii=False).encode())
        if not all((public/k).read_bytes()==b for k,b in files.items()):raise OSError('安装版复核未通过')
    return sig
