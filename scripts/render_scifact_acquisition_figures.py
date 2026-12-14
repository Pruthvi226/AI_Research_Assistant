"""Render static vector and raster figures from saved held-out results only."""
from __future__ import annotations

import argparse
import gzip
import html
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


class Figure:
    def __init__(self, width=1200, height=780, title=""):
        self.width, self.height, self.title = width, height, title
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                      f'<title>{html.escape(title or "Scientific retrieval results")}</title>',
                      '<desc>Held-out SciFact retrieval results with labeled axes, measured latency, and uncertainty intervals.</desc>',
                      '<rect width="100%" height="100%" fill="#ffffff"/>']
        self.pdf_path = None
        self.pdf_canvas = None
        self.font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 17)
        self.font_small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
        self.font_title = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 23)
        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image)

    def line(self, x1, y1, x2, y2, color="#6b7280", width=2, dash=False):
        self.parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{width}"{(" stroke-dasharray=\"7 6\"") if dash else ""}/>')
        self.draw.line((x1, y1, x2, y2), fill=color, width=width)
        if self.pdf_canvas:
            self.pdf_canvas.setStrokeColor(color)
            self.pdf_canvas.setLineWidth(width * .55)
            if dash:
                self.pdf_canvas.setDash(4, 3)
            self.pdf_canvas.line(x1 * .6, (self.height - y1) * .6, x2 * .6, (self.height - y2) * .6)
            self.pdf_canvas.setDash()

    def circle(self, x, y, radius, color, label=""):
        self.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" fill="{color}"/>')
        if label:
            self.parts.append(f'<title>{label}</title>')
        self.draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color)
        if self.pdf_canvas:
            self.pdf_canvas.setFillColor(color)
            self.pdf_canvas.circle(x * .6, (self.height-y) * .6, radius * .6, fill=1, stroke=0)

    def rect(self, x, y, w, h, color):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
        self.draw.rectangle((x, y, x+w, y+h), fill=color)
        if self.pdf_canvas:
            self.pdf_canvas.setFillColor(color)
            self.pdf_canvas.rect(x*.6, (self.height-y-h)*.6, w*.6, h*.6, fill=1, stroke=0)

    def text(self, x, y, value, size=17, color="#111827", anchor="start"):
        escaped = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-family="Arial,sans-serif" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escaped}</text>')
        font = self.font_title if size >= 22 else self.font if size >= 16 else self.font_small
        left = x if anchor == "start" else x - self.draw.textlength(str(value), font=font) / 2 if anchor == "middle" else x - self.draw.textlength(str(value), font=font)
        self.draw.text((left, y-size), str(value), fill=color, font=font)
        if self.pdf_canvas:
            self.pdf_canvas.setFillColor(color)
            self.pdf_canvas.setFont("Helvetica", size * .6)
            pdfx = x * .6
            if anchor == "middle":
                self.pdf_canvas.drawCentredString(pdfx, (self.height-y)*.6, str(value))
            elif anchor == "end":
                self.pdf_canvas.drawRightString(pdfx, (self.height-y)*.6, str(value))
            else:
                self.pdf_canvas.drawString(pdfx, (self.height-y)*.6, str(value))

    def start_pdf(self, path):
        from reportlab.pdfgen import canvas
        self.pdf_path = path
        self.pdf_canvas = canvas.Canvas(str(path), pagesize=(self.width*.6, self.height*.6), pageCompression=1)

    def save(self, stem):
        stem.parent.mkdir(parents=True, exist_ok=True)
        self.parts.append("</svg>")
        (stem.with_suffix(".svg")).write_text("\n".join(self.parts), encoding="utf-8")
        self.image.save(stem.with_suffix(".png"), dpi=(144, 144), optimize=True)
        if self.pdf_canvas:
            self.pdf_canvas.showPage()
            self.pdf_canvas.save()


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def quality_cost(report, out):
    fig = Figure(title="BEIR SciFact held-out retrieval quality and latency")
    fig.start_pdf(out.with_name(out.name + "-quality-cost.pdf"))
    fig.text(600, 46, "BEIR SciFact held-out retrieval quality and latency", 26, anchor="middle")
    left, right, top, bottom = 125, 1110, 105, 650
    x0, x1 = 0.0, 280.0
    y0, y1 = 0.60, 0.66
    sx = lambda x: left + (x-x0)/(x1-x0)*(right-left)
    sy = lambda y: bottom - (y-y0)/(y1-y0)*(bottom-top)
    for tick in range(0, 281, 40):
        x = sx(tick)
        fig.line(x, top, x, bottom, "#e5e7eb", 1)
        fig.text(x, bottom+30, str(tick), 14, "#4b5563", "middle")
    for tick in np.arange(y0, y1+.0001, .01):
        y = sy(float(tick))
        fig.line(left, y, right, y, "#e5e7eb", 1)
        fig.text(left-17, y+5, f"{tick:.2f}", 14, "#4b5563", "end")
    fig.line(left, top, left, bottom, "#374151", 2)
    fig.line(left, bottom, right, bottom, "#374151", 2)
    fig.text((left+right)/2, 710, "Mean per-query retrieval latency (ms; feature extraction included)", 17, anchor="middle")
    fig.text(32, 92, "nDCG@10", 16)
    colors = {"always_bm25": "#1f4e79", "always_tfidf": "#528b8b", "always_rrf": "#9a6b2f",
              "always_bm25_tfidf_rerank100": "#8e5c7b", "direct_utility_50pct_budget": "#167d67",
              "marginal_uncertainty": "#6554a4", "random_action_frequency_matched": "#7c8798"}
    offsets = {"always_bm25": (8, -10), "always_tfidf": (8, -8), "always_rrf": (-10, -18),
               "always_bm25_tfidf_rerank100": (8, 13), "direct_utility_50pct_budget": (8, -16),
               "marginal_uncertainty": (8, 18), "random_action_frequency_matched": (8, 18)}
    labels = {"always_bm25": "BM25", "always_tfidf": "TF-IDF", "always_rrf": "RRF",
              "always_bm25_tfidf_rerank100": "BM25→TF-IDF rerank",
              "direct_utility_50pct_budget": "Direct utility (50% budget)",
              "marginal_uncertainty": "Marginal uncertainty", "random_action_frequency_matched": "Random, frequency/cost matched"}
    for key, color in colors.items():
        value = report["policies"][key]
        x, y = sx(value["latency_ms"]), sy(value["quality"])
        fig.circle(x, y, 8, color, f'{labels[key]}: {value["quality"]:.4f} nDCG@10, {value["latency_ms"]:.1f} ms')
        dx, dy = offsets[key]
        fig.text(x+dx, y+dy, labels[key], 14, color)
    fig.text(left, 755, "300 queries • 247 within-test groups • cross-partition paper overlap found", 14, "#4b5563")
    fig.save(out.with_name(out.name + "-quality-cost"))


