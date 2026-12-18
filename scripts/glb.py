"""Minimal GLB (glTF 2.0 binary) reader/writer — no external dependencies."""
import struct, json, copy

MAGIC = 0x46546C67  # 'glTF'
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942


def load_glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack('<III', data[:12])
    assert magic == MAGIC, 'not a GLB'
    offset = 12
    gltf_json = None
    bin_chunk = b''
    while offset < length:
        clen, ctype = struct.unpack('<II', data[offset:offset + 8])
        chunk = data[offset + 8:offset + 8 + clen]
        if ctype == CHUNK_JSON:
            gltf_json = json.loads(chunk.decode('utf-8'))
        elif ctype == CHUNK_BIN:
            bin_chunk = chunk
        offset += 8 + clen
        offset = (offset + 3) // 4 * 4
    return gltf_json, bin_chunk


def _pad(data, alignment=4, pad_byte=b'\x00'):
    r = len(data) % alignment
    if r:
        data += pad_byte * (alignment - r)
    return data


def save_glb(path, gltf, bin_chunk=b''):
    """glbf: dict; bin_chunk: bytes. Rebuilds buffer byteLength."""
    gltf = copy.deepcopy(gltf)
    bin_chunk = _pad(bin_chunk, 4)
    gltf.setdefault('asset', {})['version'] = '2.0'
    gltf.setdefault('asset', {}).setdefault('generator', 'charecor-anim-pipeline')
    if bin_chunk:
        gltf['buffers'] = [{'byteLength': len(bin_chunk)}]
    else:
        gltf.pop('buffers', None)
    json_bytes = _pad(json.dumps(gltf, separators=(',', ':')).encode('utf-8'), 4, b' ')
    total = 12 + 8 + len(json_bytes)
    if bin_chunk:
        total += 8 + len(bin_chunk)
    out = struct.pack('<III', MAGIC, 2, total)
    out += struct.pack('<II', len(json_bytes), CHUNK_JSON) + json_bytes
    if bin_chunk:
        out += struct.pack('<II', len(bin_chunk), CHUNK_BIN) + bin_chunk
    with open(path, 'wb') as f:
        f.write(out)
    return path


def read_accessor(gltf, bin_chunk, acc_index):
    import struct as _s
    acc = gltf['accessors'][acc_index]
    bv = gltf['bufferViews'][acc['bufferView']]
    buf_offset = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    comp_type = acc['componentType']
    fmt = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'i', 5126: 'f'}[comp_type]
    ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[acc['type']]
    count = acc['count']
    stride = bv.get('byteStride') or (_s.calcsize('<' + fmt) * ncomp)
    vals = []
    for i in range(count):
        o = buf_offset + i * stride
        vals.append(_s.unpack('<' + fmt * ncomp, bin_chunk[o:o + _s.calcsize('<' + fmt) * ncomp]))
    if ncomp == 1:
        vals = [v[0] for v in vals]
    return vals


def write_accessor(gltf, bin_data, data, component_type, acc_type, target=None, normalized=False):
    """Append data to bin_data (bytearray-friendly list of bytes) and register accessor."""
    import struct as _s
    fmt = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'i', 5126: 'f'}[component_type]
    ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[acc_type]
    if isinstance(data, list) and data and not isinstance(data[0], (list, tuple)):
        iter_data = [(v,) for v in data]
    else:
        iter_data = data
    blob = b''.join(_s.pack('<' + fmt * ncomp, *row) for row in iter_data)
    # align to 4
    while len(bin_data) % 4:
        bin_data.append(0)
    byte_offset = len(bin_data)
    bin_data.extend(blob)
    bv_index = len(gltf.setdefault('bufferViews', []))
    bv = {'buffer': 0, 'byteOffset': byte_offset, 'byteLength': len(blob)}
    if target:
        bv['target'] = target
    gltf['bufferViews'].append(bv)
    acc = {'bufferView': bv_index, 'componentType': component_type,
           'count': len(list(iter_data)), 'type': acc_type}
    if normalized:
        acc['normalized'] = True
    # min/max for positions
    if acc_type in ('VEC3', 'SCALAR') and component_type == 5126:
        flat = [v for row in iter_data for v in row] if ncomp > 1 else list(data)
        acc['min'] = [min(flat[i::ncomp]) for i in range(ncomp)]
        acc['max'] = [max(flat[i::ncomp]) for i in range(ncomp)]
    gltf.setdefault('accessors', []).append(acc)
    return len(gltf['accessors']) - 1
