import struct, sys

def load(path):
    return open(path, 'rb').read()

def uleb(b, off):
    r = 0; s = 0
    while True:
        x = b[off]; off += 1
        r |= (x & 0x7f) << s
        if not (x & 0x80): break
        s += 7
    return r, off

def sleb(b, off):
    r = 0; s = 0
    while True:
        x = b[off]; off += 1
        r |= (x & 0x7f) << s
        s += 7
        if not (x & 0x80):
            if x & 0x40: r -= (1 << s)
            break
    return r, off

class D:
    def __init__(self, path):
        self.b = load(path)
        b = self.b
        (self.sis, self.sio) = struct.unpack_from('<II', b, 56)
        (self.tis, self.tio) = struct.unpack_from('<II', b, 64)
        (self.pis, self.pio) = struct.unpack_from('<II', b, 72)
        (self.fis, self.fio) = struct.unpack_from('<II', b, 80)
        (self.mis, self.mio) = struct.unpack_from('<II', b, 88)
        (self.cds, self.cdo) = struct.unpack_from('<II', b, 96)
        self.strings = []
        for i in range(self.sis):
            off = struct.unpack_from('<I', b, self.sio + 4*i)[0]
            n, o2 = uleb(b, off)
            self.strings.append(b[o2:o2+n].decode('utf-8', 'replace'))
        self.types = [self.strings[struct.unpack_from('<I', b, self.tio+4*i)[0]] for i in range(self.tis)]
        self.meths = []
        for i in range(self.mis):
            off = self.mio + 8*i
            cls = struct.unpack_from('<H', b, off)[0]
            proto = struct.unpack_from('<H', b, off+2)[0]
            name = struct.unpack_from('<I', b, off+4)[0]
            self.meths.append((self.types[cls], self.strings[name]))
        self.flds = []
        for i in range(self.fis):
            off = self.fio + 8*i
            cls = struct.unpack_from('<H', b, off)[0]
            typ = struct.unpack_from('<H', b, off+2)[0]
            name = struct.unpack_from('<I', b, off+4)[0]
            self.flds.append((self.types[cls], self.types[typ], self.strings[name]))

    def class_code(self, clsdesc):
        b = self.b
        for i in range(self.cds):
            off = self.cdo + 32*i
            idx = struct.unpack_from('<I', b, off)[0]
            if self.types[idx] != clsdesc: continue
            return struct.unpack_from('<I', b, off+24)[0]
        return None

    def code_of(self, clsdesc, methname):
        b = self.b
        cdoff = self.class_code(clsdesc)
        if cdoff is None: return None
        off = cdoff
        nsf, off = uleb(b, off)
        nif, off = uleb(b, off)
        ndm, off = uleb(b, off)
        nvm, off = uleb(b, off)
        for _ in range(nsf):  # static fields
            _, off = uleb(b, off); _, off = uleb(b, off)
        for _ in range(nif):  # instance fields
            _, off = uleb(b, off); _, off = uleb(b, off)
        for _ in range(ndm):  # direct methods
            m, off = uleb(b, off)
            coff, off = uleb(b, off)
            if m >= len(self.meths): continue
            if self.meths[m][1] == methname:
                if coff == 0: return None
                regs, ins, outs, tries, dbg, isize = struct.unpack_from('<HHHHII', b, coff)
                return (coff, regs, ins, outs, isize, b[coff+16:coff+16+isize])
        return None

def disasm(d, code):
    b = d.b
    pc = 0
    while pc < len(code):
        op = code[pc]
        # 只处理 const/4, const/16, const, return*, filled-array-data
        if op == 0x12:  # const/4 vA, #+B
            print(pc, "const/4 v%d, %d" % (code[pc+1] & 0xf, (code[pc+1] >> 4) - 8))
            pc += 2
        elif op == 0x13:  # const/16
            v = code[pc+1]; val = struct.unpack_from('<h', code, pc+2)[0]
            print(pc, "const/16 v%d, %d" % (v, val)); pc += 4
        elif op == 0x14:  # const
            v = code[pc+1]; val = struct.unpack_from('<i', code, pc+2)[0]
            print(pc, "const v%d, %d (0x%x)" % (v, val, val & 0xffffffff)); pc += 6
        elif op == 0x15:  # const/high16
            v = code[pc+1]; val = struct.unpack_from('<H', code, pc+2)[0]
            print(pc, "const/high16 v%d, 0x%x0000" % (v, val)); pc += 4
        elif op in (0x0e, 0x0f, 0x10, 0x11):
            print(pc, "return-ish op 0x%02x" % op); pc += 2
        elif op == 0x26:  # fill-array-data
            v = code[pc+1]; off = struct.unpack_from('<i', code, pc+2)[0]
            print(pc, "fill-array-data v%d, +%d" % (v, off)); pc += 6
        elif op == 0x23:  # new-array
            a = code[pc+1]; b_ = code[pc+2]; c = code[pc+3]
            print(pc, "new-array v%d, v%d, type#%d" % (a, b_, c)); pc += 4
        elif op == 0x4f:  # aput
            print(pc, "aput"); pc += 4
        elif op == 0x23 + 0:  # dup
            pass
        else:
            # 通用：打印原始字节，跳过（宽度靠表）
            print(pc, "op 0x%02x %s" % (op, code[pc+1:pc+6].hex()))
            pc += 2
            break

if __name__ == '__main__':
    path, cls, meth = sys.argv[1], sys.argv[2], sys.argv[3]
    d = D(path)
    r = d.code_of(cls, meth)
    if not r:
        print("not found"); sys.exit(1)
    coff, regs, ins, outs, isize, code = r
    print("method %s.%s regs=%d ins=%d size=%d" % (cls, meth, regs, ins, isize))
    disasm(d, code)
