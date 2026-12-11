"""Reopen saved SVG and actual source cells; audit mechanics, not biological truth."""
import argparse
import math
from pathlib import Path
import re
import sys
from common import dump, read_json, read_table, sha, number
from export_svg import parse_svg, NS


def audit(folder):
    out=Path(folder); spec=read_json(out/"spec.json"); mapping=read_json(out/"content-map.json")
    tree=parse_svg(out/"figure.svg"); root=tree.getroot()
    elements={n.get("id"):n for n in root.iter() if n.get("id")}; ids=tree.xpath("//@id")
    errors=[]; checked=[]
    def check(ok,description):
        checked.append({"check":description,"pass":bool(ok)})
        if not ok: errors.append(description)
    def labeltext(node):
        return "".join(node.xpath(".//s:tspan/text()",namespaces=NS))
    check(len(ids)==len(set(ids)),"Unique SVG element IDs")
    check(sha(out/"spec.json")==mapping["spec_sha256"],"Spec fingerprint unchanged")
    check(all(k in elements for k in ("compartments","entities","relations","labels","legend")),"Editable named layers exist")
    check(bool(tree.xpath("//s:text",namespaces=NS)),"Labels remain native text")
    check(not tree.xpath("//s:image",namespaces=NS),"Mechanism is not flattened to raster")
    for s in mapping["sources"]: check((out/s["snapshot"]).is_file() and sha(out/s["snapshot"])==s["sha256"],"Source fingerprint: "+s["id"])
    original_nodes={n["id"]:n for n in spec["nodes"]}; original_edges={e["id"]:e for e in spec.get("edges",[])}
    check(set(original_nodes)=={n["id"] for n in mapping["nodes"]},"Entity inventory matches spec")
    check(set(original_edges)=={e["id"] for e in mapping["edges"]},"Relation inventory matches spec")
    sources={s["id"]:s for s in spec["sources"]}
    encoding=spec.get("data_encoding"); table=None
    if encoding:
        source=sources[encoding["source"]]; table=read_table(out/source["path"],source)
    def expected_color(value):
        from matplotlib.colors import to_rgb, to_hex
        lo,hi=encoding["domain"]; scale=max(0,min(1,(value-lo)/(hi-lo)))*(len(encoding["colors"])-1)
        index=min(int(scale),len(encoding["colors"])-2); frac=scale-index
        a,b=to_rgb(encoding["colors"][index]),to_rgb(encoding["colors"][index+1])
        return to_hex([a[k]+frac*(b[k]-a[k]) for k in range(3)])
    for node in mapping["nodes"]:
        nid=node["id"]
        try:
            g=elements[node["svg_id"]]; shape=elements["shape-"+nid]; label=elements["label-"+nid]; n=original_nodes[nid]
            check([float(shape.get(k)) for k in ("x","y","width","height")]==n["box"],"Saved entity geometry: "+nid)
            check(g.get("data-kind")==n["kind"] and g.get("data-compartment")==n.get("compartment","unspecified"),"Entity kind and compartment: "+nid)
            check(g.get("data-entity")==n.get("entity",nid),"Biological identity: "+nid)
            check([t.text or "" for t in label]==node["label_lines"],"Editable entity label: "+nid)
            check(label.get("font-style")==("italic" if n["kind"] in ("gene","rna") else "normal"),"Gene/RNA versus protein typography: "+nid)
            check(not g.get("transform") and not shape.get("transform"),"No unrecorded entity transform: "+nid)
            check(shape.get("fill")==node["fill"],"Entity fill: "+nid)
            if spec.get("style")=="publication" and n["kind"]=="complex":
                members=n.get("members",[])
                check(node.get("members")==members,"Complex member inventory: "+nid)
                for j,member in enumerate(members):
                    chip=elements.get("member-"+nid+"-"+str(j))
                    text=elements.get("member-label-"+nid+"-"+str(j))
                    check(chip is not None and chip.get("data-member")==member and text is not None and labeltext(text)==member,"Visible complex member: "+nid+"/"+str(j))
            data=node.get("data")
            if data:
                row=table[data["record"]-1]["values"]
                value=number(row[encoding["field"]],"source cell")
                check(str(row[encoding["key"]])==str(n["data_key"]) and row[encoding["field"]]==data["raw"] and value==data["value"],"Data provenance: "+nid)
                check(shape.get("fill")==expected_color(value),"Source value to saved color: "+nid)
                actual_value=labeltext(elements["value-"+nid])
                check(actual_value==f"{value:g} {encoding['unit']}".rstrip(),"Visible numerical label: "+nid)
        except Exception as exc: errors.append(nid+": "+str(exc))
    expected_markers={"activation":"open","inhibition":"bar","phosphorylation":"filled","dephosphorylation":"filled","ubiquitination":"filled","transport":"filled","production":"filled","transcription":"open","translation":"open","recruitment":"open","catalysis":"circle","binding":None,"association":None,"consumption":None,"unknown":None}
    for edge in mapping["edges"]:
        eid=edge["id"]
        try:
            path=elements[edge["svg_id"]]; e=original_edges[eid]; marker=expected_markers[e["type"]]
            check(all(path.get("data-"+k)==e[k] for k in ("from","to")),"Edge endpoints: "+eid)
            check(path.get("data-relation")==e["type"],"Relation type: "+eid)
            check(path.get("marker-end") == ("url(#marker-"+marker+")" if marker else None),"Semantic arrowhead: "+eid)
            check(path.get("marker-start") is None,"No unexpected reverse arrow: "+eid)
            numeric=[float(v) for v in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?",path.get("d",""))]
            points=[list(p) for p in zip(numeric[::2],numeric[1::2])]
            expected=edge["points"]
            check(len(points)==len(expected) and all(math.dist(a,b)<.002 for a,b in zip(points,expected)),"Saved edge routing: "+eid)
            for endpoint,nid in ((points[0],e["from"]),(points[-1],e["to"])):
                x,y,w,h=original_nodes[nid]["box"]; px,py=endpoint
                if e['type']=='inhibition' and endpoint is points[-1]:
                    u,v=points[-2:];length=math.dist(u,v);px+=9*(v[0]-u[0])/length;py+=9*(v[1]-u[1])/length
                on=(min(abs(px-x),abs(px-x-w))<.01 and y-.01<=py<=y+h+.01) or (min(abs(py-y),abs(py-y-h))<.01 and x-.01<=px<=x+w+.01)
                check(on,"Edge attaches to correct glyph border: "+eid+"/"+nid)
            dashed=e.get("certainty")=="uncertain" or e.get("directness")=="indirect" or e["type"]=="unknown"
            check(path.get("stroke-dasharray")==("7 5" if dashed else None),"Uncertainty convention: "+eid)
            check(labeltext(elements["edge-label-"+eid])==edge["label"],"Visible edge label: "+eid)
            check(not path.get("transform"),"No unrecorded edge transform: "+eid)
        except Exception as exc: errors.append(eid+": "+str(exc))
    for marker,d in {"open":"M 0 -5 L 10 0 L 0 5 Z","filled":"M 0 -5 L 10 0 L 0 5 Z","bar":"M 9 -7 L 9 7"}.items():
        m=elements.get("marker-"+marker)
        check(m is not None and len(m)==1 and m[0].get("d")==d,"Arrowhead definition: "+marker)
        if m is not None:
            check(m.get("orient")=="auto" and m.get("refX")==("9" if marker=="bar" else "10"),"Arrowhead orientation: "+marker)
            check(m[0].get("fill")==({"open":"white","filled":"#334b5d","bar":"none"}[marker]),"Arrowhead fill: "+marker)
    for i,item in enumerate(mapping["legend"]):
        p=elements.get("legend-edge-"+str(i)); t=elements.get("legend-label-"+str(i)); marker=expected_markers[item["type"]]
        check(p is not None and p.get("marker-end")==("url(#marker-"+marker+")" if marker else None),"Legend arrow: "+str(i))
        check(t is not None and labeltext(t)==item["label"],"Legend text: "+str(i))
        check(p is not None and p.get("stroke-dasharray")==("7 5" if item["dashed"] else None),"Legend line convention: "+str(i))
    if encoding:
        lo,hi=encoding["domain"]
        for i in range(60):
            e=elements.get("data-legend-"+str(i))
            check(e is not None and e.get("fill")==expected_color(lo+(hi-lo)*i/59),"Data legend stop: "+str(i))
    report={"mechanical_pass":not errors,"check_count":len(checked),"errors":errors,"checks":checked,"scientific_validity":"requires comparison with actual source by Agent","visual_review":"requires actual PNG/PDF inspection","uncertainty":mapping["uncertainty"]}
    dump(out/"audit.json",report); return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("folder");a=p.parse_args()
    try:
        r=audit(a.folder); print(f"Mechanical checks: {r['check_count']}; errors: {len(r['errors'])}")
        for e in r["errors"]: print(e)
        sys.exit(0 if r["mechanical_pass"] else 2)
    except Exception as e: print(str(e),file=sys.stderr);sys.exit(2)
