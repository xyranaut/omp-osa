#!/usr/bin/env python3
"""Open San Andreas's interiors and furniture for an open.mp server.

    tools/osa2omp.py OSA_DIR GAME_DIR OUT_DIR

OSA_DIR   the OSA folder of your Open San Andreas download (the one with
          OSA.txt, data/ and models/)
GAME_DIR  your GTA San Andreas folder (for the game's own texture
          dictionaries some OSA models use)
OUT_DIR   where the server's files go:
            models/osa/*.dff, *.txd   OSA's models, each with its collision
                                      embedded (open.mp custom models need it)
            models/artconfig.txt      AddSimpleModel lines for them
            filterscripts/osa.pwn     the filterscript placing every object
                                      (streamer plugin; open.mp, or SA-MP
                                      0.3.DL, with the custom models)
            filterscripts/osa_nodl.pwn  the same with the game's own models
                                      only: OSA's furniture and fittings,
                                      without its new rooms (SA-MP 0.3.7, or
                                      open.mp without custom models)

What it takes: the objects OSA places in the world, data/maps/OSA.ipl and
data/maps/osa_houses.ipl: rooms, furniture, fittings. The game's own models
among them (shelves, chairs, interior pieces) are placed as they are; OSA's
new models (data/maps/OSA.ide) become custom models, numbered -<OSA's id>.
Not taken: OSA's changes to the game's own buildings, its mirrors, rain and
lighting, and the scripts of its plugin (shops and missions run on the
server's own scripts in multiplayer).
"""
import math
import os
import re
import struct
import sys

COLLISION_PLUGIN = 0x0253F2FA
CLUMP, EXTENSION = 0x10, 0x03
BASE_MODEL = 1337  # shown where a player hasn't downloaded the custom model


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


def walk_files(root):
    found = {}
    for d, _, files in os.walk(root):
        for f in files:
            found.setdefault(f.lower(), os.path.join(d, f))
    return found


def img_entries(path):
    """{entry name (lower case): (offset, size) in bytes} of a version 2 IMG."""
    with open(path, 'rb') as f:
        head = f.read(8)
        if head[:4] != b'VER2':
            return {}
        n = struct.unpack_from('<I', head, 4)[0]
        d = f.read(n * 32)
    out = {}
    for i in range(n):
        off, ss, sa = struct.unpack_from('<IHH', d, i * 32)
        name = d[i * 32 + 8:i * 32 + 32].split(b'\0')[0].decode('latin1').lower()
        out[name] = (off * 2048, (ss or sa) * 2048)
    return out


def col_models(path):
    """{model name (lower case): its COL record} of a .col file."""
    d = open(path, 'rb').read()
    out, o = {}, 0
    while o + 8 <= len(d) and d[o:o + 3] == b'COL':
        size = struct.unpack_from('<I', d, o + 4)[0]
        name = d[o + 8:o + 30].split(b'\0')[0].decode('latin1').lower()
        out.setdefault(name, d[o:o + 8 + size])
        o += 8 + size
    return out


def embed_collision(dff, col):
    """The DFF with col as its clump's Collision Model plugin (what open.mp's
    custom models read their collision from)."""
    t, size, ver = struct.unpack_from('<III', dff, 0)
    if t != CLUMP:
        raise ValueError('not a clump')
    body = bytearray(dff[12:12 + size])
    # The clump's children; the extension is its last.
    o, ext = 0, None
    while o + 12 <= len(body):
        ct, cs, _ = struct.unpack_from('<III', body, o)
        if ct == EXTENSION:
            ext = o
        o += 12 + cs
    chunk = struct.pack('<III', COLLISION_PLUGIN, len(col), ver) + col
    if ext is None:
        body += struct.pack('<III', EXTENSION, len(chunk), ver) + chunk
    else:
        es = struct.unpack_from('<I', body, ext + 4)[0]
        # Drop a collision the model may carry already, then add this one.
        inner, io, kept = body[ext + 12:ext + 12 + es], 0, bytearray()
        while io + 12 <= len(inner):
            ct, cs, _ = struct.unpack_from('<III', inner, io)
            if ct != COLLISION_PLUGIN:
                kept += inner[io:io + 12 + cs]
            io += 12 + cs
        kept += chunk
        body[ext:ext + 12 + es] = struct.pack('<III', EXTENSION, len(kept), ver) + kept
    return struct.pack('<III', CLUMP, len(body), ver) + bytes(body) + dff[12 + size:]


