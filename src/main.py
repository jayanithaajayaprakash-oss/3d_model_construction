"""Interactive and batch entry point for the workbook-driven flyover."""

import argparse
import hashlib
import json
import os
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import assembly
import exchange
import export
import history
import reader
import validation
from paths import locate


def save(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8"
    )


def run(args):
    base = ROOT / "outputs" / args.mode
    base.mkdir(parents=True, exist_ok=True)
    stamp = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )
    out = base / (stamp + ".pending")
    out.mkdir()
    checks = []

    def log(status, check, detail=""):
        checks.append(dict(status=status, check=check, detail=detail))

    summary = dict(run=stamp, mode=args.mode, engineering_release=False)
    code = 0
    try:
        raw = (
            args.path
            or input("Path to Excel, CSV or JSON [Enter for bundled master]: ").strip()
        )
        path = locate(raw, ROOT)
        print("Input:", path, flush=True)
        summary.update(
            source=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
        data = reader.read(path)
        save(out / "source.json", data)
        model = reader.normalize(data, args.route, args.section, log)
        save(out / "normalized.json", model)
        export.csv_base(out, model)
        if args.mode == "engineering":
            log(
                "WARN",
                "engineering_hold",
                "Review source, survey datum, alignment, support and seat schedules, tolerances and design approvals. Default values are proposals only.",
            )
            summary["result"] = "REVIEW"
        else:
            cfg = json.loads((ROOT / "config/demo.json").read_text())
            save(out / "assumptions.json", cfg)
            log(
                "WARN",
                "demo",
                "Assumed levels, pile grid, cap orientation and detailing. See assumptions.json.",
            )
            objects, geo = assembly.assemble(model, cfg, log)
            validation.inspect_meshes(objects, geo, log)
            if any(c["status"] == "FAIL" for c in checks):
                raise ValueError("Mesh validation failed")
            export.write(out, model, objects, geo, cfg)
            if args.compare:
                history.compare(base / args.compare, out, summary)
            binary = exchange.encode(objects)
            reports = exchange.verify(binary, objects)
            log("PASS", "glb_round_trip", f"{len(reports)} objects checked")
            save(
                out / "components.json",
                [
                    dict(
                        id=o["id"],
                        kind=o["kind"],
                        centroid=o["centroid_m"],
                        **reports[o["id"]],
                    )
                    for o in objects
                ],
            )
            summary.update(
                result="DEMO",
                length_m=float(geo["distances"][-1]),
                origin=[*geo["en"][0].tolist(), float(geo["datum"])],
                counts=dict(Counter(o["kind"] for o in objects)),
                glb_sha256=hashlib.sha256(binary).hexdigest(),
            )
            save(
                out / "coordinates.json",
                export.coordinate_payload(model, geo, objects, summary),
            )
            (out / "Flyover.glb").write_bytes(binary)
    except Exception as exc:
        log("FAIL", "pipeline", f"{type(exc).__name__}: {exc}")
        print(checks[-1]["detail"], file=sys.stderr)
        summary["result"] = "FAILED"
        code = 1
    summary["checks"] = dict(Counter(c["status"] for c in checks))
    save(out / "validation_report.json", checks)
    save(out / "summary.json", summary)
    final = base / stamp
    os.rename(out, final)
    print(summary["result"], summary["checks"], final)
    return code


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", nargs="?")
    p.add_argument("--route")
    p.add_argument("--compare", help="Earlier demo run ID")
    p.add_argument("--section")
    p.add_argument("--mode", choices=["demo", "engineering"], default="demo")
    sys.exit(run(p.parse_args()))
