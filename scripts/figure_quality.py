"""Measure physical typography and inspect unrelated edge crossings in saved SVG."""
import argparse
import math
from pathlib import Path
from common import dump, read_json
from export_svg import parse_svg, NS

def intersection(a,b,c,d):
    ax,ay=b[0]-a[0],b[1]-a[1];bx,by=d[0]-c[0],d[1]-c[1]
    det=ax*by-ay*bx
    if abs(det)<1e-9:return None
    dx,dy=c[0]-a[0],c[1]-a[1]
    t=(dx*by-dy*bx)/det;u=(dx*ay-dy*ax)/det
    if 1e-6<t<1-1e-6 and 1e-6<u<1-1e-6:return [a[0]+t*ax,a[1]+t*ay]
    return None

def check(folder,min_pt=7):
    folder=Path(folder);spec=read_json(folder/'spec.json');mapping=read_json(folder/'content-map.json')
    root=parse_svg(folder/'figure.svg').getroot()
    scale=float(spec.get('width_mm',180))/float(spec.get('canvas',[1200,850])[0])*72/25.4
    texts=[]
    for t in root.xpath('//s:text',namespaces=NS):
        size=float(t.get('font-size',root.get('font-size','0')))
        texts.append({'id':t.get('id'),'pt':round(size*scale,4),'text':''.join(t.itertext()).strip()})
    undersized=[t for t in texts if t['pt']+1e-3<min_pt]
    crossings=[];edges=mapping['edges']
    for i,e in enumerate(edges):
        for f in edges[i+1:]:
            if {e['from'],e['to']} & {f['from'],f['to']}:continue
            for a,b in zip(e['points'],e['points'][1:]):
                for c,d in zip(f['points'],f['points'][1:]):
                    point=intersection(a,b,c,d)
                    if point:crossings.append({'edges':[e['id'],f['id']],'xy':point})
    report={'physical_width_mm':spec.get('width_mm',180),'min_font_pt':min(t['pt'] for t in texts),
            'threshold_pt':min_pt,'undersized_text_count':len(undersized),'undersized_text':undersized,
            'unrelated_edge_crossings':crossings,'pass':not undersized and not crossings,
            'scope':'Straight-line strict-interior crossings only; shared endpoint edges and collinear overlap need visual review. The 7 pt threshold is a local review choice, not a universal journal rule. No biology or aesthetic score is inferred.'}
    dump(folder/'figure-quality.json',report)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--min-pt',type=float,default=7)
    a=p.parse_args();r=check(a.folder,a.min_pt)
    print(f"Min text {r['min_font_pt']:.2f} pt; undersized {r['undersized_text_count']}; crossings {len(r['unrelated_edge_crossings'])}; pass {r['pass']}")
    raise SystemExit(0 if r['pass'] else 2)