def paired_intervals(report, out):
    comparisons = [
        ("Direct 50% budget − BM25", "direct_vs_bm25", "#167d67"),
        ("Marginal uncertainty − direct", "marginal_vs_direct", "#6554a4"),
        ("Direct 50% budget − random", "direct_vs_random_control", "#7c8798"),
    ]
    fig = Figure(title="Paired test-set nDCG@10 differences")
    fig.start_pdf(out.with_name(out.name + "-paired-intervals.pdf"))
    fig.text(600, 46, "Paired test-set nDCG@10 differences", 26, anchor="middle")
    left, right, top, bottom = 270, 1080, 125, 620
    x0, x1 = -.03, .03
    sx = lambda x: left + (x-x0)/(x1-x0)*(right-left)
    fig.line(sx(0), top, sx(0), bottom, "#374151", 2)
    fig.line(sx(-.01), top, sx(-.01), bottom, "#be3c36", 2, dash=True)
    for tick in np.arange(x0, x1+.0001, .01):
        x = sx(float(tick))
        fig.line(x, bottom, x, bottom+9, "#374151", 1)
        fig.text(x, bottom+34, f"{tick:+.2f}", 15, "#4b5563", "middle")
        fig.line(x, top, x, bottom, "#e5e7eb", 1)
    for i, (label, key, color) in enumerate(comparisons):
        y = top + 80 + i*140
        stat = report["paired_group_statistics"][key]
        mean = stat["mean_difference"]
        lo, hi = stat["ci95_cluster_bootstrap"]
        fig.line(sx(lo), y, sx(hi), y, color, 5)
        fig.line(sx(lo), y-13, sx(lo), y+13, color, 2)
        fig.line(sx(hi), y-13, sx(hi), y+13, color, 2)
        fig.circle(sx(mean), y, 8, color)
        fig.text(250, y+5, label, 16, anchor="end")
        label_x = sx(hi)+10
        if label_x > right-210:
            fig.text(right-6, y-8, f"{mean:+.4f} [{lo:+.4f}, {hi:+.4f}]", 14, color, anchor="end")
        else:
            fig.text(label_x, y-8, f"{mean:+.4f} [{lo:+.4f}, {hi:+.4f}]", 14, color)
    fig.text((left+right)/2, 710, "Paired difference in nDCG@10 (10,000 within-test-group bootstrap resamples)", 16, anchor="middle")
    fig.text(sx(-.01), 105, "−0.01 noninferiority margin", 13, "#be3c36", anchor="middle")
    fig.text(left, 755, "Within-test group intervals; cross-partition dependence is not captured", 14, "#4b5563")
    fig.save(out.with_name(out.name + "-paired-intervals"))


