"""Build and verify an independent SQLite copy of only the public snapshot."""
from pathlib import Path
from contextlib import closing
import sys, sqlite3, os
root=Path(__file__).resolve().parents[1]
engine=root/'中国精品食材地图/寻鲜/引擎'
sys.path.insert(0,str(engine))
from local_merge import load, amend_projection, BASE, HOME, UPDATE
from catalog_db import release, read_pair

def export(target):
    if target.exists():raise SystemExit(f'目标已存在，请改用新文件名 {target}')
    target.parent.mkdir(parents=True,exist_ok=True)
    delta=load(UPDATE)
    catalogue=load(BASE)['catalogue']
    amend_projection(catalogue,delta)
    expected=delta['stats']
    code=release(catalogue,HOME,path=target,mirror=False)
    if read_pair(target)[0]!=code:raise RuntimeError('公开资料校验失败')
    with closing(sqlite3.connect(target)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise RuntimeError('数据库校验失败')
        for table,count in [('catalogue',expected['total']),('partition',327),('completeness',expected['total'])]:
            actual=db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
            if actual!=count:raise RuntimeError((table,actual,count))
            print(table,actual)
    print('OK',target,code)
if __name__=='__main__':
    export(Path(sys.argv[1]) if len(sys.argv)>1 else root/'output/xunxian.sqlite3')
