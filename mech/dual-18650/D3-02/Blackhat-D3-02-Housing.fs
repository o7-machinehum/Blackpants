FeatureScript 3149;
import(path : "onshape/std/common.fs", version : "3149.0");

/**
 * Blackhat D3-02 housings on the KiCad assembly datum.
 * Coordinates in the tables are X right, Y down and absolute Z, in mm.
 * The cover rests on the front seating plane. The rear extends down
 * from the rear seating plane. Test parts on inert mechanical gauges.
 */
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

// Select edges in the construction coordinates, independent of topology order.
function selectEdges(part is Query, points is array) returns Query
{
    const edges = qOwnedByBody(part, EntityType.EDGE);
    var chosen = [];
    for (var p in points)
        chosen = append(chosen, qContainsPoint(edges, atBoard(p[0], p[1], p[2])));
    return qUnion(chosen);
}

function blend(context is Context, id is Id, part is Query, r, points is array)
{
    const edges = selectEdges(part, points);
    if (size(evaluateQuery(context, edges)) != size(points))
        throw regenError("The requested dimensions change an edge used by a housing fillet.");
    opFillet(context, id, { "entities" : edges, "radius" : r * millimeter, "tangentPropagation" : false });
}

function taper(context is Context, id is Id, center, a, b, r1, r2) returns Query
{
    fCone(context, id, {
        "bottomCenter" : atBoard(center[0], center[1], a),
        "topCenter" : atBoard(center[0], center[1], b),
        "bottomRadius" : r1 * millimeter, "topRadius" : r2 * millimeter });
    return qCreatedBy(id, EntityType.BODY);
}

// A continuous side wall encloses the original board edge. Only the
// connector mouths cross the split. Coordinates use positive Y down.
const STEP_Y = 125.327278;
const OUTSIDE = [28.20,25.20,121.80,181.80];
const INSIDE = [29.65,26.65,120.35,180.35];
const RF_AXIS = 38.85;
const RF_HEIGHT = REAR - 6.40;

function throughSide(context is Context, id is Id, limits is array) returns Query
{
    const s = limits;
    const part = block(context, id + "tool", [s[0],s[2],s[1],s[3]], s[4], s[5], 0);
    if (s[6] > 0)
        opFillet(context, id + "blend", {
                "entities" : qParallelEdges(qOwnedByBody(part,EntityType.EDGE), vector(1,0,0)),
                "radius" : s[6] * millimeter });
    return part;
}

function reliefs(context is Context, id is Id, target is Query, tools is array)
{
    for (var i = 0; i < size(tools); i += 1)
    {
        const tool = throughSide(context, id + ("port" ~ i), tools[i]);
        carve(context, id + ("open" ~ i), target, [tool]);
    }
}

function smoothLoop(context is Context, id is Id, part is Query, radius, points)
{
    opFillet(context, id, { "entities" : selectEdges(part,points), "radius" : radius * millimeter,
                            "tangentPropagation" : true });
}

function steppedCase(context is Context, id is Id, depth, inside is boolean) returns Query
{
    const r = REAR;
    const area = inside ? INSIDE : OUTSIDE;
    const y = STEP_Y + (inside ? 1.8 : 0);
    const shallow = r - (inside ? 10 : 12);
    const base = r - depth + (inside ? 2 : 0);
    const radius = inside ? 2.85 : 4.30;
    const other = inside ? r + 1 : r;
    const body = block(context, id + "wall", area, shallow, other, radius);
    const bay = block(context, id + "bay", [area[0],y,area[2],area[3]], base, shallow+1, 0);
    blend(context, id + "corners", bay, radius, [[area[0],area[3],r-16], [area[2],area[3],r-16]]);
    joinBodies(context, id + "unite", [body,bay]);
    smoothLoop(context, id + "edges", body, inside ? 1.35 : 2.25,
        [[45,area[1],shallow], [45,y,shallow], [45,y,base], [area[0],y,r-18], [area[2],y,r-18]]);
    return body;
}

