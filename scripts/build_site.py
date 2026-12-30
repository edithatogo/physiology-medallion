#!/usr/bin/env python3
"""Generate a static research view from canonical metadata and supplied receipts.

Formats existing results; performs no physiological analysis.
"""
import argparse
from collections import Counter
import hashlib
from html import escape
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def value(item):
    if item is None:
        return "Not established"
    if isinstance(item, float):
        return f"{item:.4g}"
    if isinstance(item, (dict, list)):
        return escape(json.dumps(item, ensure_ascii=False, sort_keys=True))
    return escape(str(item).replace("_", " "))


def table(headers, rows, element_id=""):
    heading = "".join(f"<th scope='col'>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return (f"<div class='table-wrap'><table id='{element_id}'><thead><tr>{heading}</tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def benchmark(results_dir):
    if results_dir is None or not (results_dir / "gold/summary.json").exists():
        return "<p>No completed result supplied to this build. Inspect the exact Actions attempt; absence is not a passing result.</p>", []
    path = results_dir / "gold/summary.json"
    summary = read(path)
    fields = ["endpoint", "method", "unit", "participant_equal_mae", "participant_equal_bias",
              "participant_equal_rmse", "output_availability", "evaluable_coverage", "participants"]
    rows = [[value(result.get(k)) for k in fields] for result in summary.get("results", [])]
    content = table([f.replace("_", " ") for f in fields], rows)
    content += "<p>These comparisons are conditional on declared references and availability. They do not establish contactless clinical performance or calibrated uncertainty.</p>"
    content += "<details><summary>Complete result, uncertainty and limitations</summary><pre>" + value(summary) + "</pre></details>"
    return content, [path]


def build(output, results_dir=None):
    output = Path(output)
    if output.exists():
        raise FileExistsError("Generate into a fresh directory; preserve prior builds")
    catalogue_path, readiness_path = ROOT / "catalogue/sources.json", ROOT / "conductor/readiness.json"
    catalogue, readiness = read(catalogue_path), read(readiness_path)
    sources = catalogue["sources"]
    counts = Counter(s["admission"]["acquisition"]["status"] for s in sources)
    rows, modalities = [], {}
    for source in sources:
        a = source["admission"]
        title = f"<a href='{escape(source['canonical_url'], quote=True)}'>{escape(source['title'])}</a><small>{value(source['source_version'])}</small>"
        rows.append([title, value(source["modalities"]), value(source.get("population")),
                     value(source.get("participant_count")), value(source.get("pairing")),
                     value(source["rights_disposition"].get("dataset_license")),
                     value(a["acquisition"]["status"]), value(a["analysis"]["status"]),
                     value(a["publication"]["status"]),
                     "<details><summary>Limits</summary>" + value(source.get("limitations")) + "</details>"])
        for modality in source["modalities"]:
            modalities.setdefault(modality, []).append(source["title"])
    source_table = table(["Source / edition", "Modalities", "Population", "Participants", "Pairing",
                          "Dataset licence", "Acquisition", "Analysis", "Publication", "Limits"], rows, "sources")
    modality_table = table(["Modality / reference label", "Described sources", "Sources"],
                           [[value(k), str(len(v)), value(v)] for k, v in sorted(modalities.items())])
    keys = ["id", "implementation", "execution", "scientific_qualification", "independent_review", "receiving", "operational"]
    readiness_table = table([k.replace("_", " ") for k in keys],
                            [[value(p[k]) for k in keys] for p in readiness["work_packages"]])
    results_html, result_inputs = benchmark(Path(results_dir) if results_dir else None)
    dataset_count = sum(s.get("source_type") == "dataset" for s in sources)
    content = f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>Physiological research evidence</title>
<style>
:root{{--ink:#153145;--muted:#516675;--paper:#f5f8fa;--accent:#086b73;--line:#cfdae1}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,sans-serif}}
header,main,footer{{max-width:1500px;margin:auto;padding:26px}}header{{border-bottom:1px solid var(--line)}}
h1{{font-size:clamp(2rem,4vw,3.4rem);line-height:1.12;max-width:1000px;margin:.3em 0}}h2{{margin-top:0}}
a{{color:var(--accent)}}nav{{display:flex;flex-wrap:wrap;gap:16px}}section{{background:white;border:1px solid var(--line);border-radius:12px;padding:22px;margin:22px 0}}
.tag{{letter-spacing:.09em;text-transform:uppercase;font-size:.8rem;font-weight:700;color:var(--accent)}}
.notice{{background:#fff7e7;border-left:5px solid #bb822d;padding:14px 18px;color:#785217}}
.cards{{display:flex;flex-wrap:wrap;gap:12px}}.card{{padding:16px;border:1px solid var(--line);border-radius:10px;flex:1;min-width:180px}}.card strong{{display:block;font-size:2rem}}
.table-wrap{{overflow:auto}}table{{border-collapse:collapse;min-width:700px;width:100%;font-size:.9rem}}th,td{{padding:10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}th{{background:#edf4f6}}
small{{display:block;color:var(--muted)}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.82rem}}details{{max-width:700px}}summary{{cursor:pointer;color:var(--accent)}}
label{{display:block;font-weight:600}}input{{font:inherit;padding:10px;border:1px solid var(--line);border-radius:6px;width:min(700px,100%);margin:6px 0 16px}}footer{{color:var(--muted);font-size:.9rem}}[hidden]{{display:none!important}}
</style></head><body><header><p class='tag'>Public-data research · Evidence before capability</p>
<h1>Physiological measurement and contactless sensing</h1><p>Source admission, measurement semantics and observed readiness in one reproducibly generated view.</p>
<nav aria-label='Sections'><a href='#catalogue'>Sources</a><a href='#modalities'>Modality coverage</a><a href='#results'>Benchmarks</a><a href='#readiness'>Readiness</a><a href='#limits'>Research limits</a></nav></header>
<main><p class='notice'><strong>Research only.</strong> Catalogue inclusion, successful execution and scientific qualification are separate. These outputs do not authorise clinical management, alarms or patient recording.</p>
<div class='cards'><div class='card'><strong>{len(sources)}</strong>Source entries</div><div class='card'><strong>{dataset_count}</strong>Dataset descriptions</div><div class='card'><strong>{counts['eligible'] + counts['admitted']}</strong>Acquisition-eligible sources</div><div class='card'><strong>{catalogue.get('scientifically_qualified_sources',0)}</strong>Scientifically qualified sources</div></div>
<section id='catalogue'><h2>Dataset and evidence catalogue</h2><p>{escape(catalogue['scope'])}. Acquisition eligibility does not imply acquisition or analytical admission.</p>
<label for='filter'>Filter by source, modality, population or status</label><input id='filter' type='search' placeholder='For example: radar, ECG, paediatric or restricted'><p id='count' aria-live='polite'>{len(sources)} entries shown</p>{source_table}</section>
<section id='modalities'><h2>Modality and reference coverage</h2><p>Catalogue mentions do not establish released raw measurements or simultaneous channels. Genuine pairing is source-specific; unrelated participants are never joined.</p>{modality_table}</section>
<section id='results'><h2>Observed benchmark results</h2>{results_html}</section>
<section id='readiness'><h2>Scientific and delivery readiness</h2><p>Single authoritative register, assessed {escape(readiness['as_of'])}. Newer attempt evidence may precede reviewed promotion.</p>{readiness_table}</section>
<section id='limits'><h2>Research limits and next evidence</h2>
<p>BIDMC is a contact-sensor clinical reference benchmark. CORA120 contains author-derived radar displacement and healthy-volunteer reference signals. These data alone cannot qualify contactless intensive-care prediction.</p>
<p>Calibration, external validation, sensor optimisation, physiological discovery and missing-channel reconstruction require their own evidence. No validated biomarker, economic value-of-information result, patient-specific digital twin or clinical alarm capability is declared.</p>
<p>Clock uncertainty, reference error, availability, participant sampling and domain differences remain distinct. Scripted breath holding is not clinical apnoea; respiratory effort is not airflow; peripheral pulse is not electrical cardiac activity.</p>
<p>Prospective adult, paediatric and neonatal protocols need separate population, reference, privacy, sample-size and institutional review. Initial recording must be observational research without treatment or alarm influence.</p></section></main>
<footer><a href='sources.json'>Source catalogue</a> · <a href='readiness.json'>Readiness register</a> · <a href='build-manifest.json'>Build provenance</a> · <a href='https://github.com/edithatogo/physiology-medallion'>Repository</a></footer>
<script>const s=document.querySelector('#filter');const rows=[...document.querySelectorAll('#sources tbody tr')];s.addEventListener('input',()=>{{const q=s.value.trim().toLowerCase();let n=0;rows.forEach(r=>{{r.hidden=!r.textContent.toLowerCase().includes(q);if(!r.hidden)n++;}});document.querySelector('#count').textContent=n+' entries shown';}});</script>
</body></html>"""
    output.mkdir(parents=True)
    (output / "index.html").write_text(content, encoding="utf-8")
    shutil.copyfile(catalogue_path, output / "sources.json")
    shutil.copyfile(readiness_path, output / "readiness.json")
    inputs = [catalogue_path, readiness_path, Path(__file__), *result_inputs]
    manifest = {"schema_version": 1, "generator": "scripts/build_site.py", "research_analysis_performed": False,
                "inputs": [{"path": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name,
                            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
                "index_sha256": hashlib.sha256((output / "index.html").read_bytes()).hexdigest()}
    (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"site": str(output), "sources": len(sources), "result_supplied": bool(result_inputs)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--results", type=Path)
    args = parser.parse_args()
    build(args.output, args.results)
