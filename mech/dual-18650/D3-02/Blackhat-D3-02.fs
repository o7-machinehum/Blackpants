FeatureScript 3149;
import(path : "onshape/std/common.fs", version : "3149.0");

/**
 * Interchange gauges for Blackhat D3-02, aligned to the exported KiCad STEP.
 * All tuples below use KiCad X, Y and assembly Z in mm. The frame helper
 * changes the Y sign once. The three modes are alternatives on the same datum.
 * Nominal fit study. Check the supplier's actual flex, keymat and socket.
 */
export enum BlackhatGauge
{
    annotation { "Name" : "PCB, panel and socket envelopes" }
    STACK,
    annotation { "Name" : "Front pocket, aperture and bores" }
    CUTTERS,
    annotation { "Name" : "Pads and seals" }
    PADS
}

function atBoard(x, y, z) returns Vector
{
    return vector(x, -y, z) * millimeter;
}

function block(context is Context, id is Id, area is array, bottom, top, radius) returns Query
{
    fCuboid(context, id + "stock", {
        "corner1" : atBoard(area[0], area[3], bottom),
        "corner2" : atBoard(area[2], area[1], top)
    });
    const body = qCreatedBy(id + "stock", EntityType.BODY);
    if (radius > 0)
        opFillet(context, id + "rim", {
            "entities" : qParallelEdges(qOwnedByBody(body, EntityType.EDGE), vector(0, 0, 1)),
            "radius" : radius * millimeter
        });
    return body;
}

function rod(context is Context, id is Id, start is Vector, stop is Vector, r) returns Query
{
    fCylinder(context, id, { "bottomCenter" : start, "topCenter" : stop, "radius" : r * millimeter });
    return qCreatedBy(id, EntityType.BODY);
}

function vertical(context is Context, id is Id, xy is array, lo, hi, r) returns Query
{
    return rod(context, id, atBoard(xy[0], xy[1], lo), atBoard(xy[0], xy[1], hi), r);
}

function finish(context is Context, body is Query, name is string, rgb is array)
{
    setProperty(context, { "entities" : body, "propertyType" : PropertyType.NAME, "value" : name });
    setProperty(context, { "entities" : body, "propertyType" : PropertyType.APPEARANCE,
                          "value" : color(rgb[0], rgb[1], rgb[2]) });
}

function carve(context is Context, id is Id, part is Query, tools is array)
{
    opBoolean(context, id, { "targets" : part, "tools" : qUnion(tools),
                             "operationType" : BooleanOperationType.SUBTRACTION });
}

function joinBodies(context is Context, id is Id, bodies is array)
{
    opBoolean(context, id, { "tools" : qUnion(bodies), "operationType" : BooleanOperationType.UNION });
}

const FRONT = 1.58396;
const REAR = -0.09064;
const FASTENERS = [[33,30], [117,30], [33,177], [117,177], [33,108], [117,108]];
// Four M2 screws pass through the 2.70 mm plated holes H1, H2, H4 and H3.
// The lower axes sit 0.10 mm outward in each direction to clear BT1.
const MOUNTS = [[33,30], [117,30], [32.90,177.10], [117.10,177.10]];
const LANDS = [
        [39.300, 34.650, 44.500, 36.000],
        [54.000, 34.650, 66.200, 36.000],
        [85.650, 34.650, 92.950, 36.000],
        [38.175, 66.400, 39.525, 89.400],
        [114.525, 45.100, 115.875, 58.000],
        [114.525, 81.200, 115.875, 89.400],
        [41.575, 106.860, 63.575, 108.210],
        [88.075, 106.860, 112.575, 108.210]];
const SEALS = [
        [37.990, 35.300, 38.510, 107.700],
        [111.770, 35.300, 112.770, 107.700],
        [38.675, 34.500, 111.625, 35.020],
        [38.675, 107.980, 111.625, 108.500]];

