#!/usr/bin/env python3
"""Open San Andreas's interiors and furniture as server-side objects for an
open.mp (or SA-MP 0.3.7) server: nothing for players to install or download.

    tools/osa2omp.py OSA_DIR GAME_DIR OUT_DIR

OSA_DIR   the OSA folder of your Open San Andreas download (the one with
          OSA.txt, OSAScripts.ini, data/ and models/)
GAME_DIR  your GTA San Andreas folder (the game's map, for the far-away
          versions (LODs) of the buildings OSA rebuilds)
OUT_DIR   where the server's files go: filterscripts/osa.pwn

The filterscript, with the streamer plugin:
- places the objects OSA puts in the world (data/maps/OSA.ipl,
  osa_houses.ipl) that are the game's own models: furniture, fittings,
  interior pieces. OSA's own new models can only reach players as custom
  models (a download), so they are left out;
- makes OSA's changes to the game's own map that a server can make
  (OSAScripts.ini's [Map]): the doors, trees, lamps and other objects it
  moves out of its rooms (removed for each player where they stood, placed
  where OSA puts them), and the street buildings it rebuilds (removed for
  each player with their far-away versions, so the rooms behind them can be
  entered; OSA_REMOVE_BUILDINGS 0 keeps them).
Not made (players' games would need changing): OSA's rebuilt facades and
rooms (its own models), the entrance markers it removes, its mirrors, rain,
lighting and occluder changes, and its plugin's scripts.
"""
import math
import os
import struct
import sys


def sections(path):
    """{section name: [lines]} of a GTA text data file (IDE, IPL)."""
    out, sec = {}, None
    for raw in open(path, encoding='latin1'):
        line = raw.split('#')[0].strip()
        if not line:
            continue
        if sec is None:
            sec = line.lower()
            out.setdefault(sec, [])
        elif line.lower() == 'end':
            sec = None
        else:
            out[sec].append(line)
    return out


def fields(line):
    return [f.strip() for f in line.split(',')]


def ipl_rotation(qx, qy, qz, qw):
    """An IPL rotation as object angles (degrees).

    IPL quaternions hold the inverse rotation (the game turns objects by
    -2 acos w about the axis), so the object's own is (x, y, z, -w). Servers
    turn objects by the game's CMatrix::SetRotate(x, y, z), which is
    R = Rz(z) Rx(x) Ry(y); its terms give the angles back."""
    x, y, z, w = qx, qy, qz, -qw
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    r01 = 2 * (x * y - z * w)
    r11 = 1 - 2 * (x * x + z * z)
    r20 = 2 * (x * z - y * w)
    r21 = 2 * (y * z + x * w)
    r22 = 1 - 2 * (x * x + y * y)
    rx = math.asin(max(-1.0, min(1.0, r21)))
    ry = math.atan2(-r20, r22)
    rz = math.atan2(-r01, r11)
    return tuple(round(math.degrees(a), 4) + 0.0 for a in (rx, ry, rz))


# ---- the game's map: where its buildings stand, and their far-away versions

def img_entries(path):
    """[(name, offset, size)] of a version 2 IMG archive."""
    with open(path, 'rb') as f:
        head = f.read(8)
        if head[:4] != b'VER2':
            return []
        n = struct.unpack_from('<I', head, 4)[0]
        d = f.read(n * 32)
    out = []
    for i in range(n):
        off, ss, sa = struct.unpack_from('<IHH', d, i * 32)
        name = d[i * 32 + 8:i * 32 + 32].split(b'\0')[0].decode('latin1').lower()
        out.append((name, off * 2048, (ss or sa) * 2048))
    return out


def binary_ipl(data):
    """[(model, x, y, z, lod index)] of a streamed (binary) IPL."""
    if data[:4] != b'bnry':
        return []
    n = struct.unpack_from('<i', data, 4)[0]
    off = struct.unpack_from('<i', data, 28)[0]
    out = []
    for k in range(n):
        x, y, z, _, _, _, _, model, _, lod = struct.unpack_from('<7fiii', data, off + k * 40)
        out.append((model, x, y, z, lod))
    return out


class GameMap:
    """The game's building instances: streamed ones (gta3.img's *_streamN.ipl)
    and the area text IPLs holding their far-away versions."""

    def __init__(self, game):
        self.text = {}  # area (lower case, e.g. lae2) -> [(model, x, y, z)]
        for d, _, files in os.walk(os.path.join(game, 'data', 'maps')):
            for f in files:
                if f.lower().endswith('.ipl'):
                    insts = []
                    for line in sections(os.path.join(d, f)).get('inst', []):
                        p = fields(line)
                        insts.append((int(p[0]), float(p[3]), float(p[4]), float(p[5])))
                    self.text[f.lower()[:-4]] = insts
        self.streamed = []  # (area, model, x, y, z, lod index)
        img = os.path.join(game, 'models', 'gta3.img')
        if os.path.exists(img):
            with open(img, 'rb') as fh:
                for name, off, size in img_entries(img):
                    if name.endswith('.ipl') and '_stream' in name:
                        fh.seek(off)
                        area = name.split('_stream')[0]
                        for model, x, y, z, lod in binary_ipl(fh.read(size)):
                            self.streamed.append((area, model, x, y, z, lod))

    def lod_of(self, model, x, y, z):
        """(lod model, x, y, z) of the building model standing near (x, y, z)."""
        best = None
        for area, m, sx, sy, sz, lod in self.streamed:
            if m != model:
                continue
            d = (sx - x) ** 2 + (sy - y) ** 2 + (sz - z) ** 2
            if d < 25 and (best is None or d < best[0]):
                best = (d, area, lod)
        if not best or best[2] < 0:
            return None
        insts = self.text.get(best[1], [])
        return insts[best[2]] if best[2] < len(insts) else None


