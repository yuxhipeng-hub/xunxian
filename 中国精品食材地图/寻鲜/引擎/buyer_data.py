"""Only buyer-facing, verified fields go to the shared desktop renderer."""
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from premium import VERSION, screen
from sources import CST
import selling_view
import workbench_search

FRONTEND=Path(__file__).resolve().parents[3]/'产品策划'/'02-寻鲜前端'

def payload(columns,web=None,today=None,*,history=()):
    today=today or datetime.now(CST).date()
    products={}
    versions=[VERSION]
    for data in (columns,web,*history):
        if data is None:
            continue
        passed=screen(data,today)
        for p in passed['products']:
            previous=products.get(p['id'])
            if not previous or previous['premium']['asOf']<p['premium']['asOf']:
                products[p['id']]=p
        versions.append(data['generated'])
    catalogue=next((r['catalogue'] for r in reversed(history) if r.get('catalogue')),None)
    values=list(products.values())
    if catalogue:
        from copy import deepcopy
        values=deepcopy(catalogue.get('discoveries',[]))+deepcopy(catalogue['products'])+values
        import json
        centers=json.loads(Path(__file__).with_name('省级参考点.json').read_text(encoding='utf8'))['points']
        for product in values:
            if not product.get('layers') or not product.get('province'):continue
            key=product['province']
            point=next((coord for province,coord in centers.items() if province.startswith(key)),None)
            if point:product['selection']['area']['provincePoint']=point
    updates=workbench_search.attach(values,history,today)
    return dict(version='|'.join(versions),asOf=today.isoformat(),demo=False,
                label='公开栏目与联网检索' if web or history else '高端水果 · 公开栏目',
                products=values,lookups=updates,**(dict(catalogue={k:catalogue[k] for k in ('coverage','counts','audience','started','discovery','reviewQueue','localFeed') if k in catalogue}) if catalogue else {}))

def snapshot(columns,web=None,today=None,*,history=(),public_nutrition=None):
    data=payload(columns,web,today,history=history)
    if data.get('catalogue') and Path(__file__).with_name('产区底图.json.gz').exists():
        from regions import attach
        attach(data)
    if data.get('catalogue',{}).get('discovery',{}).get('monitor'):
        from local_feeds import HOME,load
        try:data['nutrition']=public_nutrition if public_nutrition is not None else load(HOME/'营养资料.json.gz',{})
        except (ValueError,OSError,EOFError):data['nutrition']={}
    combined={'sellingPoints':[p for report in (web,*history) if report for p in report.get('sellingPoints',[])]}
    points=selling_view.prepare(columns,combined,data['products'],today or datetime.now(CST).date())
    return data,points

def render_board(columns,web=None,today=None,*,open_points=False,history=(),defer=False):
    # Use the workspace's current UI without copying or modifying another window's files.
    data,points=snapshot(columns,web,today,history=history) if not defer else (
        dict(products=[],demo=False),dict(records=[],checks=[],date=''))
    spec=spec_from_file_location('xunxian_buyers',FRONTEND/'render.py')
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return selling_view.attach(module.render(data),points,open_points)
