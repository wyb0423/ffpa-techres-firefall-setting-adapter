#!/usr/bin/env python3
'''FFSC scene, icon and headquarters art pipeline (Python 3.9+).

Crops the 2560x1440 source PNGs in ffpa-art-src to the intended visible frame
(frame_ratio for ordinary events), resamples with an area filter and writes DXT5 DDS
files with a full mip chain. Crop boxes and window sizes live in
scripts/ffpa_art_crops.json. Event crops must contain the art-spec subject safe
box and keep the measured subject centre (subject_center_x, the column
detail-energy centroid of each source) within subject_center_tolerance of the
frame centre. Situation strips have a separate safe box above their title.
Journal banners use the whole 2216x400 source with the focal area on the right.
HQ buildings use
256px framed BGRA tiles with nine mips; badges use 150px cutouts with eight.
Accord principles use 210px cutouts with eight mips. Rebuilding icons requires Pillow 9.1+.

  python3 scripts/ffpa_png_to_dds.py --dry-run      # geometry report only
  python3 scripts/ffpa_png_to_dds.py                # rebuild all DDS files
  python3 scripts/ffpa_png_to_dds.py --verify       # check existing DDS headers
  python3 scripts/ffpa_png_to_dds.py --verify --preview DIR
'''
import argparse
from hashlib import sha256
import json
import math
import struct
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'scripts' / 'ffpa_art_crops.json'
PNG_MAGIC = bytes.fromhex('89504e470d0a1a0a')
DDSD_MIPMAPCOUNT = 0x20000
DDSD_LINEARSIZE = 0x80000
DDS_FLAGS = 0x1 | 0x2 | 0x4 | 0x1000 | DDSD_MIPMAPCOUNT | DDSD_LINEARSIZE
DDSCAPS_MIPMAP = 0x400000
DDS_CAPS = 0x8 | 0x1000 | DDSCAPS_MIPMAP
OPAQUE_ALPHA_BLOCK = bytes([255, 255, 0, 0, 0, 0, 0, 0])


def load_config(path=CONFIG):
    return json.loads(Path(path).read_text(encoding='utf-8'))


# ---------------------------------------------------------------- PNG I/O

def unfilter(filt, line, prev, bpp):
    n = len(line)
    if filt == 0:
        return
    if filt == 1:
        for i in range(bpp, n):
            line[i] = (line[i] + line[i - bpp]) & 255
    elif filt == 2:
        for i in range(n):
            line[i] = (line[i] + prev[i]) & 255
    elif filt == 3:
        for i in range(n):
            left = line[i - bpp] if i >= bpp else 0
            line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
    elif filt == 4:
        for i in range(n):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
            line[i] = (line[i] + pred) & 255
    else:
        raise ValueError('unsupported PNG filter %d' % filt)