function carrier(context is Context, id is Id)
{
    const board = block(context, id + "plate", [30,27,120,180], 0, 1.49332, 2.5);
    var bores = [];
    for (var i = 0; i < size(FASTENERS); i += 1)
        bores = append(bores, vertical(context, id + ("mount" ~ i), FASTENERS[i], -1, 3, 1.35));
    const notch = block(context, id + "notch", [118.6,64.439611,122,68.279611], -1, 3, 0.5);
    carve(context, id + "punch", board, append(bores, notch));
    finish(context, board, "Blackpants board datum and M2.5 holes", [0.11,0.35,0.29]);
}

function panel(context is Context, id is Id, base, shift)
{
    const tray = block(context, id + "tray", [37.585,34.085,116.565,108.915], base, base + 2.04, 0.45);
    finish(context, tray, "W395HDC001-A package envelope", [0.07,0.08,0.11]);
    const active = block(context, id + "active", [39.035+shift,35.535,110.965+shift,107.465], base + 2.04, base + 2.10, 0);
    finish(context, active, "W395 active image, 71.93 mm square", [0.18,0.45,0.55]);

    // A dry-fit gauge for the 15.50 wide tail with a folded return.
    const low = FRONT + 1.30;
    const high = base + 0.94;
    const mid = (low + high) / 2;
    const bend = (high - low) / 2;
    const a = atBoard(116.795, 79.25, mid);
    const b = atBoard(116.795, 63.75, mid);
    const fold = rod(context, id + "bend", a, b, bend + 0.06);
    const bore = rod(context, id + "bore", a, b, bend - 0.06);
    const half = block(context, id + "half", [105,62,116.795,81], low - 1, high + 1, 0);
    carve(context, id + "inside", fold, [bore]);
    carve(context, id + "outside", fold, [half]);
    const flat = block(context, id + "return", [93.975,63.75,116.795,79.25], low - 0.06, low + 0.06, 0);
    const driver = block(context, id + "link", [116.565,63.75,116.795,79.25], high - 0.06, high + 0.06, 0);
    const tip = block(context, id + "tip", [93.975,63.75,99.975,79.25], low - 0.24, low - 0.06, 0);
    joinBodies(context, id + "tail", [fold, flat, driver, tip]);
    finish(context, fold, "Fold and stiffener gauge", [0.91,0.57,0.22]);
    const socket = block(context, id + "socket", [91.455,61.20,96.655,81.80], FRONT, FRONT + 2, 0);
    const slot = block(context, id + "slot", [93.975,63.70,97,79.30], low - 0.24, low + 0.06, 0);
    carve(context, id + "entry", socket, [slot]);
    finish(context, socket, "J801 upper-contact envelope", [0.89,0.86,0.80]);
}

function seats(context is Context, id is Id, bottom, glass, lip, shift)
{
    for (var i = 0; i < size(LANDS); i += 1)
    {
        const pad = block(context, id + ("pad" ~ i), LANDS[i], FRONT, bottom, 0);
        finish(context, pad, "LCD support " ~ (i + 1), [0.11,0.66,0.62]);
    }
    for (var i = 0; i < size(SEALS); i += 1)
    {
        const r = SEALS[i];
        const strip = block(context, id + ("seal" ~ i), [r[0]+shift,r[1],r[2]+shift,r[3]], glass, lip, 0);
        finish(context, strip, "Face seal " ~ (i + 1), [0.28,0.32,0.43]);
    }
}

// Boolean tools for a front blank. Front tool ends at the straight
// aperture. Apply the 0.63 mm external chamfer and countersinks after cutting.
function pockets(context is Context, id is Id, lip, shift)
{
    const well = block(context, id + "well", [37.085,33.585,117.065,109.415], 0, lip, 0.60);
    const tail = block(context, id + "flex", [114.445,62.82,119.025,80.18], 0, lip, 1.00);
    const window = block(context, id + "view", [38.680+shift,35.18,111.320+shift,107.82], 0, lip + 4, 0.58);
    joinBodies(context, id + "punch", [well,tail,window]);
    finish(context, well, "Front pocket and viewing aperture", [0.97,0.53,0.15]);
    for (var i = 0; i < size(MOUNTS); i += 1)
    {
        const hole = vertical(context, id + ("mount" ~ i), MOUNTS[i], -1, lip + 4, 1.20);
        finish(context, hole, "S" ~ (i + 1) ~ " M2 clearance", [0.59,0.35,0.28]);
    }
}

