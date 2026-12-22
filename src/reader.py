"""Read a master workbook, flat support table or structured route."""

import csv
import json
import math
import re

import openpyxl

from workflows import require


def key(value):
    return re.sub("[^a-z0-9]", "", str(value).lower())


def clean(row):
    result = {}
    for k, v in row.items():
        if k is None or not key(k):
            continue
        require(key(k) not in result, f"Duplicate header {k}")
        if v is not None and str(v).strip() != "":
            result[key(k)] = v.strip() if isinstance(v, str) else v
    return result


def pick(row, *names, default=None):
    return next((row[key(n)] for n in names if key(n) in row), default)


def ident(value):
    require(
        value is not None and re.fullmatch(r"[\w][\w .:/-]*", str(value)),
        f"Invalid identifier {value}",
    )
    return str(value)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def read(path):
    ext = path.suffix.lower()
    if ext == ".xlsx":
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)

        def rows(title):
            if title not in book.sheetnames:
                return []
            source = book[title].values
            header = next(source)
            return [
                clean(dict(zip(header, r, strict=True)))
                for r in source
                if any(x is not None for x in r)
            ]

        title = next(
            (t for t in ("3D_Pier_Master_Catalog", "Supports") if t in book.sheetnames),
            book.sheetnames[0],
        )
        data = dict(
            supports=rows(title),
            spans=rows("Span_&_Longitudinal_Profile") or rows("Spans"),
            sections=rows("Superstructure_3D_Deck") or rows("Sections"),
            corners=rows("3D_Footing_Polygons"),
        )
        book.close()
    elif ext == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            sample = f.read(8192)
            f.seek(0)
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
            except csv.Error:
                delimiter = ","
            reader = csv.reader(f, delimiter=delimiter)
            header = next(reader)
            data = {
                "supports": [
                    clean(dict(zip(header, r, strict=True))) for r in reader if any(r)
                ]
            }
    elif ext == ".json":
        obj = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        data = {"supports": obj} if isinstance(obj, list) else obj
        require(isinstance(data, dict), "Expected object or list")
        data = {
            k: [clean(r) for r in data.get(k, [])]
            for k in ("supports", "spans", "sections", "corners")
        }
    else:
        raise ValueError("Choose an XLSX, CSV or JSON file")
    require(data["supports"], "Missing support rows")
    return data


FIELDS = [
    ("footing_length_m", "Footing Length (m)", 7.2),
    ("footing_width_m", "Footing Width (m)", 5.5),
    ("cap_width_m", "Pier Cap Width (mm)", 13.6),
    ("center_depth_m", "Pier Cap Center Depth (mm)", 2.5),
    ("tip_depth_m", "Pier Cap Tip Depth (mm)", 1.5),
    ("cantilever_m", "Pier Cap Cantilever (mm)", 3),
    ("shaft_width_m", "Pier Shaft Width (mm)", 5),
    ("shaft_thickness_m", "Pier Shaft Thickness (mm)", 2.5),
    ("pedestal_height_m", "Pedestal Height (mm)", 0.9),
    ("bearing_offset_m", "Bearing Offset (mm)", 0.75),
]
DECK = [
    ("deck_width_m", "Carriageway Deck Width (mm)", 15.05),
    ("road_width_m", "Roadway Width (mm)", 14),
    ("slab_m", "Deck Slab Thk (mm)", 0.3),
    ("wear_m", "Wearing Coat Thk (mm)", 0.054),
    ("crossfall_pct", "Cross Slope (%)", 2.5),
    ("barrier_m", "Crash Barrier Width (mm)", 0.525),
    ("girder_depth_m", "Girder Depth (mm)", 2.2),
]


def route(row):
    return str(pick(row, "carriageway", "route", default="Main"))


