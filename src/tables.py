import csv

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def write(out, cfg):
    w = Workbook()
    w.remove(w.active)

    def sheet(name, header, rows, widths):
        s = w.create_sheet(name)
        s.append(header)
        for cell in s[1]:
            cell.fill = PatternFill("solid", fgColor="15465B")
            cell.font = Font(bold=True, color="FFFFFF")
        for row in rows:
            s.append(row)
        s.freeze_panes = "B2"
        s.auto_filter.ref = s.dimensions
        s.row_dimensions[1].height = 24
        for j, width in enumerate(widths, 1):
            s.column_dimensions[get_column_letter(j)].width = width
        return s

    notes = [
        [
            "Use",
            "DEMO ONLY. Workbook plan with synthetic foundations, heights and detailing.",
        ],
        [
            "2D plan",
            "One row per mesh vertex. Vertically aligned vertices share X and Y.",
        ],
        [
            "3D vertices",
            "Join on element and vertex. Indices start at zero within each element.",
        ],
        ["Frames", "X east, Y north, Z up in metres. GLB stores X, Z, negative Y."],
        ["Origin", "First support insertion point. Z zero is the first pile cap top."],
        [
            "Station",
            "Cumulative straight chord distance from first support. Survey chainage remains unresolved.",
        ],
        ["Workbook", "Pier catalogue D:E, K:S. Selected uniform deck. Span table A:G."],
        [
            "Alignment",
            "Straight segments between insertion points. Average tangent at internal supports.",
        ],
        [
            "Section",
            "Standard section throughout. Negative transverse slope, longitudinal profile follows supplied cap levels or a level default.",
        ],
        [
            "Foundation",
            "Assumed 3 by 2 pile group. Footing length across bridge. Rectangular cap.",
        ],
        [
            "Seating",
            "Pedestal height uses the second support reference adjusted for crossfall.",
        ],
        [
            "Details",
            "Synthetic abutment profile, girder details, barriers and lane paint.",
        ],
        [
            "Precision",
            "CSV retains full float32 positions. Excel displays six decimal places.",
        ],
    ]
    sheet("Read me", ["Topic", "Flyover demonstration"], notes, [24, 110])
    sheet(
        "Dummy inputs",
        ["Parameter", "Demo value"],
        [(k, str(v)) for k, v in cfg.items()],
        [40, 40],
    )
    for filename, name in [
        ("support_centres", "Supports"),
        ("spans", "Spans"),
        ("plan_2D", "2D plan"),
        ("vertices_3D", "3D vertices"),
        ("triangles", "Triangles"),
    ]:
        with (out / (filename + ".csv")).open(encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)

            def records(reader=reader, header=header):
                for row in reader:
                    yield [
                        float(v)
                        if key.endswith("_m")
                        else int(v)
                        if key in ["vertex", "face", "v0", "v1", "v2"]
                        else v
                        for key, v in zip(header, row, strict=False)
                    ]

            s = sheet(
                name,
                header,
                records(),
                [34] + [max(18, len(key) + 3) for key in header[1:]],
            )
            for row in s.iter_rows(min_row=2):
                for cell in row:
                    if header[cell.column - 1].endswith("_m"):
                        cell.number_format = "0.000000"
    w.save(out / "Coordinates.xlsx")
