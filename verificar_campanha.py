"""Teste opcional da tradução no Genesis Plus GX (libretro, Windows x64).

Uso: python verificar_campanha.py CAMINHO_DO_NUCLEO [--falas]
Sem arquivos de save, sem rede e sem modificar a ROM.
"""
import ctypes as ct
import json
import sys
import tempfile
import zlib
from pathlib import Path

from compiler import JSON_INPUT, ROM_OUTPUT


# CRC32 da máscara de cada glifo de 8x8 da fonte, independente da paleta.
GLYPHS = {value: ch for ch, value in {
    "!": 1890112516, "%": 4094313801, "(": 4267613265, ")": 3053443933,
    ",": 377357337, "-": 632835286, ".": 1012040121, "0": 4163127405,
    "1": 4010346, "2": 313538313, "3": 294819297, "4": 4119505684,
    "5": 911213665, "6": 1094534411, "7": 2678594531, "8": 466847318,
    "9": 2331488995, ":": 987175785, "?": 1247906359, "A": 3991895107,
    "B": 1969200407, "C": 3286639205, "D": 2403870174, "E": 2854533218,
    "F": 3848687397, "G": 2103289347, "H": 2459067828, "I": 4112553302,
    "J": 1412503957, "K": 1609331051, "L": 679045434, "M": 223895726,
    "N": 3695441874, "O": 1152695418, "P": 411939186, "Q": 2569168383,
    "R": 2204329730, "S": 1533790968, "T": 646157102, "U": 1003070861,
    "V": 3340096855, "W": 730762294, "X": 230980447, "Y": 2584587087,
    "Z": 253745831, "\\": 4289713320, "": 2621394641,  # cursor
}.items()}

# A tela de derrota usa outra fonte.
GLYPHS.update({
    3589039194: 'V', 2495715520: 'O', 3472643409: 'C', 619190332: 'E',
    2436133907: 'S', 2211828876: 'U', 2956994835: 'A', 1295123729: 'T',
    1465749380: 'R', 1200262001: 'I', 3314553906: 'P', 2651843156: 'L',
    1284978984: 'F', 2120753955: 'G', 2758836408: 'M', 284197169: 'D',
    1917147069: 'N', 3274219984: '.', 1320037145: 'X', 2156303659: ',',
    292428398: 'B', 854790445: '\\', 2807326047: 'H', 1226491107: 'Q',
})

# Botões do RetroPad. Y, B e A correspondem a A, B e C do Mega Drive.
HOME = "550 S 180 S 180 Y 120 Y 120 Y B 130 260"
FLIGHT = """r:44 u:65 Y 55 Y B 30 Y 55 r r Y 30 A 30 u Y 15
Y Y Y Y Y Y Y Y Y Y B 40 A 60 r:110 u:175 d d d Y 30 Y B 45 A 70
r:252 u:100 230 Y 360 241 lY:8 uY:159 lY:8 uY:203 585 r:80 150
A d Y Y 260 l:6 rd:70 rd:90 l:60 Y 90 920 A Y 130"""


class Game(ct.Structure):
    _fields_ = [("path", ct.c_char_p), ("data", ct.c_char_p),
                ("size", ct.c_size_t), ("meta", ct.c_char_p)]


