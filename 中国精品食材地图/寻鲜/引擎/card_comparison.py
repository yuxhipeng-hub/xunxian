"""Compare only paired numeric cells, retaining units and the original sample scope."""
from collections import defaultdict
from decimal import Decimal as D
import unicodedata,re
def norm(s):return re.sub(r'[\s\u200b\ufeff]+','',unicodedata.normalize('NFKC',s)).replace('μ','µ')
N=r'(?:0|[1-9]\d{0,5})(?:\.\d{1,6})?'
U=r'(?:mg/100g|mg/kg|g/100g|g/kg|µg/100g|µg/kg|mg/g|µg/g|%)'
CELL=re.compile('('+N+')('+U+')')
LIMITS={'%':100,'g/100g':100,'g/kg':1000,'mg/100g':100000,'mg/kg':1000000,'mg/g':1000,'µg/100g':100000000,'µg/kg':1000000000,'µg/g':1000000}
fmap={'mg/100g':1,'mg/kg':.1,'g/100g':1000,'g/kg':100,'mg/g':100,'µg/100g':.001,'µg/kg':.0001,'µg/g':.1,'%':1000}
def key(k):
 x=norm(k)
 return '维生素C' if x.lower() in ['vc','vitaminc','vitc','维生素c']else x
def nice(k):return k.replace('(','（').replace(')','）').replace('谷氨酸+天冬氨酸（鲜味氨基酸）','谷氨酸与天冬氨酸合计')
def fmt(num,u):return num+(''if u=='%'else ' ')+u
def rank(k):
 for j,p in enumerate(('维生素|胡萝卜素|膳食纤维|花青素|花色苷|维生素','蛋白质|谷氨酸|呈味氨基酸|鲜味氨基酸|必需氨基酸|赖氨酸','^钾$|^钙$|^铁$|^锌$|^镁$|^硒$|DHA|EPA|不饱和脂肪酸','多酚|总酚|总黄酮|橙皮苷|多糖|氨基酸|亚油酸','固形物|糖|酸|干物质|淀粉','粗纤维|脂肪|水分|胆固醇')):
  if re.search(p,k):return 90-10*j
 return 20
def option(name,k,a,b,judgment,up):
 k=key(k)
 if len(k)>39 or not re.fullmatch('[\u4e00-\u9fffA-Za-z0-9β（）()+/、,-]+',k):return '指标异常'
 ma,mb=CELL.fullmatch(a),CELL.fullmatch(b)
 if not ma or not mb:return '限值、区间或缺单位'
 if ma[2]!=mb[2]:return '计量单位不一致'
 x,y,u=D(ma[1]),D(mb[1]),ma[2]
 if min(x,y)<=0 or x==y:return '相同值或零值'
 if max(x,y)>LIMITS[u] or max(x,y)>10*min(x,y):return '量级异常'
 if k.startswith('r-'):return '符号不明确'
 if (k in ['维生素B1','维生素B2'] and float(max(x,y))*fmap[u]>5) or (k=='铁' and name=='献县桑葚'):return '量级或干鲜基准待核'
 if '维生素C'in k and float(max(x,y))*fmap[u]>600:return '维生素C量级待核'
 if re.search('(?<!β-)胡萝卜素',k)and u=='%':return '单位待核'
 if re.search('低于|小于',judgment)and x>y or re.search('高于|大于',judgment)and x<y:return '结论与数值相反'
 if not re.fullmatch('(?:优于|高于|低于|大于|小于|符合|接近)(?:参照|参考)值',judgment):return '非标准结论'
 for a1,b1,u1 in up.get(k,[]):
  if not (re.fullmatch(N,a1)and re.fullmatch(N,b1)and D(a1)==x and D(b1)==y and u1==u):return '上下表不一致'
 if re.search('水分|粗纤维|胆固醇|脂肪$|^总酸|^可滴定酸',k):f=0
 else:f=4 if x>y else 0
 return dict(metric=k,sample=a,reference=b,unit=u,table_checked=bool(up.get(k)),score=rank(k)+f+20*int(bool(up.get(k))),text=nice(k)+'实测'+fmt(ma[1],u)+'，同表类比参照值为'+fmt(mb[1],u))

def paired(c,top,bottom,names,lab):
    if len(names)<2 or any(norm(x)!=norm(c['name']) for x in names) or len(lab)!=1:return
    report=lab[0]
    if not report.get('date')or not report.get('scope','').startswith('营养品质鉴定报告'):return
    if not re.fullmatch('CAQS-MTYX-[0-9]{7,12}',c['cert']):return
    upper=defaultdict(set);opts=defaultdict(list);invalid=set()
    for row in top:
        if len(row)!=3:continue
        k,a,b=map(norm,row)
        m=re.fullmatch(r'(.+)\(('+U+r')\)',k)
        if m:upper[key(m[1])].add((a,b,m[2]))
    for row in bottom:
        if len(row)!=4:continue
        k,a,b,j=map(norm,row)
        z=option(c['name'],k,a,b,j,upper)
        if isinstance(z,str)or not z['table_checked']:invalid.add(key(k));continue
        if not any(key(metric)==key(k) and norm(v)==a for metric,v in report['items']):continue
        if not re.search(r'蛋白|维生素|氨基酸|赖氨酸|谷氨酸|膳食纤维|不饱和脂肪酸|花青素|胡萝卜素|总糖|可溶性糖|油酸|多酚|总酚|总黄酮|黄酮|花色苷|橙皮苷|淀粉|^钙$|^钾$|^铁$|^硒$|^镁$|^锌$|DHA|EPA',key(k)):continue
        opts[key(k)].append(z)
    chosen=sorted([v[0]for k,v in opts.items()if len(v)==1 and k not in invalid],key=lambda z:-z['score'])
    if not chosen:return
    s='登记样品的'+chosen[0]['text']
    if len(chosen)>1 and len(s)+len(chosen[1]['text'])<145:s+='。'+chosen[1]['text']
    return dict(kind='comparison',title='农产品质量安全中心 · '+c['name']+' · '+c['cert'],url=c['url'],date=report['date'],text=s,scope=report['scope']+'。限该样品与同表类比参照值对照，不代表总体均值或显著差异。')
def from_document(c,doc):
    """Read independently from both tables. Never use the reference as a measured value."""
    names=[];top=[];bottom=[]
    for tab in doc.xpath('//table[not(.//table)]'):
        part=None
        for row in tab.xpath('.//tr'):
            a=[''.join(td.text_content().split())for td in row.xpath('./td|./th')]
            if not a:continue
            if '产品名称' in a[0] and len(a)>1:names.append(a[1])
            if '实测值'in a and '类比参照值'in a:
                part=top if len(a)==3 else bottom if len(a)==4 else None
            elif part is not None and len(a)in(3,4) and re.search(r'\d',a[1]):part.append(a)
    return paired(c,top,bottom,names,[p for p in c['nutrition']if p.get('date')])
