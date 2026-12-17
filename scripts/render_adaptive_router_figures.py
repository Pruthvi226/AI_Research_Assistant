"""Render dependency-free SVG figures from measured adaptive evaluation JSON."""
import argparse
import html
import json
from pathlib import Path


def svg_start(title, description, width=920, height=560):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
            '<rect width="100%" height="100%" fill="#ffffff"/>',
            '<style>text{font-family:Arial,sans-serif;fill:#253047}.axis{stroke:#38445a;stroke-width:1}.grid{stroke:#d9dee8;stroke-width:1}.label{font-size:13px}.title{font-size:21px;font-weight:bold}.legend{font-size:12px}</style>',
            f'<text x="70" y="34" class="title">{html.escape(title)}</text>',
            f'<text x="70" y="56" font-size="12">{html.escape(description)}</text>']


def axes(parts, x0, y0, x1, y1, xticks, yticks, xmap, ymap, xlabel, ylabel):
    for value, label in xticks:
        x = xmap(value)
        parts.append(f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y1}" class="grid"/>')
        parts.append(f'<text x="{x:.1f}" y="{y1+23}" text-anchor="middle" class="label">{label}</text>')
    for value, label in yticks:
        y = ymap(value)
        parts.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" class="grid"/>')
        parts.append(f'<text x="{x0-10}" y="{y+4:.1f}" text-anchor="end" class="label">{label}</text>')
    parts += [f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" class="axis"/>',
              f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" class="axis"/>',
              f'<text x="{(x0+x1)/2}" y="{y1+52}" text-anchor="middle" class="label">{xlabel}</text>',
              f'<text x="19" y="{(y0+y1)/2}" transform="rotate(-90 19 {(y0+y1)/2})" text-anchor="middle" class="label">{ylabel}</text>']


def pareto(data):
    parts = svg_start("SciFact train pilot: quality versus measured latency",
                      "30 selected train queries; warm CPU comparison; exploratory, not held-out")
    x0, y0, x1, y1 = 88, 95, 850, 440
    xmap = lambda x: x0 + x / 1800 * (x1-x0)
    ymap = lambda y: y1 - (y-.55) / .22 * (y1-y0)
    axes(parts, x0, y0, x1, y1, [(x,str(x)) for x in (0,300,600,900,1200,1500,1800)],
         [(y,f"{y:.2f}") for y in (.55,.60,.65,.70,.75)], xmap, ymap,
         "Mean latency per query (ms)", "nDCG@10")
    colors = {"bm25":"#64748b","dense":"#2563eb","hybrid":"#0f9d78","hybrid_rerank":"#dc633b"}
    names = {"bm25":"BM25", "dense":"Dense", "hybrid":"RRF hybrid", "hybrid_rerank":"RRF + cross-encoder"}
    entries = list(data["static_baselines"].items()) + [("adaptive_loo", data["learned_leave_one_out"])]
    colors["adaptive_loo"] = "#8b5cf6"; names["adaptive_loo"] = "Adaptive router (LOO)"
    for index,(key,row) in enumerate(entries):
        x,y=xmap(row["mean_latency_ms"]),ymap(row["mean_ndcg10"])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{colors[key]}"/>')
        parts.append(f'<text x="{x+10:.1f}" y="{y-8-index%2*13:.1f}" font-size="12">{names[key]}</text>')
    parts.append('</svg>')
    return '\n'.join(parts)


def budget_plot(data):
    parts = svg_start("Selective cross-encoder reranking budget sweep",
                      "Measured paired outcomes; policy ranking from leave-one-query-out train fits")
    x0,y0,x1,y1=88,95,850,440
    xmap=lambda x:x0+x/1.0*(x1-x0)
    ymap=lambda y:y1-(y-.58)/.2*(y1-y0)
    axes(parts,x0,y0,x1,y1,[(x,f"{x:.0%}") for x in (0,.1,.25,.5,.75,1)],
         [(y,f"{y:.2f}") for y in (.60,.65,.70,.75)],xmap,ymap,"Cross-encoder call budget","nDCG@10")
    series=[("selective_reranking","Learned utility gate","#7c3aed"),
            ("random_matched_reranking","Random matched calls","#64748b"),
            ("margin_reranking","BM25 margin","#2563eb"),
            ("entropy_reranking","Lexical entropy","#0f9d78")]
    for key,label,color in series:
        coords=[]
        for point in data["budget_sweep"]:
            row=point[key]; budget=row["cross_encoder_queries"]/data["query_count"]
            coords.append((xmap(budget),ymap(row["mean_ndcg10"])))
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}"/>')
        for x,y in coords: parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>')
    for index,(key,label,color) in enumerate(series):
        y=480+index*18
        parts.append(f'<line x1="110" y1="{y}" x2="140" y2="{y}" stroke="{color}" stroke-width="3"/><text x="150" y="{y+4}" class="legend">{label}</text>')
    parts.append('</svg>')
    return '\n'.join(parts)


def routing_plot(data):
    parts=svg_start("Adaptive router actions under leave-one-query-out scoring",
                    "30 selected train queries; action counts show cross-validated policy choices")
    actions=data["learned_leave_one_out"]["action_distribution"]
    names=["bm25","dense","hybrid","hybrid_rerank"]
    labels=["BM25","Dense","Hybrid","Hybrid + rerank"]
    colors=["#64748b","#2563eb","#0f9d78","#dc633b"]
    x0,y0,x1,y1=150,100,810,440
    maxv=max(actions.values())+3
    for tick in range(0,maxv+1,5):
        y=y1-tick/maxv*(y1-y0)
        parts.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" class="grid"/><text x="{x0-12}" y="{y+4:.1f}" text-anchor="end" class="label">{tick}</text>')
    for i,(name,label,color) in enumerate(zip(names,labels,colors)):
        x=x0+45+i*160; value=actions[name]; height=value/maxv*(y1-y0)
        parts.append(f'<rect x="{x}" y="{y1-height:.1f}" width="90" height="{height:.1f}" fill="{color}"/>')
        parts.append(f'<text x="{x+45}" y="{y1-height-8:.1f}" text-anchor="middle" class="label">{value}</text>')
        parts.append(f'<text x="{x+45}" y="{y1+23}" text-anchor="middle" class="label">{label}</text>')
    parts.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" class="axis"/><line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" class="axis"/>')
    parts.append('</svg>')
    return '\n'.join(parts)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    data=json.loads(args.input.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True,exist_ok=True)
    figures={"adaptive-router-pareto.svg":pareto(data),"adaptive-rerank-budget.svg":budget_plot(data),
             "adaptive-router-actions.svg":routing_plot(data)}
    for name,content in figures.items(): (args.output_dir/name).write_text(content+"\n",encoding="utf-8")
    print(json.dumps({"figures":list(figures),"source_query_count":data["query_count"]}))