function insertPost(context is Context, id is Id, xy, depth) returns Query
{
    const r = REAR;
    const x = xy[0];
    const y = xy[1];
    const lo = r - ((y == 177) ? depth - 1.25 : 11.05);
    const a = (x < 70) ? 28.65 : x;
    const b = (x < 70) ? x : 121.35;
    const core = vertical(context, id + "boss", xy, lo, r, 3);
    var pieces = [core, block(context, id + "web", [a,y-3,b,y+3], lo, r, 0)];
    if (y != 108)
    {
        const c = (y == 30) ? 25.95 : y;
        const d = (y == 30) ? y : 181.05;
        pieces = append(pieces, block(context, id + "reinforce", [x-3,c,x+3,d], lo, r, 0));
        pieces = append(pieces, block(context, id + "end", [a,c,b,d], lo, r, 0));
    }
    joinBodies(context, id + "join", pieces);
    if (y != 108)
    {
        const trim = block(context, id + "limit", [29,26,121,181], lo - 1, r + 0.5, 3.50);
        opBoolean(context, id + "relieve", { "tools" : qUnion([core,trim]),
                  "operationType" : BooleanOperationType.INTERSECTION });
        return qUnion([core,trim,qCreatedBy(id + "relieve",EntityType.BODY)]);
    }
    return core;
}

function antenna(context is Context, id is Id, target is Query)
{
    const a = atBoard(26,RF_AXIS,RF_HEIGHT);
    const hole = rod(context, id + "hole", a, atBoard(31,RF_AXIS,RF_HEIGHT), 3.60);
    carve(context, id + "cut1", target, [hole]);
    const nut = rod(context, id + "nut", a, atBoard(28.84,RF_AXIS,RF_HEIGHT), 5.25);
    carve(context, id + "cut2", target, [nut]);
}


// H6 and H7 carry a round pin and a second pin relieved along X.
// H1 and H2 remain accessible for the screen jig before closing.
function pilotPeg(context is Context, id is Id, xy, relieved is boolean) returns Query
{
    const r = REAR;
    const shank = vertical(context, id + "body", xy, r-0.10, r+0.80, 1.15);
    const tip = taper(context, id + "lead", xy, r+0.80, r+1, 1.15, 0.95);
    joinBodies(context, id + "unite", [shank,tip]);
    if (relieved)
    {
        const x = xy[0];
        const y = xy[1];
        const stop = block(context, id + "bar", [x-2,y-0.75,x+2,y+0.75], r-1, r+2, 0);
        opBoolean(context, id + "relief", { "tools" : qUnion([shank,stop]),
            "operationType" : BooleanOperationType.INTERSECTION });
        return qUnion([shank,stop,qCreatedBy(id + "relief",EntityType.BODY)]);
    }
    return shank;
}

function rearCover(context is Context, id is Id, depth, insert)
{
    const r = REAR;
    const cup = steppedCase(context, id + "outside", depth, false);
    const pocket = steppedCase(context, id + "inside", depth, true);
    carve(context, id + "hollow", cup, [pocket]);
    var bosses = [cup];
    for (var i = 0; i < size(FASTENERS); i += 1)
        bosses = append(bosses, insertPost(context, id + ("post" ~ i), FASTENERS[i], depth));
    joinBodies(context, id + "standoffs", bosses);
    var seats = [cup];
    for (var i = 0; i < size(MOUNTS); i += 1)
        seats = append(seats, vertical(context, id + ("annulus" ~ i), MOUNTS[i], r - 8.85, r, 4.40));
    const pin = pilotPeg(context, id + "pin", FASTENERS[4], false);
    const key = pilotPeg(context, id + "key", FASTENERS[5], true);
    joinBodies(context, id + "endplates", append(append(seats,pin),key));
    // M2 x 4 x 2.8 heat-set inserts fitted separately, flat blind bores.
    var tools = [];
    for (var i = 0; i < size(MOUNTS); i += 1)
        tools = append(tools, vertical(context, id + ("bore" ~ i), MOUNTS[i], r - 5.50, 1, insert / 2));
    carve(context, id + "boreHoles", cup, tools);
    const fork = block(context, id + "gate", [26,RF_AXIS-3.60,31,RF_AXIS+3.60], RF_HEIGHT, 2, 0);
    carve(context, id + "cutGate", cup, [fork]);
    antenna(context, id + "socket", cup);
    // USB-C, microSD, and power switch.
    reliefs(context, id + "access", cup, [
        [26,30,53.10,67.06,-5.64,3,1.8], [119,124,72.10,87.25,-2.55,2,0.45],
        [120.95,124,71.25,88.10,-4.08,2,1.35], [119.75,124,63.31,69.41,-1.52,2,0.45]]);
    const finger = vertical(context, id + "thumb", [129,66.359611], -2.15, 3, 8.70);
    carve(context, id + "switch", cup, [finger]);
    // Stepped USB-A pockets preserve both registration posts.
    reliefs(context, id + "host", cup, [
        [26.5,36,91.30,105.30,-7.54064,2,0.30], [26.5,30.82,90.51,106.09,-8.25,2,0.50],
        [26.50,29.35,89.55,107.05,-8.87,2,1.45], [114,123.5,91.30,105.30,-7.54064,2,0.30],
        [119.18,123.5,90.51,106.09,-8.25,2,0.50], [120.65,123.5,89.55,107.05,-8.87,2,1.45]]);
    finish(context, cup, "Full back D3-02", [0.21,0.24,0.28]);
}