def read_png(path):
    '''Return (width, height, rows) with rows as RGB bytearrays.'''
    data = Path(path).read_bytes()
    if data[:8] != PNG_MAGIC:
        raise ValueError('%s: not a PNG file' % path)
    pos, idat, width, height, channels = 8, [], 0, 0, 0
    while pos < len(data):
        length, = struct.unpack('>I', data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b'IHDR':
            width, height, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', body)
            if depth != 8 or interlace != 0 or ctype not in (2, 6):
                raise ValueError('%s: need 8-bit non-interlaced RGB/RGBA' % path)
            channels = 3 if ctype == 2 else 4
        elif kind == b'IDAT':
            idat.append(body)
        elif kind == b'IEND':
            break
    raw = zlib.decompress(b''.join(idat))
    stride = width * channels
    prev = bytearray(stride)
    rows = []
    p = 0
    for _ in range(height):
        filt = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        unfilter(filt, line, prev, channels)
        if channels == 4:
            rgb = bytearray(width * 3)
            rgb[0::3] = line[0::4]
            rgb[1::3] = line[1::4]
            rgb[2::3] = line[2::4]
            rows.append(rgb)
        else:
            rows.append(line)
        prev = line
    return width, height, rows


def write_png(path, width, height, rows):
    def chunk(kind, body):
        crc = zlib.crc32(kind + body) & 0xffffffff
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', crc)
    raw = b''.join(bytes(1) + bytes(r) for r in rows)
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    Path(path).write_bytes(PNG_MAGIC + chunk(b'IHDR', ihdr)
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------- resampling

def area_taps(n_src, n_dst):
    scale = n_src / n_dst
    table = []
    for i in range(n_dst):
        lo, hi = i * scale, (i + 1) * scale
        taps = []
        for j in range(int(math.floor(lo)), min(n_src, int(math.ceil(hi)))):
            weight = min(hi, j + 1) - max(lo, j)
            if weight > 1e-9:
                taps.append((j, weight / scale))
        table.append(taps)
    return table


def crop_resize(rows, box, dst_w, dst_h):
    x0, y0, cw, ch = box
    xtaps = [[(3 * (x0 + j), w) for j, w in taps] for taps in area_taps(cw, dst_w)]
    horiz = []
    for y in range(y0, y0 + ch):
        src = rows[y]
        out = []
        for taps in xtaps:
            r = g = b = 0.0
            for k, w in taps:
                r += src[k] * w
                g += src[k + 1] * w
                b += src[k + 2] * w
            out.extend((r, g, b))
        horiz.append(out)
    result = []
    for taps in area_taps(ch, dst_h):
        acc = None
        for j, w in taps:
            src = horiz[j]
            acc = [v * w for v in src] if acc is None else [a + v * w for a, v in zip(acc, src)]
        result.append(bytearray(min(255, max(0, int(v + 0.5))) for v in acc))
    return result


def half(rows, w, h):
    nw, nh = max(1, w // 2), max(1, h // 2)
    out = []
    for y in range(nh):
        r0, r1 = rows[min(2 * y, h - 1)], rows[min(2 * y + 1, h - 1)]
        line = bytearray(nw * 3)
        for x in range(nw):
            a, b, o = 3 * min(2 * x, w - 1), 3 * min(2 * x + 1, w - 1), 3 * x
            for c in range(3):
                line[o + c] = (r0[a + c] + r0[b + c] + r1[a + c] + r1[b + c] + 2) >> 2
        out.append(line)
    return out, nw, nh


# ---------------------------------------------------------------- DXT5

def to565(r, g, b):
    return (((r * 31 + 127) // 255) << 11) | (((g * 63 + 127) // 255) << 5) | ((b * 31 + 127) // 255)


def from565(c):
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return (r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)


def palette(c0, c1):
    p0, p1 = from565(c0), from565(c1)
    if c0 > c1:
        return [p0, p1, tuple((2 * a + b) // 3 for a, b in zip(p0, p1)),
                tuple((a + 2 * b) // 3 for a, b in zip(p0, p1))]
    return [p0, p1, tuple((a + b) // 2 for a, b in zip(p0, p1)), (0, 0, 0)]


def encode_color(px):
    '''Encode 16 RGB pixels as a 4-colour BC1 block (principal-axis endpoints).'''
    mr = sum(p[0] for p in px) / 16.0
    mg = sum(p[1] for p in px) / 16.0
    mb = sum(p[2] for p in px) / 16.0
    crr = cgg = cbb = crg = crb = cgb = 0.0
    for r, g, b in px:
        dr, dg, db = r - mr, g - mg, b - mb
        crr += dr * dr
        cgg += dg * dg
        cbb += db * db
        crg += dr * dg
        crb += dr * db
        cgb += dg * db
    if crr + cgg + cbb < 1e-6:
        c = to565(int(mr + 0.5), int(mg + 0.5), int(mb + 0.5))
        return struct.pack('<HHI', c, c, 0)
    if crr >= cgg and crr >= cbb:
        vx, vy, vz = crr, crg, crb
    elif cgg >= cbb:
        vx, vy, vz = crg, cgg, cgb
    else:
        vx, vy, vz = crb, cgb, cbb
    for _ in range(4):
        vx, vy, vz = (crr * vx + crg * vy + crb * vz, crg * vx + cgg * vy + cgb * vz,
                      crb * vx + cgb * vy + cbb * vz)
        m = max(abs(vx), abs(vy), abs(vz))
        if m < 1e-12:
            vx, vy, vz = 1.0, 1.0, 1.0
            break
        vx, vy, vz = vx / m, vy / m, vz / m
    proj = [(r - mr) * vx + (g - mg) * vy + (b - mb) * vz for r, g, b in px]
    tmin, tmax = min(proj), max(proj)
    inset = (tmax - tmin) / 32.0
    tmin, tmax = tmin + inset, tmax - inset

    def point(t):
        return tuple(min(255, max(0, int(m0 + v * t + 0.5)))
                     for m0, v in ((mr, vx), (mg, vy), (mb, vz)))
    hi, lo = point(tmax), point(tmin)
    c0, c1 = to565(*hi), to565(*lo)
    if c0 == c1:
        return struct.pack('<HHI', c0, c1, 0)
    if c0 < c1:
        c0, c1 = c1, c0
    pal = palette(c0, c1)
    bits = 0
    for i, (r, g, b) in enumerate(px):
        best, best_d = 0, 1 << 30
        for k, (pr, pg, pb) in enumerate(pal):
            d = (r - pr) * (r - pr) + (g - pg) * (g - pg) + (b - pb) * (b - pb)
            if d < best_d:
                best, best_d = k, d
        bits |= best << (2 * i)
    return struct.pack('<HHI', c0, c1, bits)


def encode_level(rows, w, h):
    out = bytearray()
    for by in range(0, h, 4):
        ys = [min(by + k, h - 1) for k in range(4)]
        for bx in range(0, w, 4):
            xs = [3 * min(bx + k, w - 1) for k in range(4)]
            px = [(rows[y][x], rows[y][x + 1], rows[y][x + 2]) for y in ys for x in xs]
            out += OPAQUE_ALPHA_BLOCK
            out += encode_color(px)
    return bytes(out)


def mip_dims(w, h):
    dims = [(w, h)]
    while w > 1 or h > 1:
        w, h = max(1, w // 2), max(1, h // 2)
        dims.append((w, h))
    return dims


def level_bytes(w, h):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16


def expected_dds_size(w, h):
    return 128 + sum(level_bytes(a, b) for a, b in mip_dims(w, h))


def dds_header(w, h, mips):
    head = struct.pack('<4s7I', b'DDS ', 124, DDS_FLAGS, h, w, level_bytes(w, h), 0, mips)
    head += bytes(44)
    head += struct.pack('<II4s5I', 32, 0x4, b'DXT5', 0, 0, 0, 0, 0)
    head += struct.pack('<5I', DDS_CAPS, 0, 0, 0, 0)
    assert len(head) == 128
    return head


def read_dds_header(data):
    if len(data) < 128 or data[:4] != b'DDS ':
        return None
    size, flags, height, width, linear, _depth, mips = struct.unpack('<7I', data[4:32])
    pf_size, pf_flags, fourcc = struct.unpack('<II4s', data[76:88])
    caps, = struct.unpack('<I', data[108:112])
    return {'header_size': size, 'flags': flags, 'width': width, 'height': height,
            'linear': linear, 'mips': mips, 'pf_size': pf_size, 'pf_flags': pf_flags,
            'fourcc': fourcc, 'caps': caps, 'length': len(data)}


def validate_dds(path, width, height):
    '''Return (errors, summary) for a DXT5 DDS expected at width x height with full mips.'''
    path = Path(path)
    if not path.is_file():
        return ['missing file'], 'missing'
    hdr = read_dds_header(path.read_bytes())
    if hdr is None:
        return ['not a DDS file'], 'invalid'
    want_mips = len(mip_dims(width, height))
    errors = []
    if hdr['header_size'] != 124 or hdr['pf_size'] != 32 or not hdr['pf_flags'] & 0x4:
        errors.append('malformed header or non-FourCC pixel format')
    if hdr['fourcc'] != b'DXT5':
        errors.append('fourcc %r, expected DXT5' % hdr['fourcc'])
    if (hdr['width'], hdr['height']) != (width, height):
        errors.append('size %dx%d, expected %dx%d' % (hdr['width'], hdr['height'], width, height))
    if hdr['mips'] != want_mips or not hdr['flags'] & DDSD_MIPMAPCOUNT or not hdr['caps'] & DDSCAPS_MIPMAP:
        errors.append('mip count %d, expected full chain %d' % (hdr['mips'], want_mips))
    if hdr['flags'] & DDSD_LINEARSIZE and hdr['linear'] != level_bytes(width, height):
        errors.append('linear size %d, expected %d' % (hdr['linear'], level_bytes(width, height)))
    if hdr['length'] != expected_dds_size(width, height):
        errors.append('file length %d, expected %d' % (hdr['length'], expected_dds_size(width, height)))
    summary = '%dx%d %s mips=%d bytes=%d' % (hdr['width'], hdr['height'],
                                            hdr['fourcc'].decode('latin-1'), hdr['mips'], hdr['length'])
    return errors, summary


def decode_level0(data, w, h):
    rows = [bytearray(w * 3) for _ in range(h)]
    off = 128
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            c0, c1, bits = struct.unpack('<HHI', data[off + 8:off + 16])
            off += 16
            pal = palette(c0, c1)
            for k in range(16):
                x, y = bx + k % 4, by + k // 4
                if x < w and y < h:
                    rows[y][3 * x:3 * x + 3] = bytes(pal[(bits >> (2 * k)) & 3])
    return rows


# ---------------------------------------------------------------- pipeline

def geometry(cfg, entry):
    name = entry['output']
    win = cfg['windows'].get(entry['window'])
    if win is None:
        return ['%s: unknown window %s' % (name, entry['window'])], []
    dw, dh = win['size']
    errors = []
    if entry['window'] != 'event_window' and 'frame_ratio' in entry:
        errors.append(f'{name}: only ordinary events use frame_ratio')
    if entry['window'] == 'journal_banner':
        stem = Path(entry['source']).stem
        name_part = stem.removeprefix('ffsc_banner_')
        if name_part == stem or name != f'gfx/interface/illustrations/journal/ffsc_je_group_illu_{name_part}.dds':
            errors.append(f'{name}: journal image name does not match {stem}')
        if (win['source_size'], win['size'], entry['crop']) != ([2216, 400], [1108, 200], [0, 0, 2216, 400]):
            errors.append(f'{name}: journal banner requires the full 2216x400 source at half scale')
        return errors, ['journal banner 2216x400 -> 1108x200']
    sw, sh = cfg['source_size']
    x0, y0, cw, ch = entry['crop']
    if cw <= 0 or ch <= 0:
        return [f'{name}: crop dimensions must be positive'], []
    sx0, sy0, sx1, sy1 = entry.get('strip_safe_box', cfg['subject_safe_box'])
    if not Path(name).stem.endswith(win['suffix']):
        errors.append('%s: name must end with %s for %s' % (name, win['suffix'], entry['window']))
    if entry['window'] == 'event_window':
        # The GUI stretches the entire DDS to the variable-height event window.
        # Match the source crop to that frame, while retaining 1700x1200 on disk.
        ratio = entry.get('frame_ratio')
        if not isinstance(ratio, (int, float)) or not 1.5 <= ratio <= 1.8:
            errors.append(f'{name}: expected an ordinary event frame_ratio in [1.5, 1.8]')
        elif ch != round(cw / ratio) or cw < dw or ch < dh:
            errors.append(f'{name}: crop {cw}x{ch} must fit {ratio}:1 without upscaling')
    elif cw * dh != ch * dw:
        errors.append('%s: crop %dx%d is not %d:%d' % (name, cw, ch, dw, dh))
    if x0 < 0 or y0 < 0 or x0 + cw > sw or y0 + ch > sh:
        errors.append('%s: crop exceeds %dx%d source' % (name, sw, sh))
    if x0 > sx0 or y0 > sy0 or x0 + cw < sx1 or y0 + ch < sy1:
        errors.append('%s: crop cuts the subject safe box' % name)
    if entry['window'] == 'situation_banner':
        # The bottom 40 of 188 GUI pixels are occupied by the title.
        if 'strip_safe_box' not in entry or (sy1 - y0) * 188 > ch * 148:
            errors.append('%s: missing safe box or subject behind the title' % name)
        if not (x0 <= sx0 < sx1 <= x0 + cw and y0 <= sy0 < sy1):
            errors.append('%s: invalid strip subject bounds' % name)
        return errors, ['strip %dx%d at %d,%d -> %dx%d above title' % (cw, ch, x0, y0, dw, dh)]
    if 'strip_safe_box' in entry:
        errors.append('%s: event must use the standard safe box' % name)
    right = (sx1 - x0) / cw
    centre_x = cfg.get('subject_center_x', {}).get(entry['source'])
    tol = cfg.get('subject_center_tolerance', 0.05)
    offset = None
    if centre_x is None:
        errors.append('%s: no subject_center_x recorded for %s' % (name, entry['source']))
    else:
        offset = (centre_x - x0) / cw - 0.5
        if abs(offset) > tol:
            errors.append('%s: subject centre at %.1f%% of width (frame centre 50%%, tolerance %.0f%%)'
                          % (name, (offset + 0.5) * 100, tol * 100))
    lines = ['crop x %d-%d y %d-%d (%dx%d) -> %dx%d, scale x %.4f y %.4f'
             % (x0, x0 + cw, y0, y0 + ch, cw, ch, dw, dh, dw / cw, dh / ch),
             'subject box x %.1f%%-%.1f%%, y %.1f%%-%.1f%% of frame'
             % ((sx0 - x0) / cw * 100, right * 100, (sy0 - y0) / ch * 100, (sy1 - y0) / ch * 100)]
    if 'panel_start' in win:
        edge = win['panel_start'] / dw
        lines.append('panel at %.1f%% of frame (source x=%.1f)' % (100 * edge, x0 + edge * cw))
        if centre_x is not None and centre_x >= x0 + edge * cw:
            errors.append('%s: subject centre behind panel' % name)
    if offset is not None:
        lines.append('subject centre x=%d at %.1f%% of frame (offset %+.1f%%, tolerance %.0f%%)'
                     % (centre_x, (offset + 0.5) * 100, offset * 100, tol * 100))
    return errors, lines


def build(cfg, entry, src_root):
    dw, dh = cfg['windows'][entry['window']]['size']
    sw, sh, rows = read_png(src_root / entry['source'])
    source_size = cfg['windows'][entry['window']].get('source_size', cfg['source_size'])
    if [sw, sh] != source_size:
        raise ValueError('%s: source is %dx%d' % (entry['source'], sw, sh))
    cur, w, h = crop_resize(rows, entry['crop'], dw, dh), dw, dh
    levels = []
    while True:
        levels.append(encode_level(cur, w, h))
        if w == 1 and h == 1:
            break
        cur, w, h = half(cur, w, h)
    return dds_header(dw, dh, len(levels)) + b''.join(levels)


def write_preview(cfg, entry, dds_path, out_dir):
    dw, dh = cfg['windows'][entry['window']]['size']
    rows = decode_level0(Path(dds_path).read_bytes(), dw, dh)
    x0, y0, cw, ch = entry['crop']
    if entry['window'] == 'event_window':
        # Show the texture stretched to its intended frame before adding guides.
        height = round(dw * ch / cw)
        rows = crop_resize(rows, (0, 0, dw, dh), dw, height)
        dh = height
    window = cfg['windows'][entry['window']]
    default_box = window.get('subject_safe_box', cfg['subject_safe_box'])
    sx0, sy0, sx1, sy1 = entry.get('strip_safe_box', default_box)
    mx = lambda x: int(round((x - x0) * dw / cw))
    my = lambda y: int(round((y - y0) * dh / ch))
    yellow, magenta = bytes((255, 220, 0)), bytes((255, 0, 255))
    guides = [(mx(sx0), yellow), (mx(sx1), yellow)]
    if entry['window'] == 'event_window':
        guides.append((dw // 2, magenta))
    if 'panel_start' in window:
        guides.append((window['panel_start'], magenta))
    if entry['window'] == 'situation_banner':
        for x in range(dw):
            if x % 8 < 4:
                rows[dh - 80][3*x:3*x+3] = magenta
    centre_x = cfg.get('subject_center_x', {}).get(entry['source'])
    if centre_x is not None and entry['window'] != 'situation_banner':
        guides.append((mx(centre_x), bytes((0, 220, 255))))
    for x, color in guides:
        for xx in (x, x + 1):
            if 0 <= xx < dw:
                for y in range(dh):
                    if (y // 8) % 2 == 0:
                        rows[y][3 * xx:3 * xx + 3] = color
    for y in (my(sy0), my(sy1)):
        for yy in (y, y + 1):
            if 0 <= yy < dh:
                for x in range(mx(sx0), min(dw, mx(sx1) + 1)):
                    if (x // 8) % 2 == 0:
                        rows[yy][3 * x:3 * x + 3] = yellow
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / (Path(dds_path).stem + '_preview.png')
    write_png(target, dw, dh, rows)
    print('  preview: %s' % target)


# Native slot: master edge, DDS edge and destination under gfx/interface/icons.
ICON_SLOTS = {'hq': (600, 256, 'ffsc_icons'), 'badge': (600, 150, 'ffsc_icons'),
              'principle': (1254, 210, 'principles_icons')}


def icon_header(width):
    return (struct.pack('<4s7I', b'DDS ', 124, 0x2100f, width, width, width * 4,
                        0, len(mip_dims(width, width)))
            + bytes(44)
            + struct.pack('<8I', 32, 0x41, 0, 32, 0xff0000, 0xff00, 0xff, 0xff000000)
            + struct.pack('<5I', DDS_CAPS, 0, 0, 0, 0))


def icon_alpha(alpha, width, *, slot):
    # The rounded frames in the 1.15.3 and Tech & Res references cover 94.0-94.8%.
    coverage = sum(value >= 128 for value in alpha) / len(alpha)
    if slot == 'hq':
        if not 0.93 <= coverage <= 0.96:
            raise ValueError('building solid area %.1f%% outside 93-96%%' % (100 * coverage))
        if max(alpha[i] for i in (0, width - 1, -width, -1)) >= 128:
            raise ValueError('building tile requires transparent corners')
        inset = width // 12
        for y in range(inset, width - inset):
            if min(alpha[y * width + inset:(y + 1) * width - inset]) < 250:
                raise ValueError('building scene must fill the frame')
    elif slot == 'principle':
        # Free silhouettes have no round mask. Keep the outermost pixels clear.
        if max(map(max, (alpha[:width], alpha[-width:], alpha[::width], alpha[width-1::width]))) > 5:
            raise ValueError('principle clipped at edge')
        if not 0.15 <= coverage <= 0.80 or sum(a >= 240 for a in alpha) < 0.85 * coverage * len(alpha):
            raise ValueError('missing opaque principle silhouette')
    else:
        # A narrow steel seal and a broad desk need different amounts of ink.
        # Measure their usable silhouette and clearance inside the journal frame.
        solid = [i for i, a in enumerate(alpha) if a >= 128]
        if not solid or max(alpha) < 250:
            raise ValueError('missing opaque icon subject')
        center = (width - 1) / 2
        left, right = width, 0
        for i in solid:
            y, x = divmod(i, width)
            if (x - center) ** 2 + (y - center) ** 2 > (0.46 * width) ** 2:
                raise ValueError('subject outside circular safe area')
            left, right = min(left, x), max(right, x)
        span = max(right - left, solid[-1] // width - solid[0] // width) + 1
        if span < 0.60 * width:
            raise ValueError('icon too small for the slot')
        if alpha.count(255) < len(solid) * 0.65:
            raise ValueError('insufficient opaque interior')
        if any(a > 5 and (i % width in (0, width - 1) or i // width in (0, width - 1))
               for i, a in enumerate(alpha)):
            raise ValueError('icon requires transparent edges')
    return 'solid %.1f%%' % (100 * coverage)


def build_icon(source, *, slot):
    from PIL import Image
    edge, width, _ = ICON_SLOTS[slot]
    with Image.open(source) as im:
        if im.format != 'PNG' or im.mode != 'RGBA' or im.size != (edge, edge):
            raise ValueError(f'expected {edge}x{edge} RGBA PNG')
        icon_alpha(im.getchannel('A').tobytes(), edge, slot=slot)
        # Filter premultiplied colours to keep transparent edges free of dark halos.
        master = im.convert('RGBa')
        data = bytearray(icon_header(width))
        for size in mip_dims(width, width):
            level = master.resize(size, Image.Resampling.LANCZOS).convert('RGBA')
            if slot == 'badge':
                level.putalpha(level.getchannel('A').point(lambda a: 255 if a >= 240 else a))
            data.extend(level.tobytes('raw', 'BGRA'))
        return bytes(data)


def verify_icon(data, *, slot):
    _, width, _ = ICON_SLOTS[slot]
    size = 128 + sum(w * h * 4 for w, h in mip_dims(width, width))
    header = icon_header(width)
    # NVTT stores its tool signature in the DDS reserved words (32:76).
    if len(data) != size or data[:32] != header[:32] or data[76:128] != header[76:]:
        raise ValueError('expected %dx%d BGRA DDS with complete mip chain' % (width, width))
    level_zero = data[128:128 + width * width * 4]
    return icon_alpha(level_zero[3::4], width, slot=slot)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build FFSC journal banners, event scenes, cutout icons and HQ tiles.')
    ap.add_argument('--config', default=str(CONFIG))
    ap.add_argument('--src-root', help='source PNG root (default: config source_root)')
    ap.add_argument('--only', action='append', default=[], help='output file stem to process')
    ap.add_argument('--dry-run', action='store_true', help='report crop geometry only')
    ap.add_argument('--verify', action='store_true', help='validate existing DDS instead of rebuilding')
    ap.add_argument('--preview', help='write PNG previews (DDS level 0 plus guide lines) here')
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    src_root = Path(args.src_root) if args.src_root else (ROOT / cfg['source_root']).resolve()
    entries = [e for e in cfg['outputs'] if not args.only or Path(e['output']).stem in args.only]
    icons = [(slot, name) for slot in ICON_SLOTS for name in cfg.get(slot + '_icons', [])
             if not args.only or name in args.only]
    if not entries and not icons:
        print('no matching outputs')
        return 1
    errors = []
    for slot, name in icons:
        _, width, folder = ICON_SLOTS[slot]
        out = ROOT / 'gfx/interface/icons' / folder / (name + '.dds')
        print('[%s %dpx] %s' % (slot, width, out.relative_to(ROOT)))
        if args.dry_run:
            continue
        try:
            source = src_root / 'icons' / (name + '.png')
            data = out.read_bytes() if args.verify else build_icon(source, slot=slot)
            print('  ' + verify_icon(data, slot=slot))
            if slot == 'principle':
                receipt = cfg['principle_icons'][name]
                if not args.verify and sha256(source.read_bytes()).hexdigest() != receipt['png_sha256']:
                    raise ValueError('unexpected principle master')
                if sha256(data).hexdigest() != receipt['dds_sha256']:
                    raise ValueError('unexpected principle texture')
            if not args.verify:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
        except (OSError, ValueError, ImportError) as exc:
            errors.append('%s: %s' % (name, exc))
    for entry in entries:
        geo_errors, lines = geometry(cfg, entry)
        print('[%s] %s <- %s (%s)' % (entry['window'], entry['output'], entry['source'],
                                      ', '.join(entry.get('events', []))))
        for line in lines:
            print('  ' + line)
        errors += geo_errors
        if geo_errors or args.dry_run:
            continue
        out = ROOT / entry['output']
        if not args.verify:
            started = time.time()
            data = build(cfg, entry, src_root)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            print('  wrote %d bytes in %.1fs' % (len(data), time.time() - started))
        dw, dh = cfg['windows'][entry['window']]['size']
        dds_errors, summary = validate_dds(out, dw, dh)
        errors += ['%s: %s' % (entry['output'], e) for e in dds_errors]
        print('  dds: ' + summary)
        if args.preview and not dds_errors:
            write_preview(cfg, entry, out, Path(args.preview))
    for error in errors:
        print('ERROR ' + error)
    print('OK' if not errors else 'FAILED (%d errors)' % len(errors))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