class Emulator:
    def __init__(self, core, folder, path=ROM_OUTPUT):
        self.directory = str(folder).encode()
        self.buttons = set()
        self.pixel_format = 0
        self.callbacks = []
        lib = self.lib = ct.CDLL(str(Path(core).resolve(strict=True)))
        u, p, b, size = ct.c_uint, ct.c_void_p, ct.c_bool, ct.c_size_t
        lib.retro_get_memory_data.restype = p
        lib.retro_get_memory_size.restype = size
        lib.retro_serialize_size.restype = size
        lib.retro_load_game.restype = b
        lib.retro_serialize.restype = lib.retro_unserialize.restype = b

        def bind(name, func, *types):
            cb = ct.CFUNCTYPE(*types)(func)
            self.callbacks.append(cb)
            getattr(lib, "retro_set_" + name)(cb)

        bind("environment", self.env, b, u, p)
        bind("video_refresh", self.video, None, p, u, u, size)
        bind("audio_sample", lambda *_: None, None, ct.c_int16, ct.c_int16)
        bind("audio_sample_batch", lambda _, n: n, size, p, size)
        bind("input_poll", lambda: None, None)
        bind("input_state", lambda port, dev, idx, key: int(port == 0 and key in self.buttons),
             ct.c_int16, u, u, u, u)
        self.rom = path.read_bytes()
        lib.retro_init()
        self.game = Game(str(path).encode(), self.rom, len(self.rom), None)
        if not lib.retro_load_game(ct.byref(self.game)):
            lib.retro_deinit()
            raise RuntimeError("O núcleo não carregou a ROM.")

    def env(self, key, data):
        if key == 10:
            self.pixel_format = ct.cast(data, ct.POINTER(ct.c_int))[0]
            return self.pixel_format in (0, 1, 2)
        if key in (9, 31):
            ct.cast(data, ct.POINTER(ct.c_char_p))[0] = self.directory
            return True
        if key == 3:
            ct.cast(data, ct.POINTER(ct.c_bool))[0] = False
            return True
        return False

    def video(self, data, w, h, pitch):
        if data:
            self.frame = ct.string_at(data, pitch*h)
            self.width, self.height, self.pitch = w, h, pitch

    def play(self, sequence):
        for action in sequence.split():
            keys, _, count = action.partition(":")
            if keys.isdigit():
                count, keys = keys, ""
            self.buttons = {"BYsSudlrAXCZ".index(k) for k in keys}
            for _ in range(int(count or 6)):
                self.lib.retro_run()
            self.buttons.clear()
            if not count:
                for _ in range(12):
                    self.lib.retro_run()

    def checkpoint(self):
        size = self.lib.retro_serialize_size()
        buf = ct.create_string_buffer(size)
        if not self.lib.retro_serialize(buf, size):
            raise RuntimeError("Não foi possível salvar o estado de teste.")
        return buf

    def restore(self, buf):
        if not self.lib.retro_unserialize(buf, len(buf)):
            raise RuntimeError("Não foi possível restaurar o estado de teste.")

    def fixture(self, address, data):
        # Somente a RAM volátil do núcleo. Palavras 68000 em ordem nativa x86.
        ptr = self.lib.retro_get_memory_data(2)
        if not ptr or self.lib.retro_get_memory_size(2) != 65536 or sys.byteorder != "little":
            raise RuntimeError("Memória incompatível com o roteiro de teste.")
        if not 0 <= address < address+len(data) <= 65536:
            raise ValueError("Estado de teste inválido.")
        for i, value in enumerate(data):
            ct.c_ubyte.from_address(ptr+((address+i)^1)).value = value

    def red(self, x, y):
        offset, stride, bit = [(1,2,64), (2,4,128), (1,2,128)][self.pixel_format]
        return bool(self.frame[y*self.pitch+x*stride+offset] & bit)

    def read(self, x, y, cols, rows, negative=False):
        if (self.width, self.height) != (320, 224):
            raise RuntimeError("Use a saída de vídeo nativa de 320 × 224.")
        chars = []
        for row in range(y, y+8*rows, 8):
            for col in range(x, x+8*cols, 8):
                mask = bytes(self.red(col+i, row+j) ^ negative for j in range(8) for i in range(8))
                if any(mask):
                    chars.append(GLYPHS.get(zlib.crc32(mask), "~"))
        return "".join(chars)


def read_pages(em, initial, interval):
    observed = ""
    for step in range(80):
        em.play(str(initial) if step == 0 else f"A:5 {interval}")
        # O canto superior esquerdo fica azul enquanto a janela está aberta.
        stride = 4 if em.pixel_format == 1 else 2
        offset = 176*em.pitch + 32*stride
        corner = em.frame[offset:offset+stride]
        if step == 0:
            background = corner
        elif corner != background:
            return observed, step
        observed += em.read(32, 176, 31, 2)
    raise ValueError("A janela de texto não fechou.")


