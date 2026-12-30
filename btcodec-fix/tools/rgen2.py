"""从原 APK 的 dex 里提取 R 类的静态字段值，生成 R.java。"""
import struct, sys

def uleb(b, o):
    r = 0; s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 0x7f) << s
        if not (x & 0x80): break
        s += 7
    return r, o

def sleb(b, o):
    r = 0; s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 0x7f) << s; s += 7
        if not (x & 0x80):
            if x & 0x40: r -= (1 << s)
            break
    return r, o

class Dex:
    def __init__(self, path):
        self.b = b = open(path, 'rb').read()
        (self.sis, self.sio) = struct.unpack_from('<II', b, 56)
        (self.tis, self.tio) = struct.unpack_from('<II', b, 64)
        (self.fis, self.fio) = struct.unpack_from('<II', b, 80)
        (self.cds, self.cdo) = struct.unpack_from('<II', b, 96)
        self.strs = []
        for i in range(self.sis):
            off = struct.unpack_from('<I', b, self.sio + 4 * i)[0]
            n, o2 = uleb(b, off)
            self.strs.append(b[o2:o2 + n].decode('utf-8', 'replace'))
        self.types = [self.strs[struct.unpack_from('<I', b, self.tio + 4 * i)[0]] for i in range(self.tis)]
        self.fields = []
        for i in range(self.fis):
            off = self.fio + 8 * i
            cls = struct.unpack_from('<H', b, off)[0]
            typ = struct.unpack_from('<H', b, off + 2)[0]
            name = struct.unpack_from('<I', b, off + 4)[0]
            self.fields.append((self.types[cls], self.types[typ], self.strs[name]))

    def class_info(self, desc):
        for i in range(self.cds):
            off = self.cdo + 32 * i
            idx = struct.unpack_from('<I', self.b, off)[0]
            if self.types[idx] != desc: continue
            return off
        return None

    def static_fields(self, desc):
        """返回 [(name, type, value)]，value 为 int。"""
        off = self.class_info(desc)
        if off is None: return []
        b = self.b
        cdoff = struct.unpack_from('<I', b, off + 24)[0]
        sv = struct.unpack_from('<I', b, off + 28)[0]
        if cdoff == 0: return []
        o = cdoff
        nsf, o = uleb(b, o); nif, o = uleb(b, o); ndm, o = uleb(b, o); nvm, o = uleb(b, o)
        static = []
        for _ in range(nsf):
            idx, o = uleb(b, o); acc, o = uleb(b, o)
            static.append(idx)
        for _ in range(nif):
            _, o = uleb(b, o); _, o = uleb(b, o)
        for _ in range(ndm):
            _, o = uleb(b, o); _, o = uleb(b, o)
        for _ in range(nvm):
            _, o = uleb(b, o); _, o = uleb(b, o)
        out = []
        if sv == 0: return out
        p = sv
        n, p = uleb(b, p)
        # encoded_array 的值按 field index 升序排列
        for idx in sorted(static)[:n]:
            f = self.fields[idx]
            val, p = self.read_value(p, f[1])
            out.append((f[2], f[1], val))
        return out

    def read_value(self, p, typ):
        b = self.b
        if typ == 'I':
            v, p = uleb(b, p); return v, p
        if typ == 'Z':
            v, p = uleb(b, p); return bool(v), p
        if typ == 'J':
            v, p = uleb(b, p); return v, p
        if typ in ('B', 'S', 'C'):
            v, p = uleb(b, p); return v, p
        if typ in ('F', 'D'):
            v = struct.unpack_from('<I' if typ == 'F' else '<Q', b, p)[0]; return v, p + (4 if typ == 'F' else 8)
        if typ == 'Ljava/lang/String;':
            n, p = uleb(b, p); s = b[p:p + n].decode('utf-8', 'replace'); p += n; return s, p
        if typ.startswith('['):
            n, p = uleb(b, p)
            return n, p
        v, p = uleb(b, p)
        return v, p

def main(dexpath, out):
    d = Dex(dexpath)
    groups = {}
    for cls in ('Lcom/lhdcprobe/R$id;', 'Lcom/lhdcprobe/R$drawable;', 'Lcom/lhdcprobe/R$layout;',
                'Lcom/lhdcprobe/R$color;', 'Lcom/lhdcprobe/R$string;', 'Lcom/lhdcprobe/R$style;',
                'Lcom/lhdcprobe/R$dimen;', 'Lcom/lhdcprobe/R$attr;', 'Lcom/lhdcprobe/R$raw;',
                'Lcom/lhdcprobe/R$xml;', 'Lcom/lhdcprobe/R$menu;', 'Lcom/lhdcprobe/R$array;'):
        flds = d.static_fields(cls)
        if not flds: continue
        tname = cls[len('Lcom/lhdcprobe/R$'):-1]
        groups[tname] = flds
    with open(out, 'w') as f:
        f.write('package com.lhdcprobe;\n\npublic final class R {\n')
        for tname in sorted(groups):
            f.write('    public static final class %s {\n' % tname)
            for name, typ, val in sorted(groups[tname], key=lambda x: str(x[0])):
                if isinstance(val, bool):
                    f.write('        public static final boolean %s=%s;\n' % (name, 'true' if val else 'false'))
                else:
                    f.write('        public static final int %s=0x%x;\n' % (name, val))
            f.write('    }\n')
        f.write('}\n')
    print({k: len(v) for k, v in groups.items()})

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
