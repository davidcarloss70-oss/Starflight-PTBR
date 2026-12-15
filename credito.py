"""Cartão PT-BR em 68000 após a inicialização padrão do Mega Drive."""
import struct

USER = 'davidcarloss70-oss'
FONT = dict(zip("TRADUCO P-BGHi tubdavcrlos70".replace(" ", ""),
    ["1f040404040404","1e11111e141211","0e11111f111111","1e11111111111e",
     "1111111111110e","0e11101010110e","0e11111111110e","1e11111e101010",
     "0000001f000000","1e11111e11111e","0e11101711110f","1111111f111111",
     "04000c0404040e","08081e08080906","0000111111130d","1010161911111e",
     "01010d1311110f","00000e010f110f","00001111110a04","00000e1110110e",
     "00001619101010","0c04040404040e","00000e1111110e","00000f100e011e",
     "1f010204080808","0e11131519110e"], strict=True))


def aplicar(rom, base):
    start = int.from_bytes(rom[4:8], 'big')
    hook = start + 0x84
    if rom[hook:hook+8] != bytes.fromhex('4cd6 7fff 46fc 2700'):
        raise ValueError('Inicialização desconhecida')
    code = bytearray()
    def emit(hexcode):
        code.extend(bytes.fromhex(hexcode))
    def ctrl(x):
        emit(f'28bc {x:08x}')  # move.l #comando,(a4)
    def data(x):
        emit(f'36bc {x:04x}')  # move.w #valor,(a3)

    # A3 e A4 ainda apontam para dados e controle do VDP.
    emit('46fc 2700')
    ctrl(0x81048230)
    ctrl(0x8c008f02)
    emit('38bc 9000')
    ctrl(0xc0000000)
    for color in (0x200, 0xeca, 0xeee, 0x6ec):
        data(color)
    ctrl(0x40200000)
    for rows in FONT.values():
        for bits in bytes.fromhex(rows+'00'):
            # cada pixel ligado usa a cor 1
            pixels = format(bits,'05b').center(8,'0')
            emit('26bc '+pixels)

    for y, line in [(10,'TRADUCAO PT-BR'), (13,'GitHub'), (15,USER)]:
        addr = 0xc000 + 2*(32*y+(32-len(line))//2)
        ctrl(0x40000003 | ((addr & 0x3fff)<<16))
        for c in line:
            data(0 if c==' ' else list(FONT).index(c)+1)
    emit('38bc 8144 7077')  # 120 períodos de vídeo
    emit('3214 0801 0003 66f8 3214 0801 0003 67f8 51c8 ffee')
    emit('38bc 8104')
    for address, count in [(0x40200000,len(FONT)*16),(0x42800003,192),(0xc0000000,4)]:
        ctrl(address)
        emit(f'303c {count-1:04x} 36bc 0000 51c8 fffa')
    ctrl(0x8c819001)
    emit(f'4cd6 7fff 46fc 2700 4ef9 {start+0x8a:08x}')
    if rom[base:base+len(code)] != b'\xff'*len(code):
        raise ValueError('Área do crédito ocupada')
    rom[base:base+len(code)] = code
    rom[hook:hook+6] = bytes.fromhex(f'4ef9 {base:08x}')