// The front skirt wraps the PCB. A tongue splits the SMA opening so
// neither half has to slide sideways over the populated carrier.
function edgeSkirt(context is Context, id is Id, cover is Query)
{
    const f = FRONT;
    const rim = block(context, id + "wrap", OUTSIDE, REAR + 0.20, f + 2.80, 4.30);
    smoothLoop(context, id + "round", rim, 0.67, [[75,25.20,f+2.80]]);
    const plate = block(context, id + "pcb", INSIDE, -1, f + 0.23, 2.85);
    carve(context, id + "pocket", rim, [plate]);
    const centre = block(context, id + "core", [30.20,27.20,119.8,179.8], -0.1, 5, 2.30);
    carve(context, id + "hollow", rim, [centre]);
    const tongue = block(context, id + "lip", [28.2,RF_AXIS-3.36,29.65,RF_AXIS+3.36], RF_HEIGHT+0.24, 2, 0);
    joinBodies(context, id + "add", [rim,tongue]);
    antenna(context, id + "socket", rim);
    reliefs(context, id + "ports", rim, [
        [26,30.5,53.10,67.06,-6,2.01,1.80], [119,124,63.31,69.41,-1,2.63,0.45]]);
    const finger = vertical(context, id + "thumb", [129,66.359611], -3, 3.12, 8.70);
    carve(context, id + "switch", rim, [finger]);
    const shelf = block(context, id + "shelf", [36,26.65,114,30], -1, f+1.80, 0);
    const deep = block(context, id + "depth", [42,26.65,108,30], -1, f+2.55, 0);
    carve(context, id + "memory", rim, [shelf,deep]);
    joinBodies(context, id + "close", [cover,rim]);
}

function prism(context is Context, id is Id, frame is Plane, corners is array, travel is Vector) returns Query
{
    const profile = newSketchOnPlane(context, id + "profile", { "sketchPlane" : frame });
    for (var i = 0; i < size(corners); i += 1)
    {
        const p = corners[i];
        const q = corners[(i + 1) % size(corners)];
        const a = vector(p[0], p[1]) * millimeter;
        const b = vector(q[0], q[1]) * millimeter;
        if (size(p) == 4)
            skArc(profile, "arc" ~ i, { "start" : a, "mid" : vector(p[2], p[3]) * millimeter, "end" : b });
        else
            skLineSegment(profile, "segment" ~ i, { "start" : a, "end" : b });
    }
    skSolve(profile);
    opExtrude(context, id + "sweep", {
        "entities" : qSketchRegion(id + "profile"), "direction" : normalize(travel),
        "endBound" : BoundingType.BLIND, "endDepth" : norm(travel) });
    opDeleteBodies(context, id + "clean", { "entities" : qCreatedBy(id + "profile", EntityType.BODY) });
    return qCreatedBy(id + "sweep", EntityType.BODY);
}

function alongX(context is Context, id is Id, corners is array) returns Query
{
    const frame = plane(vector(25,0,0) * millimeter, vector(1,0,0), vector(0,1,0));
    return prism(context, id, frame, corners, vector(100,0,0) * millimeter);
}

// Nominal measured offset between keyboard tool and display datums.
const DY = 0.000022;

