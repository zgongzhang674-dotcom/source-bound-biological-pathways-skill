"""Reopen a biological-cartoon export; check provenance, object integrity and layout."""
import argparse
import hashlib
import math
from pathlib import Path
import sys
from lxml import etree as ET
from common import dump, read_json, sha
from export_svg import parse_svg, NS, inches
from pathway import overlaps, segment_hits
from figure_quality import intersection

MARKERS={'activation':'open','inhibition':'bar','binding':None,'association':None,'phosphorylation':'filled',
 'dephosphorylation':'filled','ubiquitination':'filled','recruitment':'open','transport':'filled','transcription':'open',
 'translation':'open','production':'filled','consumption':None,'catalysis':'circle','unknown':None,
 'state_change':'filled','covalent_link':None,'degradation':'filled'}

def audit(folder):
    folder=Path(folder);spec=read_json(folder/'spec.json');m=read_json(folder/'content-map.json')
    tree=parse_svg(folder/'figure.svg');root=tree.getroot();byid={e.get('id'):e for e in root.iter() if e.get('id')}
    checks=[];errors=[]
    def check(ok,label):
        checks.append({'check':label,'pass':bool(ok)})
        if not ok:errors.append(label)
    check(len(tree.xpath('//@id'))==len(byid),'Unique SVG IDs')
    check(not root.xpath('//s:image',namespaces=NS),'No flattened raster artwork')
    check(sha(folder/'spec.json')==m['spec_sha256'],'Replay spec fingerprint')
    for s in m['sources']:check((folder/s['path']).is_file() and sha(folder/s['path'])==s['sha256'],'Actual source snapshot: '+s['id'])
    for saved in m['saved_elements']:
        e=byid.get(saved['id'])
        check(e is not None and hashlib.sha256(ET.tostring(e,method='c14n')).hexdigest()==saved['sha256'],'Saved element integrity: '+saved['id'])
    original={g['id']:g for g in spec['glyphs']}
    check(set(original)=={g['id'] for g in m['glyphs']},'Glyph inventory complete')
    for nid,g in original.items():
        e=byid.get('glyph-'+nid)
        check(e is not None,'Glyph group exists: '+nid)
        if e is None:continue
        check(e.get('data-kind')==g['kind'] and e.get('data-entity')==g.get('entity',nid),'Identity/kind: '+nid)
        check(e.get('data-box')==','.join(str(float(v)) for v in g['box']),'Recorded glyph box: '+nid)
        check(e.get('data-region')==g.get('region','unspecified'),'Compartment: '+nid)
        if g.get('topology'):
            check(e.get('data-topology')==g['topology'],'Declared receptor topology: '+nid)
            regions={r['id']:r for r in spec.get('regions',[])};mem=regions.get(g.get('region'),{})
            x,y,w,h=g['box'];mx,my,mw,mh=mem.get('box',[0,0,0,0])
            check(g.get('transmembrane') and mem.get('kind')=='membrane' and mx<=x and x+w<=mx+mw and y<my and y+h>my+mh,'Receptor spans declared membrane: '+nid)
        if g['symbol']=='complex':
            actual=[c.get('id','')[6:] for c in e if c.tag=='{'+NS['s']+'}g' and (c.get('id') or '').startswith('glyph-')]
            check(set(actual)==set(g['members']),'Actual editable complex children: '+nid)
    for edge in m['edges']:
        eid=edge['id'];e=byid.get('edge-'+eid);marker=MARKERS[edge['type']]
        check(e is not None,'Saved edge exists: '+eid)
        if e is None:continue
        check(e.get('data-from')==edge['from'] and e.get('data-to')==edge['to'] and e.get('data-relation')==edge['type'],'Relation semantics: '+eid)
        check(e.get('marker-end')==('url(#marker-'+marker+')' if marker else None),'Correct relation end: '+eid)
        check(e.get('marker-start') is None and e.get('d')==edge['d'],'Direction and saved geometry: '+eid)
        check(e.get('stroke-dasharray')==('5 4' if edge['dashed'] else None),'Visible uncertainty: '+eid)
    scale=inches(root.get('width'))*72/float(root.get('viewBox').split()[2]);min_pt=spec.get('min_font_pt',7)
    for t in m['texts']:
        e=byid.get(t['id'])
        check(e is not None and [c.text or '' for c in e]==t['lines'],'Actual editable text: '+t['id'])
        if e is not None:check(float(e.get('font-size'))*scale+1e-6>=min_pt,'Physical text size: '+t['id'])
    label_collisions=[]
    for i,t in enumerate(m['texts']):
        for u in m['texts'][i+1:]:
            if overlaps(t['box'],u['box'],-1):label_collisions.append([t['id'],u['id']])
    edge_text_hits=[]
    for edge in m['edges']:
        for t in m['texts']:
            if t['id']=='edge-label-'+edge['id']:continue
            # Exclude the source/target glyph's own text and modification badges.
            if any(t['id'].startswith('label-'+n) or t['id'].startswith('state-'+n) for n in (edge['from'],edge['to'])):continue
            if any(segment_hits(a,b,t['box']) for a,b in zip(edge['points'],edge['points'][1:])):
                edge_text_hits.append([edge['id'],t['id']])
    crossings=[]
    for i,a in enumerate(m['edges']):
        for b in m['edges'][i+1:]:
            if {a['from'],a['to']} & {b['from'],b['to']}:continue
            points=[p for u,v in zip(a['points'],a['points'][1:]) for x,y in zip(b['points'],b['points'][1:]) if (p:=intersection(u,v,x,y))]
            if points:crossings.append({'edges':[a['id'],b['id']],'points':points})
    report={'mechanical_pass':not errors,'checks':checks,'check_count':len(checks),'errors':errors,
     'layout_pass':not label_collisions and not edge_text_hits and not crossings,'label_collisions':label_collisions,
     'edge_text_hits':edge_text_hits,'unrelated_edge_crossings':crossings,'min_font_pt':min(t['font_pt'] for t in m['texts']),
     'scope':'Actual saved elements, source fingerprints and physical type. Curve layout uses 80 sampled segments; text bounds are conservative font metrics. No automated biological truth or structural-accuracy certification. Visual/source review remains required.'}
    dump(folder/'audit.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');a=p.parse_args()
    try:
        r=audit(a.folder);print({k:r[k] for k in ('mechanical_pass','check_count','layout_pass','label_collisions','edge_text_hits','unrelated_edge_crossings','min_font_pt')})
        if r['errors']:print(r['errors'][:10])
        sys.exit(0 if r['mechanical_pass'] and r['layout_pass'] else 2)
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(2)
