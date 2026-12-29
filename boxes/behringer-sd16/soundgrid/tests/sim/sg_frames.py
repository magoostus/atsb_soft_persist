# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""The SoundGrid frames that a controller sends, for the scenarios of test_top.py: who is on the network, header, the frames of the two gateways, and the body of a configuration."""
import struct
import zlib

DNA = 0x0123456789abcde                  # default SIM_DNA of rtl/top.v
C1 = bytes.fromhex('0a0000000001')
M = bytes.fromhex('001cd1aa0001')
SLAVE = bytes.fromhex('001cd1bb0001')
BCAST = b'\xff' * 6
SG = b'\x89\x08'
TAG = b'\x81\x00\xe0\x00'
SERV, PC = bytes.fromhex('0a00000a0b0c'), bytes.fromhex('0a00000a0b0d')
FPP = 16


def dna_mac(mode_byte):
    c = zlib.crc32(struct.pack('<Q', DNA))
    return bytes([0x02, 0x53, mode_byte]) + (c & 0xffffff).to_bytes(3, 'big')


def hdr(sp, dp, op, mc, cookie, minor=1, ctx=3):
    return struct.pack('<HHBBHHBBH', 0x0501, ctx, 1, minor, sp, dp, op, mc, 0) + struct.pack('<Q', cookie)


def micro(cmd, *d):                      # frame of the IONIC controller: pairs (control, data), sum
    odd = bytes([cmd, *d]).ljust(33, b'\0')
    odd += bytes([sum(odd) & 255])
    return bytes(x for i, o in enumerate(odd) for x in (3 if i == 0 else 2, o))


def pairs(cmd, *d):                      # frame of the StageGrid: how many pairs, command, data, sum
    odd = bytes([len(d) // 2, cmd, *d])
    odd += bytes([sum(odd) & 255])
    return bytes(x for i, o in enumerate(odd) for x in (2 if i else 3, o))


def cfg_body(token, txs, rxs, fpp=FPP, tx_flags=0x40, rx_flags=0x20):
    def tx(dst, idx, stream, chans):
        e = dst + struct.pack('<HHHHHHH', idx, stream, 0, fpp, tx_flags, 0, len(chans)) + struct.pack('<%dH' % len(chans), *chans)
        return e + bytes(-len(e) % 4)

    def rx(src, stream, pairs):
        return src + struct.pack('<HHHHH', stream, 0, fpp, rx_flags, len(pairs)) + b''.join(struct.pack('<HH', a, b) for a, b in pairs)
    return struct.pack('<II', 1, token) + bytes(32) + struct.pack('<HH', len(txs), len(rxs)) + \
        b''.join(tx(*t) for t in txs) + b''.join(rx(*r) for r in rxs)


def announce_us(mac):
    return ('announcement: we are the master', mac + C1 + SG + hdr(2, 0x66, 0x11, 0x02, 1) +
            struct.pack('<6sBBII', mac, 1, 2, 48000, 1), True)


def sync_requests(mac):
    return [('synchronisation of a slave %d' % i, mac + SLAVE + TAG + SG + hdr(9, 9, 0x02, 0x09, 0x100 + i, minor=4) +
             struct.pack('<I', 0x1000 + i) + bytes(16), True) for i in range(4)]