function frontStock(context is Context, id is Id, top) returns Query
{
    const f = FRONT;
    const blank = block(context, id + "base", [30,27,120,180], f, f + 2.80, 2.5);
    const high = block(context, id + "high", [30,27,120,111], f, f + 4.30, 0);
    blend(context, id + "round", high, 2.5, [[30,27,f+2], [120,27,f+2]]);
    const web = block(context, id + "crown", [30.215,27.215,119.785,112.10], f + 2.99, top, 0);
    blend(context, id + "rim", web, 2.285, [[30.215,27.215,top-1], [119.785,27.215,top-1]]);
    const clip = alongX(context, id + "clip", [
        [-110.90,top], [-112.10,f+4.30], [-114,f+4.30], [-114,top+2], [-110.90,top+2]]);
    carve(context, id + "slope", web, [clip]);
    const m = 2.285 / sqrt(2);
    blend(context, id + "roundover", web, 0.21, [
        [75,27.215,top], [75,110.9,top], [30.215,52,top], [119.785,52,top],
        [32.5-m,29.5-m,top], [117.5+m,29.5-m,top]]);
    // Shallow crown over the key field and two tangent 1 mm arcs at its upper end.
    const yz = plane(vector(30,0,0) * millimeter, vector(1,0,0), vector(0,1,0));
    const width = vector(90,0,0) * millimeter;
    const raised = prism(context, id + "deck", yz, [
        [-113.04-DY,f+2.80], [-113.69-DY,f+3], [-167.85-DY,f+3], [-168.50-DY,f+2.80]], width);
    const u = acos(0.25) / 2;
    const d = sqrt(1 - 0.25^2);
    const y = 111 + 2 * d;
    const rib = prism(context, id + "bead", yz, [
        [-111,f+4.3,-111-sin(u),f+3.3+cos(u)],
        [-111-d,f+3.55,-y+sin(u),f+3.8-cos(u)], [-y,f+2.8], [-111,f+2.8]], width);
    const profile = block(context, id + "bridge", [37.90,101,112.10,113.61+DY], f+1.73, f+2.73, 3.25);
    const face = qContainsPoint(qOwnedByBody(profile, EntityType.FACE), atBoard(75,109,f+2.73));
    const axis = vector(0, 1.45 / 4.07, 1);
    opExtrude(context, id + "ledge", { "entities" : face, "direction" : normalize(axis),
        "endBound" : BoundingType.BLIND, "endDepth" : 1.57 * norm(axis) * millimeter });
    const ledge = qCreatedBy(id + "ledge", EntityType.BODY);
    opDeleteBodies(context, id + "clear", { "entities" : profile });
    joinBodies(context, id + "join", [blank, high, raised, rib, ledge, web]);
    return blank;
}

function lowerRelief(context is Context, id is Id) returns Query
{
    const points = [[42.9,166.15], [93.25,166.15], [93.25,174.65], [79.75,174.65],
        [79.75,178.35], [70.25,178.35], [70.25,174.65], [61.25,174.65],
        [60.45,173.85], [50.24,173.85], [49.44,174.65], [42.9,174.65]];
    var path = [];
    for (var p in points)
        path = append(path, [p[0], -p[1]-DY]);
    const face = plane(vector(0,0,0) * millimeter, vector(0,0,1), vector(1,0,0));
    const tool = prism(context, id + "cutout", face, path, vector(0,0,FRONT+1.8) * millimeter);
    opFillet(context, id + "round", {
        "entities" : qParallelEdges(qOwnedByBody(tool, EntityType.EDGE), vector(0,0,1)),
        "radius" : 0.80 * millimeter });
    return tool;
}

function frontRecesses(context is Context, id is Id, cover is Query)
{
    const f = FRONT;
    const inner = block(context, id + "rim", [36,25,114,113.67+DY], 0, f+1.8, 0);
    const rf = block(context, id + "radio", [31,33.5+DY,38,54.65+DY], 0, f+1.8, 0);
    joinBodies(context, id + "merge", [inner,rf]);
    blend(context, id + "nose", inner, 1, [[36,33.5+DY,2]]);
    blend(context, id + "tail", inner, 0.85, [[31,54.65+DY,2]]);
    var tools = [inner];
    const cavities = [
        [31,33.7+DY,38,43.65+DY,2.77,0.8], [42,26,108,35,2.55,0],
        [114,63.10+DY,121,69.62+DY,1.05,0],
        [41.62,105,108.38,110.90+DY,2.99,0.43], [50.50,106,94,112.05+DY,2.99,0.48],
        [31.33,112.20+DY,118.67,165.15+DY,0.85,0],
        [31.88,113.67+DY,118.12,164.12+DY,2,0]];
    for (var i = 0; i < size(cavities); i += 1)
    {
        const t = cavities[i];
        tools = append(tools, block(context, id + ("void" ~ i), t, 0, f + t[4], t[5]));
    }
    const tongues = [44.0562,58.065,86.065,99.915];
    for (var j = 0; j < 4; j += 1)
    {
        const x = tongues[j];
        tools = append(tools, block(context, id + ("tongue" ~ j), [x,162,x+6,166.90+DY], 0, f+2, 0.75));
    }
    tools = append(tools, lowerRelief(context, id + "service"));
    tools = append(tools, vertical(context, id + "post", [39.175,171.7+DY], 0, f+0.58, 1.44));
    tools = append(tools, vertical(context, id + "p1", [53,176.4+DY], 0, f+1.28, 1.87));
    tools = append(tools, vertical(context, id + "p2", [57.6,176.4+DY], 0, f+1.28, 1.87));
    carve(context, id + "recesses", cover, tools);
}