function bayGauges(context is Context, id is Id, depth)
{
    const centers = [[74.995,163.700],[75.025,139.027278]];
    for (var i = 0; i < 2; i += 1)
    {
        const x = centers[i][0];
        const y = centers[i][1];
        const cyl = rod(context, id + ("bay" ~ i),
            atBoard(x - 32.65,y,REAR - depth), atBoard(x + 32.65,y,REAR - depth), 9.30);
        finish(context, cyl, "BT" ~ (i + 1) ~ " inert 18.6 x 65.3 gauge", [0.08,0.65,0.66]);
    }
}

const LAND_THICKNESS = { (millimeter) : [2.8, 3.15, 3.6] } as LengthBoundSpec;
// WHY2025 W395HDC001-A carrier geometry, rotated for a right-facing flex.
// Confirm the visible inset on a sample before releasing the bezel.
const IMAGE_INSET = { (millimeter) : [1.45, 1.45, 2.2] } as LengthBoundSpec;
const SEAL_THICKNESS = { (millimeter) : [0.15, 0.35, 0.70] } as LengthBoundSpec;
const BAY_DEPTH = { (millimeter) : [12.00, 12.80, 14.50] } as LengthBoundSpec;

annotation { "Feature Type Name" : "Blackhat D3-02 fit", "Feature Name Template" : "D3-02 #mode" }
export const blackhatFit = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
        annotation { "Name" : "Create", "Default" : BlackhatGauge.STACK }
        definition.mode is BlackhatGauge;
        annotation { "Name" : "Left tray edge to active image" }
        isLength(definition.inset, IMAGE_INSET);
        annotation { "Name" : "Rear support thickness" }
        isLength(definition.support, LAND_THICKNESS);
        if (definition.mode != BlackhatGauge.STACK)
        {
            annotation { "Name" : "Compressed seal thickness" }
            isLength(definition.seal, SEAL_THICKNESS);
        }
        if (definition.mode == BlackhatGauge.STACK)
        {
            annotation { "Name" : "Include SO-DIMM envelope", "Default" : true }
            definition.memory is boolean;
            annotation { "Name" : "Include inert cell gauges", "Default" : false }
            definition.cells is boolean;
            if (definition.cells)
            {
                annotation { "Name" : "Cylinder centre behind rear seat" }
                isLength(definition.depth, BAY_DEPTH);
            }
        }
    }
    {
        const base = FRONT + definition.support / millimeter;
        const shift = definition.inset / millimeter - 1.45;
        if (definition.mode == BlackhatGauge.STACK)
        {
            carrier(context, id + "pcb");
            panel(context, id + "lcd", base, shift);
            if (definition.memory)
            {
                const dimm = block(context, id + "module", [41.30,32.25,108.90,62.25], -5.04064, -1.74064, 0);
                finish(context, dimm, "SO-DIMM seated envelope", [0.20,0.44,0.33]);
            }
            if (definition.cells)
                bayGauges(context, id + "cylinders", definition.depth / millimeter);
        }
        else
        {
            const glass = base + 2.10;
            const lip = glass + definition.seal / millimeter;
            if (definition.mode == BlackhatGauge.CUTTERS)
                pockets(context, id + "tool", lip, shift);
            else
                seats(context, id + "support", base, glass, lip, shift);
        }
    }, { "mode" : BlackhatGauge.STACK, "support" : 3.15 * millimeter, "inset" : 1.45 * millimeter,
         "seal" : 0.35 * millimeter, "memory" : true, "cells" : false, "depth" : 12.8 * millimeter });
