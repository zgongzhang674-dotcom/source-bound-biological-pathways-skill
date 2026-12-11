"""Source-bound biological cartoons with editable molecular composition and curved paths.

Schematic geometry is not a molecular structure. No scientific relationships are inferred.
"""
import argparse
import copy
import math
from pathlib import Path
import shutil
import sys
from lxml import etree as ET
from PIL import ImageFont
from common import dump, read_json, sha, identifier, number, font_for
from export_svg import render
from pathway import elem, layer, draw_text, wrapped, contains, box, overlaps, REL, MARKERS

SVG='http://www.w3.org/2000/svg'
RELATIONS={**REL,'state_change':('filled','State change'),'covalent_link':(None,'Covalent linkage'),'degradation':('filled','Degradation')}
SYMBOLS={'protein','adaptor','complex','compound','dna','proteasome','process','membrane','receptor','chain','vesicle'}

def evidence(obj,sources):
    refs=obj.get('evidence',[])
    if not refs or any(r.get('source') not in sources or not str(r.get('locator','')).strip() for r in refs):
        raise ValueError('Actual source and locator required: '+obj['id'])

def port(obj,side):
    if side in obj.get('ports',{}):return list(obj['ports'][side])
    if obj.get('symbol')=='chain':
        axis=0 if side in ('left','right') else 1
        target=(min if side in ('left','top') else max)(p[axis] for p in obj['points'])
        points=[p for p in obj['points'] if p[axis]==target]
        return [sum(p[k] for p in points)/len(points) for k in (0,1)]
    x,y,w,h=obj['box']
    return {'left':[x,y+h/2],'right':[x+w,y+h/2],'top':[x+w/2,y],'bottom':[x+w/2,y+h]}[side]

def geometry(spec):
    W,H=spec['canvas'];objects={}
    for obj in spec.get('regions',[])+spec['glyphs']:
        obj['box']=box(obj['box']);identifier(obj['id'])
        if obj['id'] in objects:raise ValueError('Duplicate object ID')
        if not contains([8,55,W-16,H-65],obj['box']):raise ValueError('Object outside drawing canvas: '+obj['id'])
        objects[obj['id']]=obj
    for obj in objects.values():
        parent=obj.get('parent')
        if parent and (parent not in objects or not contains(objects[parent]['box'],obj['box'])):
            raise ValueError('Invalid parent containment: '+obj['id'])
        seen={obj['id']};current=parent
        while current:
            if current in seen:raise ValueError('Parent cycle')
            seen.add(current);current=objects[current].get('parent')
    for g in spec['glyphs']:
        if g.get('symbol') not in SYMBOLS:raise ValueError('Unknown biological symbol: '+g['id'])
        if not g.get('kind') or not g.get('label'):raise ValueError('Explicit biological kind and label required')
        if g.get('variant') and not g.get('state_evidence'):raise ValueError('Shape-state variation requires its own source evidence')
        for side,point in g.get('ports',{}).items():
            if side not in ('left','right','top','bottom') or len(point)!=2 or not all(math.isfinite(float(v)) for v in point):
                raise ValueError('Invalid explicit contour port: '+g['id'])
            x,y,w,h=g['box']
            if not (x<=point[0]<=x+w and y<=point[1]<=y+h):raise ValueError('Contour port outside glyph box: '+g['id'])
        if g.get('topology') and (g['symbol']!='receptor' or g['topology'] not in ('single_pass','seven_pass') or not g.get('topology_evidence')):
            raise ValueError('Receptor topology requires a supported type and its own evidence')
        if g.get('transmembrane'):
            membrane=objects.get(g.get('region'))
            if g['symbol']!='receptor' or membrane is None or membrane.get('kind')!='membrane':
                raise ValueError('Transmembrane receptor must identify a membrane region')
            x,y,w,h=g['box'];mx,my,mw,mh=membrane['box']
            if not (mx<=x and x+w<=mx+mw and y<my and y+h>my+mh):
                raise ValueError('Transmembrane receptor must span both membrane faces')
            if not g.get('topology'):raise ValueError('Spanning receptor requires explicit source-supported topology')
        elif g.get('region'):
            region=objects.get(g['region'])
            if region is None or not contains(region['box'],g['box']):raise ValueError('Glyph outside its declared biological region')
            for excluded in region.get('excludes',[]):
                if excluded not in objects:raise ValueError('Unknown excluded compartment')
                if overlaps(g['box'],objects[excluded]['box']):raise ValueError('Glyph occupies an excluded biological compartment')
        if g['symbol']=='complex':
            children=[c['id'] for c in spec['glyphs'] if c.get('parent')==g['id']]
            if not children or set(children)!=set(g.get('members',[])):raise ValueError('Complex membership must match explicit child glyphs')
    edgeids=set()
    for edge in spec.get('edges',[]):
        identifier(edge['id'])
        if edge['id'] in edgeids or edge['id'] in objects:raise ValueError('Duplicate edge ID')
        edgeids.add(edge['id'])
        if edge.get('type') not in RELATIONS:raise ValueError('Unknown relation type')
        if edge.get('from') not in objects or edge.get('to') not in objects:raise ValueError('Dangling edge')
        if edge['from'] not in {g['id'] for g in spec['glyphs']} or edge['to'] not in {g['id'] for g in spec['glyphs']}:raise ValueError('Relations must reference biological glyphs, not layout panels')
        if edge.get('certainty','supported') not in ('supported','uncertain'):raise ValueError('Invalid certainty')
        a,b=objects[edge['from']],objects[edge['to']]
        if edge['type']=='transport':
            if not a.get('entity') or a.get('entity')!=b.get('entity') or a['kind']!=b['kind'] or a.get('region')==b.get('region') or not a.get('region') or not b.get('region'):
                raise ValueError('Transport requires the same entity in two explicit distinct regions')
        if edge['type']=='catalysis' and b['kind']!='process':raise ValueError('Catalysis must target a process')
        if edge['type']=='production' and a['kind']!='process':raise ValueError('Production must start at a process')
        if edge['type']=='consumption' and b['kind']!='process':raise ValueError('Consumption must end at a process')
        if edge['type'] in ('phosphorylation','dephosphorylation','ubiquitination') and b['kind'] in ('gene','rna'):
            raise ValueError('Protein modification cannot target a gene/RNA identity')
        for key in ('from_port','to_port'):
            if edge.get(key) not in ('left','right','top','bottom'):raise ValueError('Explicit border ports required')
        controls=edge.get('controls')
        if controls is not None and (len(controls)!=2 or any(len(p)!=2 for p in controls)):raise ValueError('Cubic curves require exactly two [x,y] controls')
        for p in controls or []:
            if not (5<=p[0]<=W-5 and 55<=p[1]<=H-5):raise ValueError('Curve control outside canvas')
    return objects

