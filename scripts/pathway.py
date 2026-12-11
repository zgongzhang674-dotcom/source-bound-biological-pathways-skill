"""Build evidence-linked, editable mechanism SVGs. No scientific inference or model calls."""
import argparse
import copy
import math
import re
from pathlib import Path
import shutil
import sys
from lxml import etree as ET
from PIL import ImageFont
from common import dump, read_json, read_table, sha, number, identifier, font_for
from export_svg import render, parse_svg

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
NS = {"s": SVG}
KINDS = {"protein", "gene", "rna", "complex", "family", "metabolite", "phenotype", "process", "cell", "compound", "unknown"}
REL = {
    "activation": ("open", "Activation"), "inhibition": ("bar", "Inhibition"),
    "binding": (None, "Binding"), "association": (None, "Association (no causal direction)"),
    "phosphorylation": ("filled", "Phosphorylation"), "dephosphorylation": ("filled", "Dephosphorylation"),
    "ubiquitination": ("filled", "Ubiquitination"), "recruitment": ("open", "Recruitment"),
    "transport": ("filled", "Transport"), "transcription": ("open", "Transcription"),
    "translation": ("open", "Translation"), "production": ("filled", "Production"),
    "consumption": (None, "Consumption"), "catalysis": ("circle", "Catalysis"),
    "unknown": (None, "Unresolved relation")
}
MARKERS = {"open": "M 0 -5 L 10 0 L 0 5 Z", "filled": "M 0 -5 L 10 0 L 0 5 Z", "bar": "M 9 -7 L 9 7"}


def elem(parent, tag, text=None, **attrs):
    node = ET.SubElement(parent, "{"+SVG+"}"+tag, {k.replace("_", "-"): str(v) for k,v in attrs.items() if v is not None})
    node.text = text
    return node


def layer(root, name):
    group = elem(root, "g", id=name)
    group.set("{"+INK+"}groupmode", "layer")
    group.set("{"+INK+"}label", name)
    return group


def box(raw):
    if not isinstance(raw, list) or len(raw) != 4:
        raise ValueError("box must be [left, top, width, height]")
    x,y,w,h = [number(v,"box") for v in raw]
    if min(w,h) <= 0:
        raise ValueError("Box dimensions must be positive")
    return [x,y,w,h]


def contains(outer, inner, pad=0):
    x,y,w,h = outer; a,b,c,d = inner
    return a >= x+pad and b >= y+pad and a+c <= x+w-pad and b+d <= y+h-pad


def overlaps(a,b,pad=0):
    return a[0] < b[0]+b[2]+pad and b[0] < a[0]+a[2]+pad and a[1] < b[1]+b[3]+pad and b[1] < a[1]+a[3]+pad


def segment_hits(a,b,rect):
    # Liang-Barsky clipping against the interior; touching a border is not crossing a node.
    x,y,w,h = rect; x+=1; y+=1; w-=2; h-=2
    dx,dy=b[0]-a[0],b[1]-a[1]; lo,hi=0.,1.
    for p,q in ((-dx,a[0]-x),(dx,x+w-a[0]),(-dy,a[1]-y),(dy,y+h-a[1])):
        if abs(p)<1e-10:
            if q<0: return False
        elif p<0: lo=max(lo,q/p)
        else: hi=min(hi,q/p)
        if lo>hi: return False
    return True


def anchor(rect, toward):
    x,y,w,h=rect; cx,cy=x+w/2,y+h/2
    dx,dy=toward[0]-cx,toward[1]-cy
    if abs(dx)+abs(dy)<1e-8: raise ValueError("Coincident endpoints; provide an explicit via route")
    scale=1/max(abs(dx)/(w/2),abs(dy)/(h/2))
    return [cx+dx*scale,cy+dy*scale]