// Reuse a single rounded punch for each key width. Space uses five pitches.
function keyRow(context is Context, id is Id, width, positions) returns Query
{
    const first = positions[0];
    const x = first[0];
    const y = first[1];
    const punch = block(context, id + "punch", [x,y,x+width,y+7], 0, FRONT+4, 1.95);
    if (size(positions) == 1)
        return punch;
    var copies = [];
    var names = [];
    for (var i = 1; i < size(positions); i += 1)
    {
        const p = positions[i];
        copies = append(copies, transform(atBoard(p[0]-x,p[1]-y,0)));
        names = append(names, "key" ~ i);
    }
    opPattern(context, id + "keys", { "entities" : punch, "transforms" : copies, "instanceNames" : names });
    return qUnion([punch, qCreatedBy(id + "keys", EntityType.BODY)]);
}

function keys(context is Context, id is Id, cover is Query)
{
    var wide = [];
    for (var i = 0; i < 4; i += 1)
    {
        wide = append(wide, [32.599984 + 9.675*i, 115.187]);
        wide = append(wide, [79.700018 + 9.675*i, 115.187]);
    }
    var rows = [];
    for (var j = 0; j < 5; j += 1)
        for (var k = 0; k < 13; k += 1)
            if (j != 4 || k < 4 || k > 8)
                rows = append(rows, [32.599984 + k*6.60, 123.687 + j*7.90]);
    const tools = [keyRow(context,id + "upper",8.675,wide),
                   keyRow(context,id + "lower",5.60,rows),
                   keyRow(context,id + "bar",32,[[58.999984,155.287]])];
    if (size(evaluateQuery(context,qUnion(tools))) != 69)
        throw regenError("The KeebDeck requires all 69 openings.");
    carve(context, id + "openings", cover, tools);
}

function bevelEdges(context is Context, id is Id, edges is Query, extent)
{
    opChamfer(context, id, { "entities" : edges, "chamferType" : ChamferType.EQUAL_OFFSETS,
                          "width" : extent * millimeter, "tangentPropagation" : false });
}

function countersink(context is Context, id is Id, xy, top, radius, depth) returns Query
{
    const drill = vertical(context, id + "pilot", xy, -1, top - depth, radius);
    const cone = taper(context, id + "taper", xy, top - depth, top + 0.2, radius, radius + depth + 0.2);
    joinBodies(context, id + "unite", [drill,cone]);
    return drill;
}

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

function seats(context is Context, id is Id, bottom, glass, lip, shift)
{
    var stripBodies = [];
    for (var i = 0; i < size(LANDS); i += 1)
    {
        const pad = block(context, id + ("pad" ~ i), LANDS[i], FRONT, bottom, 0);
        stripBodies = append(stripBodies, pad);
        finish(context, pad, "LCD support " ~ (i + 1), [0.11,0.66,0.62]);
    }
    for (var i = 0; i < size(SEALS); i += 1)
    {
        const r = SEALS[i];
        const strip = block(context, id + ("seal" ~ i), [r[0]+shift,r[1],r[2]+shift,r[3]], glass, lip, 0);
        stripBodies = append(stripBodies, strip);
        finish(context, strip, "Face seal " ~ (i + 1), [0.28,0.32,0.43]);
    }
    opCreateCompositePart(context, id + "stack", { "bodies" : qUnion(stripBodies), "closed" : true });
    setProperty(context, { "entities" : qCreatedBy(id + "stack", EntityType.BODY),
                           "propertyType" : PropertyType.NAME, "value" : "LCD supports and seals" });
}