def normalize(data, requested, section_id, log):
    routes = list(dict.fromkeys(map(route, data["supports"])))
    choice = requested or (
        "LHS Carriageway" if "LHS Carriageway" in routes else routes[0]
    )
    require(choice in routes, "Available routes " + str(routes))
    log("PASS", "route", f"{choice} from {routes}")

    def measure(row, field, owner):
        name, label, fallback = field
        raw = pick(row, name)
        if raw is None:
            raw = pick(row, label)
            if raw is None:
                log("WARN", owner + ":" + name, f"Demo default {fallback}")
                return fallback
            if "(mm)" in label:
                raw = float(raw) / 1000
        v = float(raw)
        require(
            math.isfinite(v) and (v > 0 or name == "crossfall_pct"),
            f"{owner} invalid {name}",
        )
        return v

    supports = {}
    for n, row in enumerate(data["supports"], 1):
        if route(row) != choice:
            continue
        sid = pick(row, "pier id", "support id", "id")
        if sid is None:
            sid = f"S{n}"
            log("WARN", sid + ":id_generated", "Missing support ID")
        sid = ident(sid)
        require(sid not in supports, "Duplicate support " + sid)
        x = pick(row, "Insertion Easting (X)", "Easting", "X", "x_m", "easting_m")
        y = pick(row, "Insertion Northing (Y)", "Northing", "Y", "y_m", "northing_m")
        require(x is not None and y is not None, "Missing X/Y for " + sid)
        xy = [float(x), float(y)]
        require(all(map(math.isfinite, xy)), "Nonfinite XY")
        role = pick(
            row,
            "role",
            default="abutment" if re.fullmatch("A[0-9]+", sid, re.I) else "pier",
        ).lower()
        require(role in ("abutment", "pier"), "Unsupported support role")
        z = pick(row, "cap_top_z_m", "z_m", "z")
        require(z is None or math.isfinite(float(z)), f"Invalid cap top Z at {sid}")
        supports[sid] = dict(
            cap_top_z_m=float(z) if z is not None else None,
            id=sid,
            role=role,
            x_m=xy[0],
            y_m=xy[1],
            **{f[0]: measure(row, f, sid) for f in FIELDS},
        )
    require(len(supports) >= 2, "Need two or more supports")
    supplied = sum(x["cap_top_z_m"] is not None for x in supports.values())
    require(
        supplied in (0, len(supports)),
        "Supply cap_top_z_m for every support or omit it throughout",
    )
    rows = [
        r
        for r in data.get("spans", [])
        if pick(r, "carriageway", "route", default=choice) == choice
    ]
    if not rows:
        require(not data.get("spans"), "No matching span table")
        rows = [
            dict(start=a, end=b)
            for a, b in zip(supports, list(supports)[1:], strict=False)
        ]
        log("WARN", "span_order", "Linked adjacent support rows in file order")
    links = {}
    ends = set()
    names = set()
    for n, r in enumerate(rows, 1):
        a = ident(pick(r, "from pier", "start", "from"))
        b = ident(pick(r, "to pier", "end", "to"))
        name = ident(pick(r, "span index", "id", default=f"Span-{n}"))
        require(
            a in supports
            and b in supports
            and a != b
            and a not in links
            and b not in ends
            and name not in names,
            "Duplicate, orphan or branching span " + name,
        )
        ends.add(b)
        names.add(name)
        offset = measure(
            r,
            (
                "bearing_offset_m",
                "Bearing Offset Pier CL (mm)",
                supports[a]["bearing_offset_m"],
            ),
            name,
        )
        dist = math.hypot(*(supports[a][k] - supports[b][k] for k in ["x_m", "y_m"]))
        nominal = float(pick(r, "span length (m)", "nominal_m", default=dist))
        require(0 < nominal < math.inf and dist > 0, "Invalid span length")
        log(
            "WARN" if abs(nominal - dist) > 0.01 else "PASS",
            name + ":length",
            f"Chord {dist:.5f} m, nominal {nominal} m",
        )
        links[a] = dict(
            id=name, start=a, end=b, nominal_m=nominal, bearing_offset_m=offset
        )
    roots = set(supports) - ends
    require(
        len(roots) == 1, "Need one connected route, check cycles or isolated supports"
    )
    ids = [roots.pop()]
    while ids[-1] in links:
        ids.append(links[ids[-1]]["end"])
    require(len(ids) == len(supports), "Disconnected spans")
    sections = data.get("sections", [])
    sel = (
        next((s for s in sections if pick(s, "id", "section name") == section_id), None)
        if section_id
        else next(iter(sections), {})
    )
    require(sel is not None, "Unknown section")
    if len(sections) > 1:
        log("WARN", "section", "Uniform " + str(pick(sel, "id", "section name")))
    deck = {f[0]: measure(sel, f, "Deck") for f in DECK}
    match = re.search(r"(\d+)\s*girders?", str(pick(sel, "girder configuration")), re.I)
    count = pick(sel, "girder_count", default=match[1] if match else None)
    if count is None:
        log("WARN", "girder_count", "Demo default 4")
    deck["girder_count"] = int(count if count is not None else 4)
    require(0 < deck["girder_count"] <= 50, "Invalid girder count")
    corners = [r for r in data.get("corners", []) if route(r) == choice]
    for row in corners:
        if "review" in str(row.get("status", "")).lower():
            log(
                "WARN",
                "survey:" + str(row.get("cornerpointid")),
                str(row.get("verificationnotes")),
            )
    return dict(
        route=choice,
        supports=[supports[k] for k in ids],
        spans=[links[k] for k in ids[:-1]],
        sections=[deck],
        corners=corners,
    )