def verify(em):
    blocks = json.loads(JSON_INPUT.read_text("utf8"))
    text = {i["offset"]: i["portuguese"] for b in blocks for i in b["items"]}

    def check(name, observed, expected):
        target = expected.replace("r", "").replace(" ", "")
        if observed != target:
            raise ValueError(f"{name} divergiu. Lido: {observed!r}. Esperado: {target!r}.")

    em.play(HOME)
    home = em.checkpoint()
    em.fixture(0x943c, bytes.fromhex("12251220"))  # 25 de dezembro de 4620
    em.play("l:67 u:130 Y 90")
    pages = 0
    for j, a in enumerate(sorted(a for a in text if 0x30382 <= a < 0x3203a)):
        observed = ""
        # Na revisão de referência, os dois primeiros comunicados usam três páginas.
        for _ in range(3 if j < 2 else 1):
            em.play("Y 75")
            observed += em.read(16, 32, 36, 17, negative=True)
            pages += 1
        check(f"Operações {j+1}", observed, text[a])
    print(f"Operações: {j+1} mensagens, {pages} páginas.")

    em.restore(home)
    approach, descent = FLIGHT.split("260 l:6")
    em.play(approach+"260")
    grid = em.checkpoint()
    em.play("A 200")
    orbit = em.checkpoint()
    em.fixture(0xae66, bytes.fromhex("0001"*17))
    em.play("A Y d d Y 70")
    descriptions = []
    lines = ""
    for item in sorted((i for b in blocks for i in b["items"] if i.get("artifact_row")),
                       key=lambda i: i["offset"]):
        lines += item["portuguese"].replace("!", "")
        if item.get("high_bit"):
            descriptions.append(lines)
            lines = ""
    descriptions[4:5] = descriptions[4:5]*3  # os três Ovos Negros
    if len(descriptions) != 17:
        raise ValueError("Número incorreto de artefatos.")
    for n in reversed(range(17)):
        check(f"Artefato {n}", em.read(224, 112, 10, 5), descriptions[n])
        em.play("d")
    print("Artefatos: 17 descrições.")

    for n in range(7):
        em.restore(orbit)
        em.fixture(0xb7e1, bytes([n+1]))
        em.play("165")
        pos = int.from_bytes(em.rom[0x387bc+4*n:0x387c0+4*n], "big")
        end = em.rom.index(bytes([255, 255]), pos)
        expected = "".join(text[a] for a in sorted(text) if pos <= a < end)
        check(f"Derrota {n+1}", em.read(0, 152, 40, 2), expected)
    print("Fim de jogo: 7 causas.")

    em.restore(grid)
    em.play("l:6"+descent)
    ground = em.checkpoint()
    records = []
    for a in sorted(a for a in text if 0x320f0 <= a <= 0x34774):
        entry = text[a][2:] if a == 0x320f0 else text[a]
        records.append(entry)
        if a in (0x320f0, 0x32a5c):
            records.extend(entry[pos:] for pos, ch in enumerate(entry) if ch == "r")
    if len(records) != 40:
        raise ValueError("Tabela de registros incompleta.")
    pages = 0
    for number, entry in enumerate(records, 1):
        em.restore(ground)
        # Posicionar uma ruína de teste ao lado do VT e selecionar o registro.
        em.fixture(0xb7e4, bytes.fromhex("08b6000d000103ff03ff") + bytes([number, 0]))
        observed, count = read_pages(em, 60, 55)
        pages += count
        check(f"Registro {number}", observed, entry)
    print(f"Ruínas e registros: {len(records)} entradas, {pages} páginas.")

    # Rota assistida. O último objetivo aparece ao lado do VT. Depois de
    # coletá-lo, simular a localização de destino e o trajeto de volta.
    em.restore(ground)
    em.fixture(0xb7e4, bytes.fromhex("08b6000d000303ff03ff0400"))
    em.play("60 A 70 A d d Y 40 Y 60")
    em.fixture(0xba44, bytes.fromhex("074d02a0"))
    em.fixture(0x8aa6, bytes.fromhex("09560350"))
    em.play("Y 30")
    em.fixture(0x8aa6, bytes.fromhex("07a00f2e"))
    em.play("A 12 A u Y 200 Y:270 500 3330")
    speech = "".join(text[a] for a in sorted(text) if 0x3b4f8 <= a <= 0x3b610)
    check("Cerimônia", em.read(0, 110, 40, 9), speech)
    print("Rota assistida: cerimônia e mensagem final verificadas.")


    return ground


