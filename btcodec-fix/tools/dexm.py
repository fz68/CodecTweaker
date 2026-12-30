import struct, sys

def parse(path):
    b = open(path, 'rb').read()
    hdr = struct.unpack_from('<IiiIIII', b, 56)  # not used
    # header at 0x70: string_ids_size, string_ids_off, type_ids_size...
    string_ids_size, string_ids_off = struct.unpack_from('<II', b, 56)
    type_ids_size, type_ids_off = struct.unpack_from('<II', b, 64)
    proto_ids_size, proto_ids_off = struct.unpack_from('<II', b, 72)
    field_ids_size, field_ids_off = struct.unpack_from('<II', b, 80)
    method_ids_size, method_ids_off = struct.unpack_from('<II', b, 88)
    class_defs_size, class_defs_off = struct.unpack_from('<II', b, 96)

    def uleb(off):
        r = 0; s = 0
        while True:
            x = b[off]; off += 1
            r |= (x & 0x7f) << s
            if not (x & 0x80): break
            s += 7
        return r, off

    strings = []
    for i in range(string_ids_size):
        off = struct.unpack_from('<I', b, string_ids_off + 4*i)[0]
        n, off2 = uleb(off)
        s = b[off2:off2+n].decode('utf-8', 'replace')
        strings.append(s)

    types = []
    for i in range(type_ids_size):
        idx = struct.unpack_from('<I', b, type_ids_off + 4*i)[0]
        types.append(strings[idx])

    # method ids: class_idx u16, proto_idx u16, name_idx u32
    methods = []
    for i in range(method_ids_size):
        c, p, n = struct.unpack_from('<HHI', b, method_ids_off + 8*i)
        methods.append((types[c], strings[n]))

    # class defs: class_idx, access, superclass, interfaces, source_file, annotations, class_data, static_values
    out = {}
    for i in range(class_defs_size):
        base = class_defs_off + 32*i
        class_idx, access, super_idx = struct.unpack_from('<III', b, base)
        class_data_off = struct.unpack_from('<I', b, base + 24)[0]
        cname = types[class_idx]
        lst = []
        if class_data_off:
            off = class_data_off
            sf, off = uleb(off); inf, off = uleb(off)
            dm, off = uleb(off); vm, off = uleb(off)
            for _ in range(sf): _, off = uleb(off); _, off = uleb(off)
            for _ in range(inf): _, off = uleb(off)
            for count, is_direct in ((dm, True), (vm, False)):
                idx = 0
                for _ in range(count):
                    d, off = uleb(off); _, off = uleb(off); _, off = uleb(off)
                    idx += d
                    if idx < len(methods):
                        lst.append(methods[idx][1])
        out[cname] = lst
    return out

if __name__ == '__main__':
    path = sys.argv[1]
    pat = sys.argv[2] if len(sys.argv) > 2 else None
    res = parse(path)
    for c, ms in res.items():
        if pat is None or pat.lower() in c.lower():
            print(c)
            for m in sorted(set(ms)):
                print('   ', m)
