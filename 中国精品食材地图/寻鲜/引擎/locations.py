"""Historical place-name consistency checks only. Never infer coordinates or supply."""
from collections import defaultdict
from pathlib import Path
import re
import hashlib

VERSION='2023-06-30'
SHA='8a1f867d1cf4a762bd52308fadde660aedbe0f74001c40df2e91cad335e8140c'
REGION=defaultdict(list)
COUNTY=defaultdict(set)
TOWNS=defaultdict(set)
def read():
    source=Path(__file__).parent/'区划参考'/'乡镇村名.tsv'
    if not source.is_file():return
    raw=source.read_bytes().replace(b'\r\n',b'\n')
    if hashlib.sha256(raw).hexdigest()!=SHA:return
    for row in raw.decode('utf8').splitlines():
        code,prov,city,county,town,vill=row.split('\t')
        province=re.sub('省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$','',prov)
        if city in ('市辖区','县','省直辖县级行政区划','自治区直辖县级行政区划') or city==prov:city=''
        key=(province,county)
        REGION[key].append((code,prov,city,town,vill))
        COUNTY[county].add(key)
        TOWNS[town].add(key)
read()

def full_county(text):
    candidates=set()
    for match in re.finditer('[县区市旗]',text):
        end=match.end()
        for start in range(max(0,end-16),end-1):
            name=text[start:end]
            if name in COUNTY and name not in ('市辖区','城区','市中区','郊区','新区','矿区'):
                candidates.update(COUNTY[name])
                break
    return candidates

def town_parent(phrase, paragraph):
    """Use a town to disambiguate an explicitly named county, never to guess a county."""
    possible=set()
    for m in re.finditer('街道|镇|乡',phrase):
        for start in range(max(0,m.end()-22),m.end()-1):
            name=phrase[start:m.end()]
            if name in TOWNS:
                possible.update(TOWNS[name])
                break
    hints={q for q in possible if q[1] in paragraph or
        (len(q[1])>=3 and q[1][-1] in '县区市' and re.search(re.escape(q[1][:-1])+r'(?:是|的|当地|各|产区|种植|，|。)',paragraph))}
    return hints,possible

def check_place(row):
    text=row['location']
    region=(row['province'],row['district'])
    county=region[1]
    if not text:return dict(status='缺少种植地址',ok=False,ref=VERSION)
    if not REGION:return dict(status='缺少有效区划参考',ok=False,ref=VERSION)
    if not REGION.get(region):return dict(status='省县层级待核',ok=False,ref=VERSION)
    village=text.endswith('村')
    has_town=bool(re.search(r'镇|乡|街道',text))
    found=[]
    for code,province,city,town,vs in REGION[region]:
        explicit=town in text
        if has_town and not explicit:continue
        if not explicit and not village:continue
        if village:
            part=text.split(town)[-1] if explicit else text.rsplit(county,1)[-1]
            if part not in vs.split('|'):continue
        found.append((code,province,city,town,explicit))
    if len(found)!=1:
        return dict(status='同名地点待核' if found else '区划未匹配，须复核',ok=False,ref=VERSION)
    code,province,city,town,explicit=found[0]
    location=text[text.index(town):] if explicit else text.rsplit(county,1)[-1]
    # A town inferred from a village name is a hint only. Do not silently insert it into the copied address.
    label='县乡村相符' if village and explicit else '县村名相符' if village else '县乡相符'
    return dict(status=label,ok=True,ref=VERSION,countyCode=code[:6],town=town,
                townExplicit=explicit,city=city,address=province+city+county+location,
                candidates=len(TOWNS[town]))