def edge_path(edge,objects):
    start=port(objects[edge['from']],edge['from_port']);end=port(objects[edge['to']],edge['to_port'])
    # A small visible gap keeps inhibition bars clear of the target outline.
    if edge['type']=='inhibition':
        dx,dy={'left':[-7,0],'right':[7,0],'top':[0,-7],'bottom':[0,7]}[edge['to_port']]
        end=[end[0]+dx,end[1]+dy]
    controls=edge.get('controls')
    if controls:
        p,q=controls
        d=f'M {start[0]} {start[1]} C {p[0]} {p[1]} {q[0]} {q[1]} {end[0]} {end[1]}'
        points=[]
        for i in range(81):
            t=i/80;u=1-t
            points.append([u**3*start[k]+3*u*u*t*p[k]+3*u*t*t*q[k]+t**3*end[k] for k in (0,1)])
    else:
        d=f'M {start[0]} {start[1]} L {end[0]} {end[1]}';points=[start,end]
    return d,points

def build(spec_path,out,do_render=True):
    path=Path(spec_path).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    spec=read_json(path)
    if spec.get('data_encoding'):raise ValueError('Use pathway.py/chart.py for numerical mappings; bioscene colors identify entities only')
    W,H=spec['canvas'];width=number(spec['width_mm'],'width');height=number(spec['height_mm'],'height')
    if min(W,H,width,height)<=0 or abs((width/height)/(W/H)-1)>.005:raise ValueError('Physical aspect ratio mismatch')
    scale=width/W*72/25.4;minimum=spec.get('min_font_pt',7)
    sources={};manifest=[];normalized=copy.deepcopy(spec)
    for source in normalized['sources']:
        sid=identifier(source['id']);src=(path.parent/source['path']).resolve()
        if sid in sources or not src.is_file():raise ValueError('Missing/duplicate actual source')
        dest=out/'sources'/(sid+src.suffix);dest.parent.mkdir(exist_ok=True)
        if src!=dest:shutil.copyfile(src,dest)
        source['path']=str(dest.relative_to(out)).replace('\\','/')
        sources[sid]=source;manifest.append({**source,'sha256':sha(dest)})
    objects=geometry(spec)
    for obj in list(objects.values())+spec.get('edges',[]):
        evidence(obj,sources)
        if obj.get('state_evidence'):evidence({'id':obj['id']+'-state','evidence':obj['state_evidence']},sources)
        if obj.get('topology_evidence'):evidence({'id':obj['id']+'-topology','evidence':obj['topology_evidence']},sources)
    for note in spec.get('notes',[]):
        if not note.get('editorial'):evidence(note,sources)
    strings=''.join(str(o.get('label','')) for o in list(objects.values())+spec.get('edges',[]))
    strings+=''.join(n['text'] for n in spec.get('notes',[]))+spec['title']
    strings+=''.join(str(s.get('label','')) for g in spec['glyphs'] for s in g.get('states',[]))
    font=font_for(strings,spec.get('font_family'))
    if font['missing_codepoints']:raise ValueError('Missing font glyphs')
    root=ET.Element('{'+SVG+'}svg',nsmap={None:SVG,'inkscape':'http://www.inkscape.org/namespaces/inkscape'},
                    width=f'{width}mm',height=f'{height}mm',viewBox=f'0 0 {W} {H}')
    root.set('font-family',font['family']);root.set('fill','#253643')
    elem(root,'title',spec['title']);elem(root,'desc','Editable source-linked biological cartoon. Shapes are schematic, not molecular coordinates.')
    defs=elem(root,'defs')
    for name in ('open','filled','bar','circle'):
        marker=elem(defs,'marker',id='marker-'+name,markerWidth=13,markerHeight=16,refX=9 if name=='bar' else 10,refY=0,viewBox='-2 -8 15 16',orient='auto',markerUnits='userSpaceOnUse',overflow='visible')
        if name=='circle':elem(marker,'circle',cx=5,cy=0,r=4,fill='white',stroke='#344b59',stroke_width=1.7)
        else:elem(marker,'path',d=MARKERS[name],fill='#344b59' if name=='filled' else ('none' if name=='bar' else 'white'),stroke='#344b59',stroke_width=1.7)
    bg=layer(root,'background');elem(bg,'rect',x=0,y=0,width=W,height=H,fill='white')
    regions=layer(root,'compartments')
    group_backgrounds=layer(root,'complex-boundaries') if any(g.get('outline') and g['symbol']=='complex' for g in spec['glyphs']) else None
    relations=layer(root,'relations');glyphs=layer(root,'entities');labels=layer(root,'labels');legend=layer(root,'legend')
    text_records=[];shape_records=[];groups={};edge_records=[];node_records=[]
    def text(group,tid,label,x,y,size=20,align='middle',maxwidth=None,weight='normal',italic=False,color='#253643'):
        size=number(size,'font size')
        if size*scale+1e-6<minimum:raise ValueError(f'{tid}: {size*scale:.2f} pt is below the requested minimum')
        face=ImageFont.truetype(font['path'],math.ceil(size))
        lines=wrapped(label,face,maxwidth) if maxwidth else str(label).split('\n')
        tw=max(face.getlength(line) for line in lines);th=size*1.22*len(lines)
        left=x-tw/2 if align=='middle' else x
        bounds=[left,y-size,tw,th]
        if not contains([3,3,W-6,H-6],bounds):raise ValueError('Text clipped: '+tid)
        draw_text(group,lines,x,y,size,text_anchor=align,font_weight=weight,font_style='italic' if italic else 'normal',fill=color,id=tid)
        text_records.append({'id':tid,'text':label,'lines':lines,'box':bounds,'font_pt':size*scale})
        return lines
    text(labels,'figure-title',spec['title'],25,32,spec.get('title_size',24),'start',W-50,'bold')
    for r in spec.get('regions',[]):
        x,y,w,h=r['box'];g=elem(regions,'g',id='region-'+r['id'],data_kind=r.get('kind','compartment'))
        if r.get('shape','rounded')=='ellipse':elem(g,'ellipse',cx=x+w/2,cy=y+h/2,rx=w/2,ry=h/2,fill=r.get('fill','#f2f6f7'),stroke=r.get('stroke','#a0b1bb'),stroke_width=1.3)
        elif r.get('shape')=='bilayer':
            if r.get('kind')!='membrane':raise ValueError('Bilayer region must be a membrane')
            elem(g,'rect',x=x,y=y,width=w,height=h,fill=r.get('fill','#e9eef1'),stroke='none')
            for yy in (y,y+h):elem(g,'line',x1=x,y1=yy,x2=x+w,y2=yy,stroke=r.get('stroke','#94a3ac'),stroke_width=1.6)
        elif r.get('shape')!='none':elem(g,'rect',x=x,y=y,width=w,height=h,rx=r.get('radius',28),fill=r.get('fill','#f2f6f7'),stroke=r.get('stroke','#a0b1bb'),stroke_width=1.3)
        if r.get('show_label',True):text(g,'region-label-'+r['id'],r['label'],x+14,y+27,r.get('font_size',19),'start')
    palette=spec.get('entity_colors',{})
    for n in spec['glyphs']:
        x,y,w,h=n['box'];symbol=n['symbol'];fill=palette.get(n.get('entity'),n.get('fill','#e3edf3'))
        parent=groups.get(n.get('parent'),glyphs)
        if n.get('parent') in {g['id'] for g in spec['glyphs']} and n['parent'] not in groups:raise ValueError('Put parent complexes before children')
        g=elem(parent,'g',id='glyph-'+n['id'],data_kind=n['kind'],data_entity=n.get('entity',n['id']),data_region=n.get('region','unspecified'),data_box=','.join(str(v) for v in n['box']),data_symbol=symbol,data_topology=n.get('topology'))
        groups[n['id']]=g;elem(g,'title',n['label']+' | '+'; '.join(r['source']+': '+r['locator'] for r in n['evidence']))
        stroke=n.get('stroke','#537386');shapeid='shape-'+n['id']
        if symbol=='protein':elem(g,'ellipse',id=shapeid,cx=x+w/2,cy=y+h/2,rx=w/2,ry=h/2,fill=fill,stroke=stroke,stroke_width=1.5)
        elif symbol=='complex' and n.get('outline'):
            # A group boundary must sit behind relations to its members, otherwise it hides their arrows.
            elem(group_backgrounds,'rect',id=shapeid,data_complex=n['id'],x=x,y=y,width=w,height=h,rx=n.get('radius',20),fill=n.get('fill','#f0f4f7'),stroke=stroke,stroke_width=1.3)
        elif symbol=='adaptor':
            # An abstract, reusable adaptor silhouette; no atomic structure is implied.
            if n.get('variant')=='open':
                d=f'M {x+w*.06} {y+h*.82} C {x-w*.03} {y+h*.2} {x+w*.32} {y-h*.12} {x+w*.68} {y+h*.1} C {x+w*1.03} {y+h*.25} {x+w*1.05} {y+h*.69} {x+w*.88} {y+h*.88} Q {x+w*.6} {y+h*.48} {x+w*.4} {y+h*.58} Z'
            else:
                d=f'M {x+w*.03} {y+h*.6} C {x-w*.02} {y+h*.04} {x+w*.35} {y-h*.05} {x+w*.72} {y+h*.1} C {x+w*1.05} {y+h*.21} {x+w*1.03} {y+h*.78} {x+w*.69} {y+h*.93} C {x+w*.36} {y+h*1.03} {x+w*.08} {y+h*.94} {x+w*.03} {y+h*.6} Z'
            elem(g,'path',id=shapeid,d=d,fill=fill,stroke=stroke,stroke_width=1.5)
        elif symbol=='compound':
            points=[(x+w*.15,y),(x+w*.85,y),(x+w,y+h/2),(x+w*.85,y+h),(x+w*.15,y+h),(x,y+h/2)]
            elem(g,'polygon',id=shapeid,points=' '.join(f'{a},{b}' for a,b in points),fill=fill,stroke=stroke,stroke_width=1.4)
        elif symbol=='dna':
            for phase in (0,math.pi):
                pts=[(x+w*i/48,y+h*.25+math.sin(i/48*4*math.pi+phase)*h*.17) for i in range(49)]
                elem(g,'polyline',id=shapeid+str(int(phase)),points=' '.join(f'{a},{b}' for a,b in pts),fill='none',stroke=stroke,stroke_width=2)
            for i in range(2,48,3):
                xx=x+w*i/48;dy=math.sin(i/48*4*math.pi)*h*.17
                elem(g,'line',x1=xx,y1=y+h*.25-dy,x2=xx,y2=y+h*.25+dy,stroke=stroke,stroke_width=1)
        elif symbol=='chain':
            points=n.get('points')
            if not points or len(points)<2 or any(not contains([x,y,w,h],[px,py,.01,.01]) for px,py in points):raise ValueError('Protein-chain points must lie within its box')
            elem(g,'polyline',id=shapeid,points=' '.join(f'{a},{b}' for a,b in points),fill='none',stroke=fill,stroke_width=5,stroke_linecap='round',stroke_linejoin='round')
        elif symbol=='vesicle':
            for inset in (0,5):elem(g,'ellipse',id=shapeid+str(inset),cx=x+w/2,cy=y+h/2,rx=w/2-inset,ry=h/2-inset,fill=fill if inset==0 else 'none',stroke=stroke,stroke_width=1.5)
        elif symbol=='proteasome':
            elem(g,'rect',id=shapeid,x=x+w*.15,y=y+h*.12,width=w*.7,height=h*.7,fill=fill,stroke=stroke,stroke_width=1.4)
            for yy in (y+h*.12,y+h*.35,y+h*.59,y+h*.82):elem(g,'ellipse',cx=x+w/2,cy=yy,rx=w*.35,ry=h*.12,fill=fill,stroke=stroke,stroke_width=1.3)
            for xx in (x+w*.33,x+w*.5,x+w*.67):elem(g,'line',x1=xx,y1=y+h*.25,x2=xx,y2=y+h*.72,stroke=stroke,stroke_width=1)
        elif symbol=='membrane':
            elem(g,'rect',id=shapeid,x=x,y=y,width=w,height=h,fill=fill,stroke='none')
            for yy in (y+3,y+h-3):elem(g,'line',x1=x,y1=yy,x2=x+w,y2=yy,stroke=stroke,stroke_width=2)
        elif symbol=='receptor':
            if n.get('topology'):
                if not n.get('transmembrane'):raise ValueError('Topology drawing requires a declared transmembrane region')
                mx,my,mw,mh=objects[n['region']]['box'];cx=x+w/2
                top=my-8;bottom=my+mh+8
                if not (y+12<top and bottom<y+h-8):raise ValueError('Receptor box needs space for extracellular domain and cytoplasmic tail')
                if n['topology']=='single_pass':
                    elem(g,'path',id=shapeid,d=f'M {cx} {y+10} L {cx} {y+h}',fill='none',stroke=stroke,stroke_width=5,stroke_linecap='round')
                    elem(g,'ellipse',id=shapeid+'-domain',cx=cx,cy=(y+top)/2,rx=w*.24,ry=(top-y)/2,fill=fill,stroke=stroke,stroke_width=1.5)
                else:
                    xs=[x+w*(.22+i*.095) for i in range(7)]
                    d=f'M {xs[0]} {y+14} L {xs[0]} {bottom}'
                    for i in range(1,7):
                        previous=bottom if i%2 else top;target=top if i%2 else bottom
                        loop=previous+(7 if i%2 else -7)
                        d+=f' C {xs[i-1]} {loop} {xs[i]} {loop} {xs[i]} {previous} L {xs[i]} {target}'
                    d+=f' L {xs[-1]} {y+h}'
                    elem(g,'path',id=shapeid,d=d,fill='none',stroke=stroke,stroke_width=3.5,stroke_linecap='round',stroke_linejoin='round')
                    elem(g,'ellipse',id=shapeid+'-domain',cx=xs[0],cy=y+14,rx=w*.19,ry=13,fill=fill,stroke=stroke,stroke_width=1.5)
            else:
                elem(g,'path',id=shapeid,d=f'M {x+w*.2} {y+h*.12} L {x+w*.5} {y+h*.4} L {x+w*.8} {y+h*.12} M {x+w*.5} {y+h*.4} L {x+w*.5} {y+h*.88}',fill='none',stroke=stroke,stroke_width=max(5,w*.1),stroke_linecap='round',stroke_linejoin='round')
        if n.get('mirror_x'):
            for shape in g:
                if (shape.get('id') or '').startswith(shapeid):shape.set('transform',f'translate({2*x+w} 0) scale(-1 1)')
        if n.get('show_label',symbol not in ('complex','proteasome','membrane','receptor','vesicle')):
            lx,ly=n.get('label_at',[x+w/2,y+h*.55+6] if symbol not in ('dna','process') else [x+w/2,y+(h*.7 if symbol=='dna' else 20)])
            text(g,'label-'+n['id'],n['label'],lx,ly,n.get('font_size',19),maxwidth=n.get('label_width',w-6),italic=n['kind'] in ('gene','rna'))
        for j,state in enumerate(n.get('states',[])):
            evidence({'id':n['id']+'-state-'+str(j),'evidence':state.get('evidence')},sources)
            sx,sy=state['xy'];radius=state.get('r',13);sid='state-'+n['id']+'-'+str(j)
            if state.get('leader_from'):
                ax,ay=state['leader_from'];elem(g,'line',id=sid+'-leader',x1=ax,y1=ay,x2=sx,y2=sy-10,stroke=stroke,stroke_width=1.2)
            if state.get('shape','circle')=='circle':elem(g,'circle',id=sid,cx=sx,cy=sy,r=radius,fill=state.get('fill','#f6d487'),stroke=stroke,stroke_width=1)
            text(g,sid+'-label',state['label'],sx,sy+6,state.get('font_size',17))
        node_records.append({'id':n['id'],'label':n['label'],'kind':n['kind'],'symbol':symbol,'entity':n.get('entity',n['id']),'parent':n.get('parent'),'region':n.get('region'),'members':n.get('members',[]),'box':n['box'],'evidence':n['evidence'],'topology':n.get('topology'),'topology_evidence':n.get('topology_evidence',[]),'transmembrane':n.get('transmembrane',False)})
    for e in spec.get('edges',[]):
        d,points=edge_path(e,objects);marker=RELATIONS[e['type']][0]
        dashed=e.get('certainty')=='uncertain' or e.get('directness')=='indirect' or e['type']=='unknown'
        elem(relations,'path',id='edge-'+e['id'],d=d,fill='none',stroke='#344b59',stroke_width=e.get('width',1.8),stroke_dasharray='5 4' if dashed else None,
             marker_end='url(#marker-'+marker+')' if marker else None,data_from=e['from'],data_to=e['to'],data_relation=e['type'])
        if e.get('label'):
            tx,ty=e['label_at'];text(labels,'edge-label-'+e['id'],e['label'],tx,ty,e.get('font_size',17),maxwidth=e.get('label_width'))
        edge_records.append({**e,'points':points,'d':d,'marker':marker,'dashed':dashed})
    for note in spec.get('notes',[]):
        text(legend if note.get('legend') else labels,'note-'+identifier(note['id']),note['text'],note['x'],note['y'],note.get('font_size',17),note.get('align','start'),note.get('width'),note.get('weight','normal'),color=note.get('color','#253643'))
    ids=root.xpath('//@id')
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate generated SVG IDs; use distinct note and object identifiers')
    # Inspect complete saved shape groups, not only source coordinates.
    for g in root.xpath('//*[@id]'):
        shape_records.append({'id':g.get('id'),'sha256':__import__('hashlib').sha256(ET.tostring(g,method='c14n')).hexdigest()})
    dump(out/'spec.json',normalized)
    svg=out/'figure.svg';ET.ElementTree(root).write(str(svg),encoding='utf-8',xml_declaration=True,pretty_print=False)
    mapping={'version':'1.3.0','case_id':spec.get('case_id'),'mode':'biological-cartoon','sources':manifest,'spec_sha256':sha(out/'spec.json'),
             'glyphs':node_records,'edges':edge_records,'texts':text_records,'saved_elements':shape_records,'entity_colors':palette,'font':font,
             'scientific_review':'pending source and rendered-artifact review','geometry_note':'Schematic composition and source-supported state distinctions; not molecular coordinates or stoichiometry.',
             'exceptions':spec.get('exceptions',[]),'human_confirmation':None}
    dump(out/'content-map.json',mapping)
    dump(out/'change-record.json',{'operation':'source-bound biological cartoon','source_sha256':{s['id']:s['sha256'] for s in manifest},'spec_sha256':sha(out/'spec.json'),'svg_sha256':sha(svg),'actor':'agent','human_confirmation':None})
    if spec.get('caption'): (out/'caption.md').write_text(spec['caption'],encoding='utf-8')
    if do_render:render(svg,out,spec.get('dpi',300))
    return mapping

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('spec');p.add_argument('--out',required=True);p.add_argument('--svg-only',action='store_true');a=p.parse_args()
    try:
        m=build(a.spec,a.out,not a.svg_only);print(f"Built {len(m['glyphs'])} editable biological glyphs and {len(m['edges'])} source-bound relations")
    except Exception as error:
        dump(Path(a.out)/'build-failure.json',{'status':'failed','error':str(error)});print(str(error),file=sys.stderr);sys.exit(2)