# ---- OSA

def osa_map_edits(ini):
    """OSAScripts.ini's [Map]: Swap (vanilla model, OSA model, x, y, z) and Move
    (model, x, y, z, to x, y, z, quaternion) lines."""
    swaps, moves, sec = [], [], None
    for raw in open(ini, encoding='latin1'):
        line = raw.split(';')[0].strip()
        if line.startswith('['):
            sec = line
            continue
        if sec != '[Map]' or '=' not in line:
            continue
        key, value = (s.strip() for s in line.split('=', 1))
        v = fields(value)
        if key == 'Swap' and len(v) >= 5:
            swaps.append((int(v[0]), int(v[1]), float(v[2]), float(v[3]), float(v[4])))
        elif key == 'Move' and len(v) >= 11:
            moves.append((int(v[0]), *(float(a) for a in v[1:11])))
    return swaps, moves


def main(osa, game, out):
    maps = os.path.join(osa, 'data', 'maps')
    osa_models = set()
    for sec in ('objs', 'tobj'):
        for line in sections(os.path.join(maps, 'OSA.ide')).get(sec, []):
            osa_models.add(int(fields(line)[0]))

    objects, left_out = [], 0
    for ipl in ('OSA.ipl', 'osa_houses.ipl'):
        path = os.path.join(maps, ipl)
        if not os.path.exists(path):
            continue
        for line in sections(path).get('inst', []):
            f = fields(line)
            model, interior = int(f[0]), int(f[2])
            if model in osa_models:
                left_out += 1
                continue
            x, y, z = (float(v) for v in f[3:6])
            objects.append((model, x, y, z, *ipl_rotation(*(float(v) for v in f[6:10])), interior))

    swaps, moves = osa_map_edits(os.path.join(osa, 'OSAScripts.ini'))
    gmap = GameMap(game)
    buildings = []  # (model, x, y, z, radius)
    for vanilla, _, x, y, z in swaps:
        buildings.append((vanilla, x, y, z, 15.0))
        lod = gmap.lod_of(vanilla, x, y, z)
        if lod:
            buildings.append((lod[0], lod[1], lod[2], lod[3], 15.0))
    moved_away, moved_to = [], []
    for model, x, y, z, nx, ny, nz, qx, qy, qz, qw in moves:
        moved_away.append((model, x, y, z, 0.5))
        if nz > z - 20:  # moved, not sunk under the ground
            moved_to.append((model, nx, ny, nz, *ipl_rotation(qx, qy, qz, qw), 0))

    path = os.path.join(out, 'filterscripts', 'osa.pwn')
    write_filterscript(path, objects + moved_to, moved_away, buildings)
    print(f'osa2omp: {len(objects)} objects of the game\'s own models ({left_out} of OSA\'s own left out), '
          f'{len(moved_away)} moved ({len(moved_to)} placed again), {len(swaps)} rebuilt buildings '
          f'({len(buildings)} removals with their far-away versions) -> {path}')


def write_filterscript(path, objects, moved_away, buildings):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    chunk = 400
    with open(path, 'w') as f:
        f.write(f'''// Open San Andreas (OSA Team, andre500;
// https://libertycity.net/files/gta-san-andreas/97979): its interiors and
// furniture as server-side objects. Nothing for players to install: the
// game's own models only. Made by tools/osa2omp.py.
//
// {len(objects)} objects placed (streamer plugin); for each player,
// {len(moved_away)} objects OSA moves out of its rooms removed where they
// stood, and (OSA_REMOVE_BUILDINGS) the {len(buildings)} models of the street
// buildings OSA rebuilds, so the rooms behind them can be entered.

#tryinclude <open.mp>
#if !defined _INC_open_mp
	#include <a_samp>
#endif
#include <streamer>

#if !defined OSA_REMOVE_BUILDINGS
	#define OSA_REMOVE_BUILDINGS 1
#endif

''')
        names = []
        for k in range(0, len(objects), chunk):
            fn = f'OSA_Place{k // chunk}'
            names.append(fn)
            f.write(f'static {fn}()\n{{\n')
            for (model, x, y, z, rx, ry, rz, interior) in objects[k:k + chunk]:
                inter = interior if interior else -1
                f.write(f'\tCreateDynamicObject({model}, {x:.4f}, {y:.4f}, {z:.4f}, {rx:.4f}, {ry:.4f}, {rz:.4f}, '
                        f'-1, {inter});\n')
            f.write('}\n\n')
        f.write('public OnFilterScriptInit()\n{\n')
        for fn in names:
            f.write(f'\t{fn}();\n')
        f.write(f'\tprint("  Open San Andreas: {len(objects)} objects placed.");\n\treturn 1;\n}}\n\n')
        f.write('public OnPlayerConnect(playerid)\n{\n')
        f.write('\t// The objects OSA moves out of its rooms, where they stood.\n')
        for (model, x, y, z, r) in moved_away:
            f.write(f'\tRemoveBuildingForPlayer(playerid, {model}, {x:.4f}, {y:.4f}, {z:.4f}, {r:.2f});\n')
        f.write('#if OSA_REMOVE_BUILDINGS\n')
        f.write('\t// The street buildings OSA rebuilds, and their far-away versions.\n')
        for (model, x, y, z, r) in buildings:
            f.write(f'\tRemoveBuildingForPlayer(playerid, {model}, {x:.4f}, {y:.4f}, {z:.4f}, {r:.2f});\n')
        f.write('#endif\n\treturn 1;\n}\n')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