def route(edge,nodes):
    a,b=nodes[edge["from"]]["box"],nodes[edge["to"]]["box"]
    ca=[a[0]+a[2]/2,a[1]+a[3]/2]; cb=[b[0]+b[2]/2,b[1]+b[3]/2]
    via=edge.get("via",[])
    if not isinstance(via,list) or any(not isinstance(v,list) or len(v)!=2 for v in via):
        raise ValueError("via must be a list of [x,y] bends")
    via=[[number(x,"via x"),number(y,"via y")] for x,y in via]
    if edge["from"]==edge["to"] and len(via)<2: raise ValueError("Self-loops require at least two via bends")
    points=[anchor(a,via[0] if via else cb)]+via+[anchor(b,via[-1] if via else ca)]
    if any(math.dist(u,v)<1 for u,v in zip(points,points[1:])): raise ValueError("Zero-length or tiny route segment")
    if edge["type"]=="inhibition":
        u,v=points[-2:];length=math.dist(u,v)
        if length<=18:raise ValueError("Inhibition needs room for a visible terminal bar")
        points[-1]=[v[k]-9*(v[k]-u[k])/length for k in (0,1)]
    return points


def path_d(points):
    return "M "+" L ".join(f"{x:.3f} {y:.3f}" for x,y in points)


def wrapped(text,face,width):
    """Preserve Latin words/identifiers; CJK may wrap between characters."""
    lines=[]
    for paragraph in str(text).split("\n"):
        tokens=re.findall(r"[\u2e80-\u9fff\uac00-\ud7af]|[^\s\u2e80-\u9fff\uac00-\ud7af]+|[ \t]+",paragraph)
        line=""
        for token in tokens:
            if not token.isspace() and face.getlength(token)>width:
                raise ValueError("Unbroken label token exceeds box: "+token+"; enlarge box or use a source-supported display alias")
            if face.getlength(line+token)>width and line.strip():
                lines.append(line.rstrip());line=token.lstrip()
            else: line+=token
        lines.append(line.rstrip())
    return lines


def draw_text(parent,lines,x,y,size,**attrs):
    t=elem(parent,"text",x=x,y=y,font_size=size,**attrs)
    for i,line in enumerate(lines): elem(t,"tspan",line,x=x,dy=0 if i==0 else size*1.22,font_style=attrs.get("font_style"),font_weight=attrs.get("font_weight"),id=(str(attrs["id"])+"-line-"+str(i+1)) if attrs.get("id") else None)
    return t


def color(value,domain,colors):
    from matplotlib.colors import to_rgb, to_hex
    f=(value-domain[0])/(domain[1]-domain[0]); f=max(0,min(1,f))*(len(colors)-1)
    i=min(int(f),len(colors)-2); t=f-i
    return to_hex(tuple(a*(1-t)+b*t for a,b in zip(to_rgb(colors[i]),to_rgb(colors[i+1]))))


def evidence(item,sources):
    refs=item.get("evidence")
    if not isinstance(refs,list) or not refs: raise ValueError(f"{item['id']}: missing evidence list")
    for ref in refs:
        if ref.get("source") not in sources or not str(ref.get("locator","")).strip():
            raise ValueError(f"{item['id']}: evidence needs actual source ID and locator")
    return refs