def latency_distributions(raw, out):
    costs = {action: [] for action in ("bm25", "tfidf", "rrf", "bm25_tfidf_rerank100")}
    for row in raw:
        feature_cost = row["stage0_feature_cost_ms"]
        for action in costs:
            costs[action].append(feature_cost + row["costs_ms"][action])
    fig = Figure(title="Held-out per-query latency distribution")
    fig.start_pdf(out.with_name(out.name + "-latency-distribution.pdf"))
    fig.text(600, 46, "Held-out per-query latency distribution", 26, anchor="middle")
    labels = [("bm25", "BM25"), ("tfidf", "TF-IDF"), ("rrf", "RRF"), ("bm25_tfidf_rerank100", "BM25 + rerank")]
    left, right, top, bottom = 240, 1050, 120, 650
    max_x = 500.0
    sx = lambda x: left + x/max_x*(right-left)
    for tick in range(0, 501, 100):
        x = sx(tick)
        fig.line(x, top, x, bottom, "#e5e7eb", 1)
        fig.text(x, bottom+30, str(tick), 14, "#4b5563", "middle")
    fig.line(left, bottom, right, bottom, "#374151", 2)
    for i, (key, label) in enumerate(labels):
        arr = np.asarray(costs[key])
        p05, q1, med, q3, p95 = np.quantile(arr, [.05, .25, .5, .75, .95])
        y = top + 65 + i*125
        color = "#1f4e79" if key == "bm25" else "#528b8b" if key == "tfidf" else "#9a6b2f" if key == "rrf" else "#8e5c7b"
        fig.text(220, y+5, label, 16, anchor="end")
        fig.line(sx(float(p05)), y, sx(float(p95)), y, color, 3)
        fig.line(sx(float(p05)), y-11, sx(float(p05)), y+11, color, 2)
        fig.line(sx(float(p95)), y-11, sx(float(p95)), y+11, color, 2)
        fig.rect(sx(float(q1)), y-18, sx(float(q3))-sx(float(q1)), 36, color)
        fig.line(sx(float(med)), y-19, sx(float(med)), y+19, "#111827", 3)
        fig.text(min(sx(float(p95))+8, right-8), y-24, f"p50 {med:.1f} ms", 13, color)
    fig.text((left+right)/2, 710, "Observed per-query latency including stage-zero feature extraction (ms)", 16, anchor="middle")
    fig.text(left, 755, "Boxes: interquartile range • whiskers: 5th–95th percentiles • n=300", 14, "#4b5563")
    fig.save(out.with_name(out.name + "-latency-distribution"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-report", type=Path, required=True)
    parser.add_argument("--test-runs", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.test_report.read_text(encoding="utf-8"))
    raw = read_jsonl(args.test_runs)
    if len(raw) != report["query_count"]:
        raise ValueError("Test result count mismatch")
    quality_cost(report, args.output_dir)
    paired_intervals(report, args.output_dir)
    latency_distributions(raw, args.output_dir)
    print(json.dumps({"figures": [str(path) for path in sorted(args.output_dir.parent.glob(args.output_dir.name + "-*.svg"))],
                      "test_queries": len(raw), "source_sha256": report["input_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