def verify_dialogue(core, directory, ground):
    """Ensaio de renderização. Não escolhe respostas nem simula a diplomacia."""
    blocks = json.loads(JSON_INPUT.read_text("utf8"))
    groups = {17, 18, 22, 23, 24, 26, 27, 28, 29, 30, 31, 34, *range(204, 219)}
    items = [i for b in blocks if b["block_id"] in groups for i in b["items"]]
    if len(items) != 546:
        raise ValueError("O conjunto de falas mudou. Confira a seleção do teste.")
    sample = str.maketrans({"*": "MARIANA", "^": "AURORA", "%": "VORAN",
                            "+": "ESTRELA", "&": "ORION", "/": "O IMPERIO ANTIGO"})
    base = ROM_OUTPUT.read_bytes()
    preview = Path(directory)/"previa.bin"
    pages = 0
    for batch in range(0, len(items), 40):
        # Em uma cópia descartável, apontar as 40 entradas do leitor de
        # registros para as falas. O jogo mantém a fonte e a paginação.
        rom = bytearray(base)
        cursor = 0x1e0000
        expected = []
        for n, item in enumerate(items[batch:batch+40]):
            off = item["offset"] + len(item.get("prefix", ""))
            if item["references"]:
                ref = int(item["references"][0], 16)
                off = int.from_bytes(base[ref:ref+4], "big")
            target = item["portuguese"][len(item.get("prefix", "")):]
            if base[off:off+len(target)] != target.encode():
                raise ValueError(f"Texto ausente em {off:06X}. Compile de novo.")
            rendered = target.translate(sample)
            if rendered != target:
                data = rendered.encode() + bytes([255])
                if cursor+len(data) > len(base) or base[cursor:cursor+len(data)] != bytes([255])*len(data):
                    raise ValueError("Área de prévia ocupada.")
                off = cursor
                rom[off:off+len(data)] = data
                cursor += len(data)
            pos = 0x32052+4*n
            rom[pos:pos+4] = off.to_bytes(4, "big")
            expected.append(rendered)
        preview.write_bytes(rom)
        em = Emulator(core, directory, preview)
        try:
            for n, target in enumerate(expected):
                em.restore(ground)
                em.fixture(0xb7e4, bytes.fromhex("08b6000d000103ff03ff")+bytes([n+1, 0]))
                observed, count = read_pages(em, 30, 21)
                pages += count
                if observed != target.replace("r", "").replace(" ", ""):
                    raise ValueError(f"Falha de exibição em {items[batch+n]['offset_hex']}.")
        finally:
            em.lib.retro_unload_game()
            em.lib.retro_deinit()
    print(f"Falas: {len(items)} textos conferidos no leitor de registros em {pages} páginas.")


if __name__ == "__main__":
    if len(sys.argv) != 2 and not (len(sys.argv) == 3 and sys.argv[2] == "--falas"):
        sys.exit("Informe o caminho do núcleo Genesis Plus GX para libretro.")
    with tempfile.TemporaryDirectory() as directory:
        em = Emulator(sys.argv[1], directory)
        try:
            ground = verify(em)
        finally:
            em.lib.retro_unload_game()
            em.lib.retro_deinit()
        if "--falas" in sys.argv:
            verify_dialogue(sys.argv[1], directory, ground)
