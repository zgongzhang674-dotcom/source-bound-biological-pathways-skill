"""Draw supplied values without deriving statistics; retain original cells and editable SVG."""
import argparse
import copy
import math
from pathlib import Path
import shutil
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from common import dump, read_json, read_table, sha, number, identifier, font_for
from export_svg import render

COLORS=["#0072B2","#D55E00","#009E73","#CC79A7","#E69F00","#444444"]
MARKERS=["o","s","^","D","v","X"]


def build(spec_path,out):
    spec_path=Path(spec_path).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    spec=read_json(spec_path);normalized=copy.deepcopy(spec);sources={};manifest=[]
    for source in normalized["sources"]:
        sid=identifier(source["id"]);src=Path(source["path"])
        if sid in sources: raise ValueError("Duplicate source ID")
        if not src.is_absolute(): src=spec_path.parent/src
        dest=out/"sources"/(sid+src.suffix);dest.parent.mkdir(exist_ok=True)
        if dest.resolve()!=src.resolve():shutil.copyfile(src,dest)
        source["path"]=str(dest.relative_to(out));sources[sid]=read_table(dest,source)
        manifest.append({"id":sid,"path":source["path"],"sha256":sha(dest),"upstream_evidence":source.get("upstream_evidence",[])})
    panels=spec["panels"]
    if not panels:raise ValueError("No panels")
    if len({identifier(p['id']) for p in panels})!=len(panels):raise ValueError("Duplicate panel IDs")
    visible=str(spec.get("title",""))+str(spec.get("caption",""))+str(sources)
    visible+="".join(str(p.get(k,"")) for p in panels for k in ("xlabel","ylabel","title","color_label","error_definition"))
    font=font_for(visible,spec.get("font_family"))
    if font["missing_codepoints"]:raise ValueError("Font lacks required glyphs")
    width,height=spec.get("width_mm",180),spec.get("height_mm",110)
    columns=spec.get("columns",min(2,len(panels)))
    if not isinstance(columns,int) or not 1<=columns<=len(panels):raise ValueError("Invalid column count")
    plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"source-bound-bio-v1","text.usetex":False,"font.family":font["family"],"font.size":spec.get("font_size",9),"axes.spines.right":False,"axes.spines.top":False,"axes.unicode_minus":False})
    fig,axes=plt.subplots(math.ceil(len(panels)/columns),columns,figsize=(width/25.4,height/25.4),layout="constrained",squeeze=False)
    marks=[];panel_info=[]
    for p,ax in zip(panels,axes.flat):
        kind=p["kind"];pid=p["id"];data=sources[p["source"]]
        if kind not in ("bar","line","scatter","heatmap","box"):raise ValueError("Unsupported chart; adapt native plotting with evidence map")
        if not p.get("ylabel") or (kind!="heatmap" and not p.get("xlabel")):raise ValueError("Explicit labels and units required")
        groupfield=p.get("group");groups=list(dict.fromkeys(str(r["values"][groupfield]) if groupfield else "Data" for r in data))
        palette={g:p.get("colors",{}).get(g,COLORS[i%len(COLORS)]) for i,g in enumerate(groups)}
        categories=list(dict.fromkeys(str(r["values"][p["x"]]) for r in data)) if kind in ("bar","box","heatmap") else []
        if p.get("order"):
            if len(set(p["order"]))!=len(p["order"]) or set(p["order"])!=set(categories):raise ValueError("Explicit category order must match all data")
            categories=p["order"]
        if kind in ("bar","box"):
            keys=[(str(r["values"][p["x"]]),str(r["values"][groupfield]) if groupfield else "Data") for r in data]
            if len(keys)!=len(set(keys)):raise ValueError("Duplicate category/group; do not overlap raw replicates or invent aggregation")
        if kind=="heatmap":
            ys=list(dict.fromkeys(str(r["values"][p["y"]]) for r in data));z=np.full((len(ys),len(categories)),np.nan);seen=set()
            for row in data:
                v=row["values"];ix=categories.index(str(v[p["x"]]));iy=ys.index(str(v[p["y"]]))
                if (ix,iy) in seen:raise ValueError("Duplicate heatmap cell")
                seen.add((ix,iy));z[iy,ix]=number(v[p["value"]],"heatmap value")
                marks.append({"id":pid+"-cell-"+str(row["record"]),"source":p["source"],"record":row["record"],"fields":{k:p[k] for k in ("x","y","value")},"raw":v,"value":float(z[iy,ix]),"row":iy,"column":ix})
            if np.isnan(z).any():raise ValueError("Missing heatmap cells; show explicit NA using a custom masked plot")
            lo,hi=p.get("domain",[float(z.min()),float(z.max())])
            if lo>=hi or z.min()<lo or z.max()>hi:raise ValueError("Heatmap scale must contain all supplied values")
            im=ax.imshow(z,vmin=lo,vmax=hi,cmap=p.get("cmap","viridis"),aspect="auto",interpolation="nearest");im.set_gid(pid+"-heatmap")
            # pcolormesh keeps individual cells vector-editable, unlike imshow's embedded raster.
            im.remove();im=ax.pcolormesh(np.arange(len(categories)+1)-.5,np.arange(len(ys)+1)-.5,z,cmap=p.get("cmap","viridis"),vmin=lo,vmax=hi,shading="flat",rasterized=False);im.set_gid(pid+"-heatmap")
            ax.set_ylim(len(ys)-.5,-.5);ax.set_xticks(range(len(categories)),categories);ax.set_yticks(range(len(ys)),ys)
            fig.colorbar(im,ax=ax,label=p.get("color_label",p["value"]))
        else:
            for gi,g in enumerate(groups):
                rows=[r for r in data if (str(r["values"][groupfield]) if groupfield else "Data")==g]
                if p.get("sort_x") and kind=="line":rows=sorted(rows,key=lambda r:number(r["values"][p["x"]],"x"))
                xx=[];yy=[]
                for row in rows:
                    v=row["values"];rid=pid+"-mark-"+str(row["record"])
                    x=categories.index(str(v[p["x"]])) if categories else number(v[p["x"]],"x")
                    if kind=="box":
                        if len(groups)>1:raise ValueError("Grouped precomputed box plots require explicit custom positions")
                        stats={k:number(v[p[k]],k) for k in ("q1","med","q3","whislo","whishi")}
                        if not stats["whislo"]<=stats["q1"]<=stats["med"]<=stats["q3"]<=stats["whishi"]:raise ValueError("Invalid box quantile order")
                        art=ax.bxp([{**stats,"fliers":[]}],positions=[x],showfliers=False,patch_artist=True,widths=.6)
                        art["boxes"][0].set_gid(rid);art["boxes"][0].set_facecolor(palette[g]);value=stats
                    else:
                        value=number(v[p["y"]],"y");lo=hi=value
                        if p.get("error"):
                            err=number(v[p["error"]],"error")
                            if err<0 or not p.get("error_definition"):raise ValueError("Nonnegative errors need their supplied definition")
                            lo,hi=value-err,value+err
                        if p.get("error_low") or p.get("error_high"):
                            lo,hi=number(v[p["error_low"]],"low"),number(v[p["error_high"]],"high")
                            if not lo<=value<=hi or not p.get("error_definition"):raise ValueError("Invalid/undefined supplied uncertainty")
                        if p.get("yscale")=="log" and lo<=0:raise ValueError("Nonpositive value/error bound on log axis")
                        if p.get("ylim") and not p["ylim"][0]<=lo<=hi<=p["ylim"][1]:raise ValueError("Axis limits crop data or error bar")
                        if kind=="bar":
                            if p.get("yscale")=="log":raise ValueError("Use point plots for log data; bar baseline is zero")
                            bw=.8/len(groups);x=x-.4+bw*(gi+.5)
                            a=ax.bar([x],[value],width=bw,color=palette[g],label=g if row==rows[0] else None)[0];a.set_gid(rid)
                        elif kind=="scatter":
                            a=ax.plot([x],[value],linestyle="none",marker=MARKERS[gi%len(MARKERS)],color=palette[g],label=g if row==rows[0] else None)[0];a.set_gid(rid)
                        else:xx.append(x);yy.append(value)
                        if lo!=hi:
                            errors=ax.errorbar([x],[value],yerr=[[value-lo],[hi-value]],fmt="none",ecolor=palette[g],capsize=3)
                            for j,line in enumerate(errors.lines[1]+errors.lines[2]):line.set_gid(rid+"-uncertainty-"+str(j))
                    marks.append({"id":rid,"source":p["source"],"record":row["record"],"table_row":row["table_row"],"raw":v,"fields":{k:p[k] for k in ("x","y","error","error_low","error_high","q1","med","q3","whislo","whishi") if k in p},"value":value,"color":palette[g],"group":g})
                if kind=="line":
                    if len(set(xx))!=len(xx) or any(a>b for a,b in zip(xx,xx[1:])):raise ValueError("Line x must be unique and ordered; specify sort_x only when scientifically valid")
                    a=ax.plot(xx,yy,marker=MARKERS[gi%len(MARKERS)],color=palette[g],label=g)[0];a.set_gid(pid+"-series-"+str(gi))
            if categories:ax.set_xticks(range(len(categories)),categories)
            if len(groups)>1:ax.legend(frameon=False)
            if kind=="bar":
                low,high=ax.get_ylim();ax.set_ylim(min(0,low),max(0,high))
                if p.get("ylim") and not p["ylim"][0]<=0<=p["ylim"][1]:raise ValueError("Bar axis must include zero")
            if p.get("yscale"):ax.set_yscale(p["yscale"])
            if p.get("ylim"):ax.set_ylim(p["ylim"])
        ax.set_xlabel(p.get("xlabel",""));ax.set_ylabel(p["ylabel"]);ax.set_title(p.get("title",pid),loc="left")
        panel_info.append({"id":pid,"kind":kind,"xlim":list(ax.get_xlim()),"ylim":list(ax.get_ylim()),"error_definition":p.get("error_definition"),"colors":palette})
    for ax in axes.flat[len(panels):]:ax.set_visible(False)
    if spec.get("title"):fig.suptitle(spec["title"])
    caption=spec.get("caption","")
    definitions=list(dict.fromkeys(p["error_definition"] for p in panels if p.get("error_definition")))
    if definitions:caption+=("  " if caption else "")+"Error bars: "+"; ".join(definitions)+"."
    if any(p["kind"]=="box" for p in panels):caption+=("  " if caption else "")+"Boxes use supplied summaries; raw outliers not supplied."
    if caption:
        import textwrap
        fig.supxlabel("\n".join(textwrap.wrap(caption,max(40,int(width/1.7)))),fontsize=spec.get("font_size",9)-1)
    fig.savefig(out/"figure.svg",format="svg",metadata={"Date":None});plt.close(fig)
    dump(out/"spec.json",normalized)
    dump(out/"content-map.json",{"sources":manifest,"spec_sha256":sha(out/"spec.json"),"marks":marks,"panels":panel_info,"font":font,"statistics":"only supplied values/uncertainties; no inference","scientific_review":"pending source check","visual_review":"pending rendered inspection"})
    render(out/"figure.svg",out,spec.get("dpi",300))
    return len(marks)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("spec");p.add_argument("--out",required=True);a=p.parse_args()
    try:print("Rendered",build(a.spec,a.out),"source-linked values")
    except Exception as e:dump(Path(a.out)/"chart-failure.json",{"status":"failed","error":str(e)});print(str(e),file=sys.stderr);sys.exit(2)