function frontCover(context is Context, id is Id, lip, margin, inset)
{
    const top = lip + 1.4;
    const cover = frontStock(context, id + "shell", top);
    frontRecesses(context, id + "hollows", cover);
    const well = block(context, id + "well", [37.085,33.585,117.065,109.415], 0, lip, 0.60);
    const cable = block(context, id + "tail", [114.445,62.82,119.025,80.18], 0, lip, 1.00);
    carve(context, id + "inset", cover, [well,cable]);
    // The active image is centred at X 75.00. The driver strip extends on the right.
    const centre = 37.585 + inset + 71.93 / 2;
    const side = 71.93 / 2 + margin;
    const x = centre - side;
    const y = 71.5 - side;
    const a = centre + side;
    const b = 71.5 + side;
    const aperture = block(context, id + "aperture", [x,y,a,b], 0, top + 1, 0.58);
    carve(context, id + "through", cover, [aperture]);
    const d = 0.58 * (1 - 1 / sqrt(2));
    const edge = selectEdges(cover, [[x,71,top], [a,71,top], [72,y,top], [72,b,top],
        [x+d,y+d,top], [a-d,y+d,top], [a-d,b-d,top], [x+d,b-d,top]]);
    bevelEdges(context, id + "opticalBevel", edge, 0.63);
    keys(context, id + "keyboard", cover);
    edgeSkirt(context, id + "edge", cover);
    for (var i = 0; i < size(MOUNTS); i += 1)
    {
        const c = MOUNTS[i];
        const z = (c[1] > 100) ? FRONT + 2.8 : top;
        const cs = countersink(context, id + ("mount" ~ i), c, z, 1.20, 0.85);
        carve(context, id + ("drill" ~ i), cover, [cs]);
    }
    finish(context, cover, "Frontpanel D3-02, W395HDC001-A", [0.91,0.57,0.09]);
}


// Remove this tool vertically before fitting the front cover.
// One round pin sets XY. The second, X-relieved pin sets rotation without
// forcing the full pitch tolerance of both mounting holes onto the PCB.
function fixture(context is Context, id is Id, clearance, diameter)
{
    const f = FRONT;
    const lo = f + 2.95;
    const hi = f + 6.45;
    const rim = block(context, id + "frame", [30.2,27.2,122.2,111.95], lo, hi, 2.2);
    const tray = block(context, id + "pocket", [37.585-clearance,34.085-clearance,
                         116.565+clearance,108.915+clearance], lo-1, hi+1, 0.45);
    carve(context, id + "clear", rim, [tray]);
    const faces = qOwnedByBody(rim, EntityType.FACE);
    const flat = qUnion([qContainsPoint(faces, atBoard(75,30,lo)), qContainsPoint(faces, atBoard(75,30,hi))]);
    bevelEdges(context, id + "leadIn", qAdjacent(flat, AdjacencyType.EDGE, EntityType.EDGE), 0.30);
    const slot = block(context, id + "fold", [115.875,58.8,119.40,83.1], lo-1, hi+1, 1);
    carve(context, id + "bend", rim, [slot]);
    var pieces = [rim];
    for (var j in [0,1,4])
    {
        const c = FASTENERS[j];
        pieces = append(pieces, vertical(context, id + ("foot" ~ j), c, f, lo + 0.53, 2.1));
        if (j == 0 || j == 1)
        {
            const radius = diameter / 2;
            const pin = vertical(context, id + ("pin" ~ j), c, f-1.07, f+0.12, radius);
            const tip = taper(context, id + ("nose" ~ j), c, f-1.26, f-1.07, radius-0.19, radius);
            joinBodies(context, id + ("form" ~ j), [pin,tip]);
            var peg = pin;
            if (j == 1)
            {
                const x = c[0];
                const y = c[1];
                const bar = block(context, id + "bar", [x-2,y-0.78,x+2,y+0.78], 0, hi, 0);
                opBoolean(context, id + "relief", { "tools" : qUnion([pin,bar]),
                    "operationType" : BooleanOperationType.INTERSECTION });
                peg = qUnion([pin,bar,qCreatedBy(id + "relief", EntityType.BODY)]);
            }
            pieces = append(pieces, peg);
        }
    }
    joinBodies(context, id + "finish", pieces);
    finish(context, rim, "Screen locator for W395HDC001-A", [0.02,0.64,0.56]);
}


