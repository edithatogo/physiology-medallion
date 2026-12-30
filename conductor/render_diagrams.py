"""Render the declared descriptive DAG through the unmodified shared renderer."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def render() -> dict[str, str]:
    graph_path = ROOT / "conductor/pipeline.json"
    graph_bytes = graph_path.read_bytes()
    graph = json.loads(graph_bytes)
    source = ROOT / "vendor/repository_standards/scripts/research_evidence.py"
    spec = importlib.util.spec_from_file_location("shared_research_evidence", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    bpmn, mermaid, _ = module.render_pipeline(graph)
    tree = ET.fromstring(bpmn)
    positions = {"Start": (360, 20, 36, 36), "Admission": (250, 95, 260, 65),
                 "Bronze": (250, 200, 260, 65), "Silver": (250, 305, 260, 65),
                 "Gold": (250, 410, 260, 65), "Evidence": (250, 515, 260, 65),
                 "Review": (80, 630, 260, 65), "Preservation": (420, 630, 260, 65),
                 "Readiness": (250, 750, 260, 65), "Finish": (360, 855, 36, 36)}
    ns = module.NS
    for shape in tree.findall(".//bpmndi:BPMNShape", ns):
        key = shape.attrib["bpmnElement"]
        x, y, width, height = positions[key]
        shape.find("dc:Bounds", ns).attrib.update(
            x=str(x), y=str(y), width=str(width), height=str(height))
    flows = {flow.attrib["id"]: (flow.attrib["sourceRef"], flow.attrib["targetRef"])
             for flow in tree.findall(".//bpmn:sequenceFlow", ns)}
    for edge in tree.findall(".//bpmndi:BPMNEdge", ns):
        start, end = flows[edge.attrib["bpmnElement"]]
        x, y, width, height = positions[start]
        xx, yy, ww, _ = positions[end]
        points = edge.findall("di:waypoint", ns)
        points[0].attrib.update(x=str(x + width // 2), y=str(y + height))
        points[1].attrib.update(x=str(xx + ww // 2), y=str(yy))
    ET.indent(tree, space="  ")
    digest = hashlib.sha256(graph_bytes).hexdigest()
    comment = f"Generated from conductor/pipeline.json sha256:{digest}; descriptive, not executed."
    return {
        "docs/pipeline.bpmn": '<?xml version="1.0" encoding="UTF-8"?>\n'
        + f"<!-- {comment} -->\n" + ET.tostring(tree, encoding="unicode") + "\n",
        "docs/architecture.mmd": f"%% {comment}\n" + mermaid.replace("flowchart LR", "flowchart TD", 1),
    }


if __name__ == "__main__":
    for relative, content in render().items():
        (ROOT / relative).write_text(content, encoding="utf-8")
