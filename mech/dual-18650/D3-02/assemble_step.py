"""Package the KiCad 10 STEP and four aligned mechanical groups.

These five OCCT AP214 exports share a millimetre, Z-up frame.
Copy each product hierarchy (including names, colours and instance transforms)
unchanged below an identity placement. No meshing or geometry conversions.
Run after exporting the fitted board with --no-dnp. See the adjacent README.
"""

import argparse
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
PCB = HERE.parents[2] / "ee" / "integrated" / "blackpants.step"
COHORT = (
    ("Frontpanel-LCD.step", "Front D3-02"),
    (PCB, "Blackpants D3-02 with W395HDC001-A, keyboard and SO-DIMM"),
    ("Backpanel-Integrated.step", "Rear D3-02"),
    ("LCD-Allowances.step", "LCD supports and seals"),
    ("Fastener-Gauges.step", "Fastener gauges"),
)
# STEP strings can themselves contain # characters or escaped quotes.
TOKEN = re.compile(r"'(?:[^']|'')*'|#(\d+)")


def root(n):
    lines = [
        "#3 = SHAPE_DEFINITION_REPRESENTATION(#4,#10);",
        "#4 = PRODUCT_DEFINITION_SHAPE('','',#5);",
        "#5 = PRODUCT_DEFINITION('design','',#6,#9);",
        "#6 = PRODUCT_DEFINITION_FORMATION('','',#7);",
        "#7 = PRODUCT('Blackhat D3-02','Blackhat D3-02','',(#8));",
        "#8 = PRODUCT_CONTEXT('',#2,'mechanical');",
        "#9 = PRODUCT_DEFINITION_CONTEXT('part definition',#2,'design');",
    ]
    frames = ",".join(f"#{11 + 4 * i}" for i in range(n + 1))
    lines.append(f"#10 = SHAPE_REPRESENTATION('',({frames}),#51);")
    for i in range(n + 1):
        a = 11 + 4 * i
        lines.extend([
            f"#{a} = AXIS2_PLACEMENT_3D('',#{a+1},#{a+2},#{a+3});",
            f"#{a+1} = CARTESIAN_POINT('',(0.,0.,0.));",
            f"#{a+2} = DIRECTION('',(0.,0.,1.));",
            f"#{a+3} = DIRECTION('',(1.,0.,0.));",
        ])
    return "\n".join(lines) + """
#51 = ( GEOMETRIC_REPRESENTATION_CONTEXT(3)
GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#55)) GLOBAL_UNIT_ASSIGNED_CONTEXT(
(#52,#53,#54)) REPRESENTATION_CONTEXT('Context #1',
'3D Context with UNIT and UNCERTAINTY') );
#52 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );
#53 = ( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) );
#54 = ( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() );
#55 = UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(2.E-04),#52,
'distance_accuracy_value','confusion accuracy');
#56 = PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#7));"""


def child(i, label, data, offset):
    """Wrap the first shape definition of this OCCT export in an occurrence."""
    def number(match):
        if match[1] is None or match[1] == "2":
            return match.group()
        return f"#{int(match[1]) + offset}"

    if not all(item in data for item in (
        "#3 = SHAPE_DEFINITION_REPRESENTATION(#4,#10);",
        "#4 = PRODUCT_DEFINITION_SHAPE('','',#5);",
        "#11 = AXIS2_PLACEMENT_3D('',#12,#13,#14);",
        "#12 = CARTESIAN_POINT('',(0.,0.,0.));",
        "#13 = DIRECTION('',(0.,0.,1.));",
        "SI_UNIT(.MILLI.,.METRE.)",
    )):
        raise ValueError(f"Review changed AP214 frame or structure in {label}")
    data, count = re.subn(
        r"(?m)^#7 = PRODUCT\(.*\);$", f"#7 = PRODUCT('{label}','{label}','',(#8));", data
    )
    if count != 1:
        raise ValueError(f"Unexpected product name in {label}")
    q = 57 + 5 * i
    placement = f"""#{q} = CONTEXT_DEPENDENT_SHAPE_REPRESENTATION(#{q+1},#{q+3});
#{q+1} = ( REPRESENTATION_RELATIONSHIP('','',#{offset+10},#10)
REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION(#{q+2})
SHAPE_REPRESENTATION_RELATIONSHIP() );
#{q+2} = ITEM_DEFINED_TRANSFORMATION('','',#{offset+11},#{15+4*i});
#{q+3} = PRODUCT_DEFINITION_SHAPE('Placement','Placement of an item',#{q+4});
#{q+4} = NEXT_ASSEMBLY_USAGE_OCCURRENCE('BP{i+1}','{label}','',#5,#{offset+5},$);
"""
    return placement + TOKEN.sub(number, data.rstrip())


def build(path):
    out = [root(len(COHORT))]
    offset = 100
    prefix = None
    solids = 0
    for i, (model, label) in enumerate(COHORT):
        file = HERE / model
        if file.resolve() == path.resolve():
            raise ValueError("Choose an output distinct from all source files")
        raw = file.read_text()
        head, data = raw.split("\n#3 = ", 1)
        if "AUTOMOTIVE_DESIGN" not in head or "automotive_design" not in head:
            raise ValueError(f"Expected AP214 in {file}")
        if file == PCB:
            prefix = re.sub(
                r"FILE_NAME\(.*?\);", "FILE_NAME('Blackhat-D3-02.step','" +
                re.search(r"FILE_NAME\('[^']*','([^']+)'", head)[1] +
                "',('Blackpants'),(''),'Open CASCADE','Blackhat fit','');", head, flags=re.S
            ).replace("KiCad electronic assembly", "Blackhat D3-02 fit study")
        data = "#3 = " + data.split("ENDSEC;", 1)[0]
        part = child(i, label, data, offset)
        offset = max(map(int, re.findall(r"(?m)^#(\d+) = ", part)))
        out.append(part)
        count = part.count("MANIFOLD_SOLID_BREP(")
        solids += count
        print(f"{label} uses {count} BREP definitions")
    stream = prefix + "\n" + "\n".join(out) + "\nENDSEC;\nEND-ISO-10303-21;\n"
    ids = re.findall(r"(?m)^#(\d+) = ", stream)
    refs = {m[1] for m in TOKEN.finditer(stream) if m[1]}
    if len(set(ids)) != len(ids) or set(ids) != refs or not solids:
        raise ValueError("Invalid product hierarchy")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(stream)
    tmp.replace(path)
    print(f"Wrote {len(ids)} entities to {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=HERE / "Blackhat-D3-02.step")
    build(parser.parse_args().output)
