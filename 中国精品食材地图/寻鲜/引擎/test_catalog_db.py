import gzip,hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from catalog_db import read_pair,SCHEMA,PUBLIC_KEYS
from local_merge import preserve_maturity,period
from local_highlights import valid_signal

class DatabaseTest(unittest.TestCase):
    def test_one_release_and_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'本地 库.sqlite3'
            self.assertIsNone(read_pair(f))
            db=sqlite3.connect(f)
            db.executescript(SCHEMA)
            def add(key,value):
                b=gzip.compress(json.dumps(value).encode())
                db.execute('INSERT OR REPLACE INTO file_blob VALUES(?,?,?,?)',
                         ('one',key,hashlib.sha256(b).hexdigest(),b))
                db.commit()
            db.execute("INSERT INTO snapshot(release) VALUES ('one')")
            add(PUBLIC_KEYS[0],dict(schema=1,stats=dict(total=8,partitions=327)))
            self.assertIsNone(read_pair(f))
            add(PUBLIC_KEYS[1],dict(stats=dict(total=7)))
            self.assertIsNone(read_pair(f))
            add(PUBLIC_KEYS[1],dict(stats=dict(total=8)))
            self.assertEqual(read_pair(f)[0],'one')
            db.execute("UPDATE file_blob SET packed=x'0102' WHERE name=?",(PUBLIC_KEYS[0],))
            db.commit()
            self.assertIsNone(read_pair(f))
            db.close()
    def test_keep_relative_season(self):
        source={'season':'比对照早熟一周'}
        normalized=preserve_maturity(source)
        self.assertEqual(normalized,dict(maturity=source['season']))
        self.assertNotIn('maturity',source)
        for t in ('9月中旬','6月至8月','待核'):
            self.assertEqual(preserve_maturity(dict(season=t)),dict(season=t))
        self.assertEqual(period(normalized['maturity']),[])
    def test_scoped_award(self):
        p=dict(id='a',goods='核桃',name='样品甲')
        r=dict(p,kind='award',scope='送评品',title='品鉴会',url='https://example.org/a')
        self.assertTrue(valid_signal(dict(r,text='在三优评选中获优良品种称号'),p))
        self.assertFalse(valid_signal(dict(r,text='参加评选活动'),p))