def ipl_rotation(qx, qy, qz, qw):
    """An IPL instance's rotation as open.mp object angles (degrees).

    IPL quaternions hold the inverse rotation (the game turns objects by
    -2 acos w about the axis), so the object's own is (x, y, z, -w). open.mp
    turns objects by the game's CMatrix::SetRotate(x, y, z), which is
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


def main(osa, game, out):
    maps = os.path.join(osa, 'data', 'maps')
    ide = sections(os.path.join(maps, 'OSA.ide'))
    osa_files = walk_files(osa)
    game_imgs = {name: os.path.join(game, 'models', name) for name in ('gta3.img', 'gta_int.img')}
    game_entries = {k: img_entries(v) for k, v in game_imgs.items() if os.path.exists(v)}
    cols = {}
    for name, path in osa_files.items():
        if name.endswith('.col'):
            for m, rec in col_models(path).items():
                cols.setdefault(m, rec)

    def game_file(name):
        for img, entries in game_entries.items():
            if name in entries:
                off, size = entries[name]
                with open(game_imgs[img], 'rb') as f:
                    f.seek(off)
                    return f.read(size)
        return None

    models_dir = os.path.join(out, 'models', 'osa')
    os.makedirs(models_dir, exist_ok=True)
    custom = {}  # OSA id -> (name, txd, draw distance)
    art, missing = [], []
    for line in ide.get('objs', []) + ide.get('tobj', []):
        f = fields(line)
        oid, name, txd, dist = int(f[0]), f[1].lower(), f[2].lower(), float(f[3])
        dff = osa_files.get(name + '.dff')
        tex = osa_files.get(txd + '.txd')
        tex_data = open(tex, 'rb').read() if tex else game_file(txd + '.txd')
        col = cols.get(name)
        if not dff or tex_data is None:
            missing.append(f'{name} ({"no dff" if not dff else "no txd " + txd})')
            continue
        data = open(dff, 'rb').read()
        if col:
            data = embed_collision(data, col)
        else:
            missing.append(f'{name} (no collision: walked through)')
        open(os.path.join(models_dir, name + '.dff'), 'wb').write(data)
        tex_name = txd + '.txd'
        if not os.path.exists(os.path.join(models_dir, tex_name)):
            open(os.path.join(models_dir, tex_name), 'wb').write(tex_data)
        custom[oid] = (name, txd, dist)
        art.append(f'AddSimpleModel(-1, {BASE_MODEL}, {-oid}, "osa/{name}.dff", "osa/{tex_name}");')
    with open(os.path.join(out, 'models', 'artconfig.txt'), 'w') as f:
        f.write('// Open San Andreas (OSA Team, andre500): its new models, made by tools/osa2omp.py.\n')
        f.write('\n'.join(art) + '\n')

    objects = []
    for ipl in ('OSA.ipl', 'osa_houses.ipl'):
        path = os.path.join(maps, ipl)
        if not os.path.exists(path):
            continue
        for line in sections(path).get('inst', []):
            f = fields(line)
            oid, interior = int(f[0]), int(f[2])
            x, y, z = (float(v) for v in f[3:6])
            rot = ipl_rotation(*(float(v) for v in f[6:10]))
            model = -oid if oid in custom else oid
            dist = custom[oid][2] if oid in custom else 150.0
            objects.append((model, x, y, z, *rot, interior, max(dist, 100.0)))

    write_filterscript(os.path.join(out, 'filterscripts', 'osa.pwn'), objects, len(custom))
    vanilla = [o for o in objects if o[0] > 0]
    write_filterscript(os.path.join(out, 'filterscripts', 'osa_nodl.pwn'), vanilla, 0,
                       note='The game\'s own models only (no custom models: SA-MP 0.3.7 clients): OSA\'s '
                            'furniture and fittings, without its new rooms.')
    print(f'osa2omp: {len(custom)} custom models, {len(objects)} objects ({len(vanilla)} of the game\'s own '
          f'models, osa_nodl.pwn) -> {out}')
    for m in missing:
        print('osa2omp: note:', m)


def write_filterscript(path, objects, n_custom, note=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    chunk = 400
    with open(path, 'w') as f:
        f.write(f'''// Open San Andreas: its interiors and furniture in the world (OSA Team,
// andre500; https://libertycity.net/files/gta-san-andreas/97979). Made by
// tools/osa2omp.py: {len(objects)} objects{f", {n_custom} custom models (artconfig.txt, models/osa)" if n_custom else ""}.
// {note or "Needs the custom models (open.mp, or SA-MP 0.3.DL)."}
// Needs the streamer plugin (Incognito).

#tryinclude <open.mp>
#if !defined _INC_open_mp
	#include <a_samp>
#endif
#include <streamer>

''')
        names = []
        for k in range(0, len(objects), chunk):
            fn = f'OSA_Place{k // chunk}'
            names.append(fn)
            f.write(f'static {fn}()\n{{\n')
            for (model, x, y, z, rx, ry, rz, interior, dist) in objects[k:k + chunk]:
                inter = interior if interior else -1
                f.write(f'\tCreateDynamicObject({model}, {x:.4f}, {y:.4f}, {z:.4f}, {rx:.4f}, {ry:.4f}, {rz:.4f}, '
                        f'-1, {inter}, -1, {dist:.1f}, {dist:.1f});\n')
            f.write('}\n\n')
        f.write('public OnFilterScriptInit()\n{\n')
        for fn in names:
            f.write(f'\t{fn}();\n')
        f.write(f'\tprint("  Open San Andreas: {len(objects)} objects placed.");\n\treturn 1;\n}}\n')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
