"""Telas da base e instrumentos da edição USA/Europe v1.1."""
import struct


def unpack(rom, start, size=None):
    if size is None:
        size = int.from_bytes(rom[start:start+4], "big")
        start += 4
    ring = bytearray(b" " * 4096)
    pos = 4078
    out = bytearray()
    while len(out) < size:
        bits = rom[start]
        start += 1
        for bit in range(8):
            first = rom[start]
            start += 1
            literal = bits & (1 << bit)
            if literal:
                count = 1
            else:
                second = rom[start]
                start += 1
                index = first | ((second & 240) << 4)
                count = 3 + (second & 15)
            for j in range(count):
                x = first if literal else ring[(index+j) & 4095]
                ring[pos] = x
                pos = (pos+1) & 4095
                out.append(x)
                if len(out) == size:
                    return out, start


def pack(data):
    """LZSS com janela de 4 KiB. Usa apenas referências sem sobreposição."""
    out = bytearray(len(data).to_bytes(4, "big"))
    pos = 0
    while pos < len(data):
        flags = len(out)
        out.append(0)
        for bit in range(8):
            if pos == len(data):
                break
            for n in range(min(18, len(data)-pos), 2, -1):
                match = data.rfind(data[pos:pos+n], max(0, pos-4096), pos)
                if match >= 0:
                    index = (4078 + match) & 4095
                    out.extend((index & 255, ((index >> 4) & 240) | (n-3)))
                    pos += n
                    break
            else:
                out[flags] |= 1 << bit
                out.append(data[pos])
                pos += 1
    return out


# Coordenadas em células de 8x8. O estaleiro inclui uma segunda tela à direita.
# Banco, mapa, referências ao banco e aos dados do mapa, títulos, botões.
SCREENS = [
    (0x8a0f2, 0x775de, [0x13eae], [0x15672],
     [("PERSONNEL", "PESSOAL")],
     [(9, 23, "ANT."), (18, 23, "PROX."), (27, 23, "FUNCAO"),
      (9, 25, "CRIAR"), (18, 25, "APAGAR"), (27, 25, "TREINO")]),
    (0x89842, 0x772cf, [0x13d8e, 0x379d8, 0x39936], [0x13da0, 0x379ea, 0x39948],
     [("OPERATIONS", "OPERACOES")],
     [(4, 25, "ANT."), (12, 25, "RELER"), (20, 25, "MAIS"), (28, 25, "PROX.")]),
    (0x8a438, 0x777e4, [0x13f46], [0x13f58],
     [("SHIP CONSTRUCTION", "ESTALEIRO"), ("TV CONSTRUCTION", "VEICULO TERRESTRE")],
     [(2, 9, "COMPRA"), (2, 11, "VENDA"), (2, 13, "REPARO"), (2, 15, "NOME"),
      (2, 17, "VT"), (42, 9, "COMPRA"), (42, 11, "VENDA"), (42, 17, "NAVE")]),
    (0x8ae94, 0x77c50, [0x14030], [0x14042],
     [("TRADE DEPOT", "ENTREPOSTO")],
     [(14, 25, "COMPRA"), (24, 25, "VENDA")]),
]

# Desenho de 5x7. Cada linha usa os cinco bits inferiores.
FONT = {
    "A": [14,17,17,31,17,17,17], "B": [30,17,17,30,17,17,30],
    "C": [15,16,16,16,16,16,15], "D": [30,17,17,17,17,17,30],
    "E": [31,16,16,30,16,16,31], "F": [31,16,16,30,16,16,16],
    "G": [15,16,16,23,17,17,15], "I": [14,4,4,4,4,4,14],
    "L": [16,16,16,16,16,16,31], "M": [17,27,21,21,17,17,17],
    "N": [17,25,25,21,19,19,17], "O": [14,17,17,17,17,17,14],
    "P": [30,17,17,30,16,16,16], "R": [30,17,17,30,20,18,17],
    "S": [15,16,16,14,1,1,30], "T": [31,4,4,4,4,4,4],
    "U": [17,17,17,17,17,17,14], "V": [17,17,17,17,17,10,4],
    "X": [17,17,10,4,10,17,17], ".": [0,0,0,0,0,6,6],
}