export enum D302Part
{
    annotation { "Name" : "Front and rear covers" }
    PAIR,
    annotation { "Name" : "Display and keyboard cover" }
    FACE,
    annotation { "Name" : "Full rear cover with twin bays" }
    BACK,
    annotation { "Name" : "Removable screen locator" }
    LOCATOR
}

const CLEARANCE = { (millimeter) : [0.05, 0.10, 0.15] } as LengthBoundSpec;
const PIN_DIAMETER = { (millimeter) : [2.45, 2.60, 2.65] } as LengthBoundSpec;
const HEIGHT = { (millimeter) : [2.8, 3.15, 3.6] } as LengthBoundSpec;
const SEAL = { (millimeter) : [0.15, 0.35, 0.6] } as LengthBoundSpec;
// WHY2025 W395HDC001-A carrier geometry, rotated for a right-facing flex.
// Confirm the visible inset on a sample before releasing the bezel.
const IMAGE_INSET = { (millimeter) : [1.45, 1.45, 2.2] } as LengthBoundSpec;
const APERTURE = { (millimeter) : [0.25, 0.355, 0.50] } as LengthBoundSpec;
const DEPTH = { (millimeter) : [25.5, 25.5, 27.5] } as LengthBoundSpec;
const INSERT = { (millimeter) : [2.55, 2.60, 2.70] } as LengthBoundSpec;

annotation { "Feature Type Name" : "Blackhat D3-02 housing",
             "Feature Type Description" : "Create the wrapped front and full back or a separate locator at the PCB datum. Match the support height and seal thickness to the fit gauges." }
export const blackhatHousing = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
        annotation { "Name" : "Build" }
        definition.part is D302Part;
        if (definition.part == D302Part.LOCATOR)
        {
            annotation { "Name" : "Clearance per tray edge" }
            isLength(definition.play, CLEARANCE);
            annotation { "Name" : "Locating pin diameter" }
            isLength(definition.pin, PIN_DIAMETER);
        }
        if (definition.part == D302Part.PAIR || definition.part == D302Part.FACE)
        {
            annotation { "Name" : "Installed support height" }
            isLength(definition.support, HEIGHT);
            annotation { "Name" : "Compressed seal thickness" }
            isLength(definition.seal, SEAL);
            annotation { "Name" : "Left tray edge to active image" }
            isLength(definition.inset, IMAGE_INSET);
            annotation { "Name" : "Margin on each active edge" }
            isLength(definition.margin, APERTURE);
        }
        if (definition.part == D302Part.PAIR || definition.part == D302Part.BACK)
        {
            annotation { "Name" : "Total depth behind rear seat" }
            isLength(definition.depth, DEPTH);
            annotation { "Name" : "M2 pilot bore for 2.8 mm OD insert" }
            isLength(definition.pilotBore, INSERT);
        }
    }
    {
        if (definition.part == D302Part.LOCATOR)
            fixture(context, id + "fixture", definition.play / millimeter, definition.pin / millimeter);
        if (definition.part == D302Part.PAIR || definition.part == D302Part.FACE)
        {
            const lip = FRONT + 2.10 + (definition.support + definition.seal) / millimeter;
            frontCover(context, id + "front", lip, definition.margin / millimeter, definition.inset / millimeter);
        }
        if (definition.part == D302Part.PAIR || definition.part == D302Part.BACK)
            rearCover(context, id + "rear", definition.depth / millimeter, definition.pilotBore / millimeter);
        if (definition.part == D302Part.PAIR)
        {
            const bottom = FRONT + definition.support / millimeter;
            const glass = bottom + 2.10;
            seats(context, id + "displaySeats", bottom, glass, glass + definition.seal / millimeter,
                  definition.inset / millimeter - 1.45);
        }
    }, { "part" : D302Part.PAIR, "play" : 0.10 * millimeter, "pin" : 2.60 * millimeter,
         "support" : 3.15 * millimeter, "seal" : 0.35 * millimeter, "margin" : 0.355 * millimeter,
         "inset" : 1.45 * millimeter,
         "depth" : 25.5 * millimeter, "pilotBore" : 2.60 * millimeter });