def validate(spec,base):
    issues=[]
    sources={}
    for source in spec.get("sources",[]):
        sid=identifier(source["id"])
        if sid in sources: raise ValueError("Duplicate source ID")
        p=Path(source["path"])
        p=p if p.is_absolute() else base/p
        if not p.is_file(): raise ValueError(f"Missing actual source: {p}")
        sources[sid]={**source,"resolved":p.resolve()}
    if not sources: raise ValueError("At least one actual source file is required")
    W,H=[number(v,"canvas") for v in spec.get("canvas",[1200,850])]
    if not (300<=W<=8000 and 300<=H<=8000): raise ValueError("Invalid canvas dimensions")
    physical=[number(spec.get("width_mm",180),"width_mm"),number(spec.get("height_mm",127.5),"height_mm")]
    if min(physical)<=0 or abs((physical[0]/physical[1])/(W/H)-1)>.01:
        raise ValueError("Physical dimensions and canvas need matching aspect ratios")
    font_size=number(spec.get("font_size",22),"font_size")
    if not 8<=font_size<=100: raise ValueError("Invalid font size")
    comps={}; nodes={}; ids=set()
    for item in spec.get("compartments",[])+spec.get("nodes",[])+spec.get("edges",[]):
        iid=identifier(item["id"])
        if iid in ids: raise ValueError("Duplicate graph ID: "+iid)
        ids.add(iid); evidence(item,sources)
    for c in spec.get("compartments",[]):
        c["box"]=box(c["box"]); comps[c["id"]]=c
        if c.get("kind","region") not in ("region","membrane"): raise ValueError("Unknown compartment kind")
        if not contains([12,70,W-24,H-82],c["box"]): raise ValueError("Compartment exceeds canvas or title")
    for c in comps.values():
        if c.get("parent"):
            if c["parent"] not in comps or not contains(comps[c["parent"]]["box"],c["box"]):
                raise ValueError("Invalid compartment parent containment")
    for n in spec.get("nodes",[]):
        n["box"]=box(n["box"])
        if n.get("kind") not in KINDS: raise ValueError("Explicit node kind required: "+n["id"])
        if not str(n.get("label","")).strip(): raise ValueError("Empty node label")
        if not contains([20,80,W-40,H-100],n["box"]): raise ValueError("Node exceeds canvas or title: "+n["id"])
        if n.get("compartment"):
            c=comps.get(n["compartment"])
            if not c: raise ValueError("Unknown compartment for "+n["id"])
            if c.get("kind")=="membrane":
                x,y,w,h=c["box"]; a,b,cw,ch=n["box"]
                if c.get("orientation","horizontal")=="horizontal":
                    ok=x<=a and a+cw<=x+w and b<=y and b+ch>=y+h
                else: ok=y<=b and b+ch<=y+h and a<=x and a+cw>=x+w
                if not ok: raise ValueError("Membrane node must span the membrane strip: "+n["id"])
            elif not contains(c["box"],n["box"],4): raise ValueError("Node outside declared compartment: "+n["id"])
        else: issues.append(n["id"]+": localization unspecified; not inferred")
        if n["kind"] in ("gene","protein","rna","family") and not n.get("species"):
            issues.append(n["id"]+": species unspecified; retained without normalization")
        if n["kind"]=="complex" and not n.get("members"):
            issues.append(n["id"]+": complex composition unspecified; do not invent members")
        nodes[n["id"]]=n
    if not nodes: raise ValueError("No nodes")
    values=list(nodes.values())
    for i,a in enumerate(values):
        for b in values[i+1:]:
            if overlaps(a["box"],b["box"],3): raise ValueError("Overlapping nodes: "+a["id"]+", "+b["id"])
    pair_counts={}
    for e in spec.get("edges",[]):
        if e.get("type") not in REL: raise ValueError("Unrecognized edge type: "+e["id"])
        if e.get("from") not in nodes or e.get("to") not in nodes: raise ValueError("Dangling edge: "+e["id"])
        if e.get("certainty","supported") not in ("supported","uncertain"):
            raise ValueError("certainty must be supported or uncertain")
        if e.get("directness","unspecified") not in ("direct","indirect","unspecified"):
            raise ValueError("Invalid directness")
        a,b=nodes[e["from"]],nodes[e["to"]]
        if e["type"]=="transport":
            if not a.get("entity") or a["entity"]!=b.get("entity") or a["kind"]!=b["kind"]:
                raise ValueError("Transport needs two instances of the same biological entity and type")
            if not a.get("compartment") or not b.get("compartment") or a["compartment"]==b["compartment"]:
                raise ValueError("Transport needs distinct, explicit origin/destination compartments")
        if e["type"]=="catalysis" and b["kind"]!="process": raise ValueError("Catalysis targets a process node")
        if e["type"]=="production" and a["kind"]!="process": raise ValueError("Production starts at a process")
        if e["type"]=="consumption" and b["kind"]!="process": raise ValueError("Consumption targets a process")
        if e["type"]=="phosphorylation" and b["kind"] in ("gene","rna"):
            raise ValueError("Protein phosphorylation cannot silently target a gene/RNA glyph")
        key=tuple(sorted([e["from"],e["to"]])); pair_counts[key]=pair_counts.get(key,0)+1
        pts=route(e,nodes)
        for p in pts:
            if not (15<=p[0]<=W-15 and 75<=p[1]<=H-15): raise ValueError("Edge route exceeds drawing area")
        for n in values:
            if n["id"] not in (e["from"],e["to"]) and any(segment_hits(u,v,n["box"]) for u,v in zip(pts,pts[1:])):
                raise ValueError(f"{e['id']} crosses unrelated node {n['id']}; add via bends")
    for e in spec.get("edges",[]):
        if pair_counts[tuple(sorted([e["from"],e["to"]]))]>1 and not e.get("via"):
            raise ValueError("Parallel/reciprocal edges need distinct explicit via routes")
    if len(nodes)>30: issues.append("Dense figure: consider panels/submaps; manually review at target size")
    return sources,comps,nodes,issues