def label(word, count, background, top="", bottom="", bold=False):
    width = 8 * count
    step = 7 if bold else 6
    if len(word) * step > width:
        raise ValueError(f"Legenda longa demais: {word}")
    rows = [top * width] if top else []
    for y in range(7):
        line = ""
        for ch in word:
            bits = FONT[ch][y]
            if bold:
                bits |= bits << 1
            line += "".join("3" if bits & (1 << x) else background
                            for x in reversed(range(step-1))) + background
        rows.append(line.center(width, background))
    if bottom:
        rows.append(bottom * width)
    return [bytes.fromhex("".join(row[i:i+8] for row in rows))
            for i in range(0, width, 8)]


def panels(original):
    letters = {}
    decoded = []
    for bank, layout, refs, maps, titles, buttons in SCREENS:
        data = unpack(original, bank)[0]
        tiles = [bytes(data[i:i+32]) for i in range(0, len(data), 32)]
        grid = [v for v, in struct.iter_unpack(">H", unpack(original, layout)[0])]
        width = len(titles) * 40
        decoded.append((tiles, grid, width, titles, buttons))
        # A terceira linha contém a sombra da letra.
        for page, (en, _) in enumerate(titles):
            for i, ch in enumerate(en):
                x = 40*page + 4 + i*2
                glyph = []
                for y in range(3):
                    for col in (x, x+1):
                        t = grid[width*y+col]
                        glyph.append((tiles[t & 2047], t & 0xf800))
                letters.setdefault(ch, glyph)

    for tiles, grid, width, titles, buttons in decoded:
        # Manter a numeração de todos os blocos originais.
        original_count = len(tiles)
        ids = {tile: i for i, tile in enumerate(tiles)}

        def add(tile):
            if tile not in ids:
                ids[tile] = len(tiles)
                tiles.append(tile)
            return ids[tile]

        for page, (en, pt) in enumerate(titles):
            for i, ch in enumerate(pt.ljust(len(en))):
                x = 40*page + 4 + i*2
                for n, (tile, flags) in enumerate(letters[ch]):
                    grid[width*(n//2)+x+n%2] = add(tile) | flags
        for x, y, word in buttons:
            cells = label(word, 6, "b", top="b", bold=True)
            grid[width*y+x:width*y+x+6] = [add(cell) for cell in cells]
        # Reaproveitar apenas as células que deixaram de aparecer no mapa.
        active = {t & 2047 for t in grid}
        if width == 80:
            free = [i for i in range(original_count) if i not in active]
            remap = {}
            while len(tiles) > original_count and free:
                idx = free.pop()
                tiles[idx] = tiles.pop()
                remap[len(tiles)] = idx
            grid = [(t & 0xf800) | remap.get(t & 2047, t & 2047) for t in grid]
        yield b"".join(tiles), struct.pack(f">{len(grid)}H", *grid)


def apply(rom, original, cursor, write):
    def store(data):
        nonlocal cursor
        start = cursor
        encoded = pack(data)
        if start + len(encoded) > len(rom):
            raise ValueError("Sem espaço para os painéis.")
        rom[start:start+len(encoded)] = encoded
        cursor = (start + len(encoded) + 1) & ~1
        return start

    for screen, (tiles, grid) in zip(SCREENS, panels(original)):
        bank, layout, refs, maps, titles, _ = screen
        if len(tiles) > 0x2200 or len(grid) != 2240*len(titles):
            raise ValueError(f"Painel fora dos limites em {bank:06X}.")
        new_bank, new_map = store(tiles), store(grid)
        old_size = 0x840 if bank == 0x8ae94 else int.from_bytes(original[bank:bank+4], "big")
        for pos in refs:
            write(pos, bank.to_bytes(4, "big"), new_bank.to_bytes(4, "big"))
            write(pos+10, old_size.to_bytes(2, "big"), len(tiles).to_bytes(2, "big"))
        for pos in maps:
            write(pos, (layout+4).to_bytes(4, "big"), (new_map+4).to_bytes(4, "big"))

    altitude(original, write)
    sensors(original, write)
    # Painel de voo e mapa estelar usam conjuntos distintos de letras.
    for start, count, word in [
        (0xb6750, 3, "COMB"), (0xb67f0, 5, "ESCUDO"), (0xb68b0, 5, "BLIND"),
        (0xb6970, 6, "DANOS"), (0xb6bf0, 5, "CARGA"), (0xdb464, 3, "COMB"),
        (0xdb504, 7, "POSICAO"), (0xdb6c4, 7, "DISTANCIA"),
    ]:
        old = original[start:start+count*32]
        new = b"".join(label(word, count, "d", bottom="b", bold=len(word)*7 <= count*8))
        # Preservar todos os pixels da moldura, inclusive nas laterais.
        pixels = "".join(a if a == "b" else b for a, b in zip(old.hex(), new.hex()))
        write(start, old, bytes.fromhex(pixels))


def altitude(original, write):
    """Legenda de altitude. A última célula de ALTA espelha a primeira."""
    font = {"A": (2,5,5,7,5,5), "L": (4,4,4,4,4,7), "T": (7,2,2,2,2,2),
            "B": (6,5,6,5,5,6), "I": (7,2,2,2,2,7), "X": (5,5,2,2,5,5)}
    for word, start, count, xs in [("ALTA", 0xb9fcc, 2, [4,8,12,17]),
                                    ("BAIXA", 0xba10c, 3, [2,6,10,14,18])]:
        old = original[start:start+count*32]
        rows = []
        for y in range(6):
            line = ["1"] * 24
            for x, ch in zip(xs, word):
                for k in range(3):
                    if font[ch][y] & (4 >> k):
                        line[x+k] = "3"
            rows.append("".join(line))
        cells = []
        for i in range(count):
            glyph = bytes.fromhex("".join(row[i*8:i*8+8] for row in rows))
            # Preservar a borda da escala na primeira linha de BAIXA.
            cells.append((b"\x11"*4 + glyph + b"\x11"*4) if count == 2
                         else old[i*32:i*32+8] + glyph)
        write(start, old, b"".join(cells))

def sensors(original, write):
    """O painel de planetas e o de naves têm cópias próprias dos rótulos."""
    # Fonte compacta para a largura disponível antes dos números.
    narrow = {
        "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
        "A": ("0110", "1001", "1001", "1111", "1001", "1001", "1001"),
        "S": ("0111", "1000", "1000", "0110", "0001", "0001", "1110"),
        "D": ("1110", "1001", "1001", "1001", "1001", "1001", "1110"),
        "N": ("1001", "1101", "1101", "1011", "1011", "1001", "1001"),
        "O": ("0110", "1001", "1001", "1001", "1001", "1001", "0110"),
        ":": ("0", "1", "1", "0", "0", "1", "1"),
    }

    def paint(index, count, word, y, compact=False):
        start = base + 32 * index
        old = original[start:start+count*32]
        rows = ["".join(old[32*j+4*k:32*j+4*k+4].hex() for j in range(count))
                for k in range(8)]
        for k in range(7):
            if compact:
                line = "0".join(narrow[ch][k] for ch in word)
            else:
                line = "0".join(f"{FONT[ch][k]:05b}" for ch in word)
            if len(line) > count*8:
                raise ValueError("Legenda de sensor muito longa.")
            rows[k+y] = line.center(count*8, "0").translate(str.maketrans("01", "32"))
        new = bytes.fromhex("".join(row[x:x+8] for x in range(0, 8*count, 8) for row in rows))
        write(start, old, new)

    for base in (0xe1e64, 0xf2c04):
        # A inicial original se estendia até a moldura superior.
        write(base+88, original[base+88:base+96], b"\x33"*8)
        paint(6, 6, "SENSORES", 0)
        # A borda esquerda contém um pixel da antiga letra M em cada linha.
        edge = base + 13*32
        old = original[edge:edge+32]
        write(edge, old, bytes(x | 1 if n%4 == 3 else x for n, x in enumerate(old)))
        paint(14, 4, "MASSA:", 1, True)
        if base == 0xe1e64:
            paint(22, 3, "TON", 0)
        else:
            paint(18, 3, "TON", 0)
            paint(24, 3, "DANO:", 0, True)