def build(spec_path,out,do_render=True):
    spec_path=Path(spec_path).resolve(); out=Path(out).resolve(); out.mkdir(parents=True,exist_ok=True)
    spec=read_json(spec_path); sources,comps,nodes,issues=validate(spec,spec_path.parent)
    W,H=spec.get("canvas",[1200,850]); fs=spec.get("font_size",22)
    publication=spec.get("style")=="publication"
    secondary=fs*.82 if publication else fs*.68
    member_colors=spec.get("member_colors",{})
    if publication:
        font_pt=secondary*spec.get("width_mm",180)/W*72/25.4
        if font_pt<spec.get("min_font_pt",7):
            raise ValueError(f"Secondary text is only {font_pt:.2f} pt at export size; enlarge figure/font or split panels")
    normalized=copy.deepcopy(spec); manifest=[]
    for source in normalized["sources"]:
        src=sources[source["id"]]["resolved"]; dest=out/"sources"/(source["id"]+src.suffix)
        dest.parent.mkdir(exist_ok=True)
        if dest!=src: shutil.copyfile(src,dest)
        source["path"]=str(dest.relative_to(out)).replace("\\","/")
        manifest.append({"id":source["id"],"original_path":str(src),"snapshot":source["path"],"sha256":sha(dest),"version":source.get("version","unspecified")})
    dump(out/"spec.json",normalized)
    # Only visible characters decide glyph coverage; source paths/metadata must not change typography.
    strings="0123456789.+-ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"+str(spec.get("title",""))+str(spec.get("caption",""))
    strings+="".join(str(n.get(k,"")) for n in spec.get("nodes",[]) for k in ("label","state"))+"".join(str(m) for n in spec.get("nodes",[]) for m in n.get("members",[]))
    strings+="".join(str(c["label"]) for c in spec.get("compartments",[]))
    strings+="".join(str(e.get("label","")) for e in spec.get("edges",[]))
    strings+=str(spec.get("data_encoding",{}).get("label",""))+str(spec.get("data_encoding",{}).get("unit",""))
    font=font_for(strings,spec.get("font_family"))
    if font["missing_codepoints"]: raise ValueError("Missing font glyphs: "+str(font["missing_codepoints"]))
    face=ImageFont.truetype(font["path"],int(fs)); small=ImageFont.truetype(font["path"],math.ceil(secondary))
    if face.getlength(spec.get("title","Biological mechanism"))*1.22>W-60:
        raise ValueError("Title exceeds canvas; use a concise title and retain details in caption")
    root=ET.Element("{"+SVG+"}svg",nsmap={None:SVG,"inkscape":INK},width=f"{spec.get('width_mm',180)}mm",height=f"{spec.get('height_mm',127.5)}mm",viewBox=f"0 0 {W} {H}")
    root.set("font-family",font["family"]); root.set("fill","#172b3a")
    elem(root,"title",str(spec.get("title","Biological mechanism")))
    elem(root,"desc","Source-linked mechanism schematic. See content-map.json for evidence and notation limits.")
    defs=elem(root,"defs")
    for name in ("open","filled","bar","circle"):
        m=elem(defs,"marker",id="marker-"+name,markerWidth=13,markerHeight=16,refX=9 if name=="bar" else 10,refY=0,viewBox="-2 -8 15 16",orient="auto",markerUnits="userSpaceOnUse",overflow="visible")
        if name=="circle": elem(m,"circle",cx=5,cy=0,r=4,fill="white",stroke="#334b5d",stroke_width=2)
        else: elem(m,"path",d=MARKERS[name],fill="#334b5d" if name=="filled" else ("none" if name=="bar" else "white"),stroke="#334b5d",stroke_width=2)
    background=layer(root,"background"); elem(background,"rect",x=0,y=0,width=W,height=H,fill="white")
    compartments=layer(root,"compartments"); edges_layer=layer(root,"relations"); node_layer=layer(root,"entities"); labels=layer(root,"labels"); legend=layer(root,"legend")
    draw_text(labels,[spec.get("title","Biological mechanism")],30,38,fs*1.22,font_weight="bold",id="figure-title")
    records=[]
    for c in comps.values():
        x,y,w,h=c["box"]; membrane=c.get("kind")=="membrane"
        g=elem(compartments,"g",id="compartment-"+c["id"],data_kind=c.get("kind","region"))
        elem(g,"rect",id="box-"+c["id"],x=x,y=y,width=w,height=h,rx=0 if membrane else 18,
             fill="#e5edf2" if membrane else c.get("fill","#f7fafc"),stroke="#91a3b1",stroke_width=1.5)
        if membrane:
            if c.get("orientation","horizontal")=="horizontal":
                for yy in (y+4,y+h-4): elem(g,"line",x1=x,y1=yy,x2=x+w,y2=yy,stroke="#b7c7d2",stroke_width=2)
            else:
                for xx in (x+4,x+w-4): elem(g,"line",x1=xx,y1=y,x2=xx,y2=y+h,stroke="#b7c7d2",stroke_width=2)
        draw_text(g,[c["label"]],x+12,y+24,(secondary if publication else fs*.74),id="compartment-label-"+c["id"])
        records.append({"id":c["id"],"kind":"compartment","svg_id":"compartment-"+c["id"],"box":c["box"],"evidence":c["evidence"]})
    encoding=spec.get("data_encoding"); data_by_key={}; domain=None
    if encoding:
        src=sources[encoding["source"]]; rows=read_table(src["resolved"],src)
        for r in rows:
            k=str(r["values"][encoding["key"]])
            if k in data_by_key: raise ValueError("Duplicate data key: "+k)
            data_by_key[k]=r
        domain=[number(v,"data domain") for v in encoding["domain"]]
        if len(domain)!=2 or domain[0]>=domain[1]: raise ValueError("Data domain must be increasing")
        if len(encoding.get("colors",[]))<2: raise ValueError("Color mapping needs at least two explicit colors")
        if not encoding.get("label") or "unit" not in encoding: raise ValueError("Data encoding needs label and unit (empty for dimensionless)")
    node_records=[]
    for n in nodes.values():
        x,y,w,h=n["box"]; fill=n.get("fill","#ffffff"); mapped=None; data_line=None
        if "fill" in n and "data_key" in n: raise ValueError("Do not mix categorical fill with a numerical data encoding")
        if "data_key" in n:
            if not encoding: raise ValueError("data_key requires data_encoding")
            row=data_by_key.get(str(n["data_key"]))
            if row is None:
                if encoding.get("missing_policy")!="show_na": raise ValueError("No actual data for "+n["id"])
                fill="#d9d9d9"; data_line="NA"; issues.append(n["id"]+": missing data explicitly shown as NA")
            else:
                raw=row["values"][encoding["field"]]; value=number(raw,"data value")
                if not domain[0]<=value<=domain[1] and not encoding.get("allow_clamp"):
                    raise ValueError("Data outside declared legend range; expand range or explicitly record clamping")
                fill=color(value,domain,encoding["colors"]); data_line=f"{value:g} {encoding['unit']}".rstrip()
                mapped={"source":encoding["source"],"record":row["record"],"table_row":row["table_row"],"key":n["data_key"],"field":encoding["field"],"raw":raw,"value":value,"fill":fill,"clamped":not domain[0]<=value<=domain[1]}
        g=elem(node_layer,"g",id="node-"+n["id"],data_kind=n["kind"],data_compartment=n.get("compartment","unspecified"),data_entity=n.get("entity",n["id"]))
        elem(g,"title",n["label"]+"; evidence: "+"; ".join(r["source"]+" "+r["locator"] for r in n["evidence"]))
        # Plain rectangles provide consistent editable attachment points. Kind is explicit in each glyph.
        shape=elem(g,"rect",id="shape-"+n["id"],x=x,y=y,width=w,height=h,rx=0 if n["kind"] in ("gene","rna","process") else 12,
                   fill=fill,stroke="#476477",stroke_width=2,stroke_dasharray="5 3" if n["kind"]=="family" else None)
        lines=wrapped(n["label"],face,w-18)
        members=n.get("members",[]) if publication and n["kind"]=="complex" else []
        if members and (not isinstance(members,list) or not all(isinstance(m,str) and m for m in members)):
            raise ValueError("Complex members must be source-supported display labels")
        member_rows=math.ceil(len(members)/2)
        needed=(12 if publication else 18)+len(lines)*fs*1.22+(secondary+8 if data_line else 0)+(secondary+8 if n.get("state") else 0)+member_rows*(secondary+12)
        if needed>h: raise ValueError(f"Label/state does not fit {n['id']}; increase box size or shorten display label with alias evidence")
        from matplotlib.colors import to_rgb
        rgb=to_rgb(fill); text_color="#ffffff" if sum(a*b for a,b in zip(rgb,[.2126,.7152,.0722]))<.5 else "#172b3a"
        if not publication:
            draw_text(g,[n["kind"].upper()],x+w/2,y+15,fs*.55,text_anchor="middle",fill=text_color,id="kind-"+n["id"])
        ytext=y+(9 if publication else 20)+fs
        # Keep Latin gene symbols in the available italic face even in a multilingual figure.
        label_family="DejaVu Sans" if n["kind"] in ("gene","rna") and n["label"].isascii() else font["family"]
        draw_text(g,lines,x+w/2,ytext,fs,text_anchor="middle",fill=text_color,font_family=label_family,font_style="italic" if n["kind"] in ("gene","rna") else "normal",id="label-"+n["id"])
        if members:
            cellw=(w-30)/2; top=ytext+(len(lines)-1)*fs*1.22+12
            for j,member in enumerate(members):
                mx=x+10+(j%2)*(cellw+10);my=top+(j//2)*(secondary+12)
                if small.getlength(member)>cellw-12: raise ValueError("Complex member label exceeds chip: "+member)
                chip=elem(g,"g",id="member-"+n["id"]+"-"+str(j),data_member=member)
                elem(chip,"rect",x=mx,y=my,width=cellw,height=secondary+6,rx=10,fill=member_colors.get(member,"#e8eff3"),stroke="#708796",stroke_width=1)
                draw_text(chip,[member],mx+cellw/2,my+secondary,secondary,text_anchor="middle",id="member-label-"+n["id"]+"-"+str(j))
        if n.get("state") and small.getlength(str(n["state"]))>w-18:
            raise ValueError("State label exceeds box: "+n["id"])
        if n.get("state"): draw_text(g,[str(n["state"])],x+w/2,y+h-10,secondary if publication else fs*.67,text_anchor="middle",fill=text_color,id="state-"+n["id"])
        if data_line: draw_text(g,[data_line],x+w/2,y+h-10-(18 if n.get("state") else 0),secondary,text_anchor="middle",fill=text_color,id="value-"+n["id"])
        node_records.append({"id":n["id"],"kind":n["kind"],"svg_id":"node-"+n["id"],"box":n["box"],"label_lines":lines,"members":members,"compartment":n.get("compartment"),"entity":n.get("entity",n["id"]),"state":n.get("state"),"fill":fill,"data":mapped,"evidence":n["evidence"]})
    variants={}; edge_records=[]; label_boxes=[]
    for e in spec.get("edges",[]):
        points=route(e,nodes); marker=REL[e["type"]][0]; dashed=e.get("certainty")=="uncertain" or e.get("directness")=="indirect" or e["type"]=="unknown"
        prefix="uncertain " if e.get("certainty")=="uncertain" else ("indirect " if e.get("directness")=="indirect" else "")
        text=e.get("label",REL[e["type"]][1]); text=prefix+text
        variants[(e["type"],prefix)]=(marker,dashed,prefix+REL[e["type"]][1])
        p=elem(edges_layer,"path",id="edge-"+e["id"],d=path_d(points),fill="none",stroke="#334b5d",stroke_width=2.5,
               stroke_dasharray="7 5" if dashed else None,marker_end="url(#marker-"+marker+")" if marker else None,
               data_from=e["from"],data_to=e["to"],data_relation=e["type"])
        if "label_at" in e: tx,ty=[number(v,"label_at") for v in e["label_at"]]
        else:
            u,v=max(zip(points,points[1:]),key=lambda uv:math.dist(*uv)); tx,ty=(u[0]+v[0])/2,(u[1]+v[1])/2-11
        width=small.getlength(text)+12; lb=[tx-width/2,ty-secondary,width,secondary*1.25]
        if not contains([10,65,W-20,H-75],lb): raise ValueError("Edge label clipped: "+e["id"])
        if any(overlaps(lb,n["box"],2) for n in nodes.values()): raise ValueError("Edge label overlaps node: "+e["id"]+"; set label_at")
        if any(overlaps(lb,other,2) for other in label_boxes): raise ValueError("Edge labels overlap; set label_at")
        label_boxes.append(lb)
        elem(labels,"rect",x=lb[0],y=lb[1],width=lb[2],height=lb[3],rx=3,fill="white",fill_opacity=.95,id="edge-label-background-"+e["id"])
        draw_text(labels,[text],tx,ty,secondary,text_anchor="middle",id="edge-label-"+e["id"])
        edge_records.append({"id":e["id"],"svg_id":"edge-"+e["id"],"from":e["from"],"to":e["to"],"type":e["type"],"marker":marker,"dashed":dashed,"points":points,"label":text,"evidence":e["evidence"],"directness":e.get("directness","unspecified"),"certainty":e.get("certainty","supported")})
    graph_bottom=max([r["box"][1]+r["box"][3] for r in records+node_records]+[p[1] for e in edge_records for p in e["points"]]+[b[1]+b[3] for b in label_boxes])
    ly=spec.get("legend_y",graph_bottom+38)
    if ly<graph_bottom+15: raise ValueError("Legend overlaps diagram; move legend_y or increase canvas height")
    draw_text(legend,["RELATIONS"],30,ly,(secondary if publication else fs*.65),font_weight="bold")
    cols=2; cellw=(W-60)/cols
    for i,((kind,prefix),(marker,dashed,label)) in enumerate(variants.items()):
        x=30+(i%cols)*cellw; y=ly+30+(i//cols)*29
        elem(legend,"path",id="legend-edge-"+str(i),d=f"M {x} {y} L {x+47} {y}",fill="none",stroke="#334b5d",stroke_width=2.5,stroke_dasharray="7 5" if dashed else None,marker_end="url(#marker-"+marker+")" if marker else None)
        draw_text(legend,[label],x+61,y+5,(secondary if publication else fs*.65),id="legend-label-"+str(i))
    last=ly+30+math.ceil(len(variants)/cols)*29
    if encoding:
        draw_text(legend,[encoding["label"]+f" ({encoding['unit'] or 'dimensionless'})"],30,last,secondary)
        gy=last+10
        for i in range(60): elem(legend,"rect",x=30+i*5,y=gy,width=5.2,height=14,fill=color(domain[0]+(domain[1]-domain[0])*i/59,domain,encoding["colors"]),id="data-legend-"+str(i))
        draw_text(legend,[f"{domain[0]:g}"],30,gy+34,(secondary if publication else fs*.65)); draw_text(legend,[f"{domain[1]:g}"],330,gy+34,(secondary if publication else fs*.65),text_anchor="end")
        if encoding.get("missing_policy")=="show_na": draw_text(legend,["Gray / NA = no supplied value"],370,gy+14,(secondary if publication else fs*.65))
        last=gy+52
    caption=spec.get("caption","Mechanism schematic; explicit labels define relation semantics. Not certified SBGN.")
    caplines=wrapped(caption,small,W-60); draw_text(legend,caplines,30,last+8,(secondary if publication else fs*.65))
    if last+8+len(caplines)*(secondary*1.22 if publication else fs*.8)>H-12: raise ValueError("Legend/caption exceeds canvas; increase height or simplify panels")
    target=out/"figure.svg"; ET.ElementTree(root).write(str(target),encoding="utf-8",xml_declaration=True,pretty_print=True)
    mapping={"case_id":spec.get("case_id"),"version":"1.1.0-candidate","notation":"typed mechanism schematic; not certified SBGN","spec_sha256":sha(out/"spec.json"),"sources":manifest,"compartments":records,"nodes":node_records,"edges":edge_records,"legend":[{"type":k[0],"prefix":k[1],"marker":v[0],"dashed":v[1],"label":v[2]} for k,v in variants.items()],"data_encoding":encoding,"font":font,"uncertainty":issues,"scientific_review":"pending_agent_source_review","human_confirmation":None,"style":spec.get("style","typed"),"secondary_font_pt":secondary*spec.get("width_mm",180)/W*72/25.4}
    dump(out/"content-map.json",mapping)
    dump(out/"change-record.json",{"operation":"new diagram from supplied evidence","source_sha256":{s["id"]:s["sha256"] for s in manifest},"spec_sha256":mapping["spec_sha256"],"svg_sha256":sha(target),"actor":"agent","human_confirmation":None,"style":spec.get("style","typed"),"secondary_font_pt":secondary*spec.get("width_mm",180)/W*72/25.4})
    if do_render: render(target,out,spec.get("dpi",300))
    return mapping


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("spec"); p.add_argument("--out",required=True); p.add_argument("--svg-only",action="store_true")
    args=p.parse_args()
    try:
        m=build(args.spec,args.out,not args.svg_only)
        print(f"Built {len(m['nodes'])} entities and {len(m['edges'])} relations; source/visual review remains required")
        return 0
    except Exception as exc:
        dump(Path(args.out)/"build-failure.json",{"status":"failed","error":str(exc)})
        print(str(exc),file=sys.stderr); return 2


if __name__=="__main__": sys.exit(main())
