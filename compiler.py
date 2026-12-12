"""Compilador da edição USA/Europe v1.1. Usado pela interface e pelo terminal."""
from pathlib import Path
from tempfile import NamedTemporaryFile
import hashlib
import json
import struct
import sys

import graphics

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
ROM_INPUT = BASE / "starflight_original.bin"
ROM_OUTPUT = BASE / "starflight_translated.bin"
JSON_INPUT = BASE / "texts_to_translate.json"
SHA256 = "b3bbbdaa5700e6db2d2c2645ec73df4272daf43613b3d17fb4760fa584bcffe3"
SIZE = 0x100000


def source_file():
    if ROM_INPUT.is_file() and ROM_INPUT.stat().st_size:
        return ROM_INPUT
    candidates = [f for f in BASE.glob("Starflight*.md") if f.stat().st_size == SIZE]
    if len(candidates) != 1:
        raise ValueError("Coloque a ROM original v1.1 de 1 MiB em starflight_original.bin.")
    return candidates[0]


def policy(block, item):
    if block.get("preserve") or item.get("preserve"):
        return "preserve"
    if block.get("relocate_compact"):
        return "compact"
    if item.get("table_entry") and item.get("references"):
        return "move"
    if block.get("keep_in_place"):
        return "fixed"
    if block.get("type") == "compact" or any(not i.get("references") for i in block["items"]):
        return "preserve"  # Extrações novas ainda sem revisão
    return "move"


def validate(item, mode, text):
    en = item["english"]
    prefix = item["offset_hex"] + " - "
    if mode == "preserve" and text != en:
        raise ValueError(prefix + "item protegido.")
    if text == en:
        return
    if not text.strip() or not text.isascii() or not text.isprintable():
        raise ValueError(prefix + "use texto ASCII sem acentos. Use r para quebra de linha.")
    limit = item.get("max_length", len(en))
    if (mode in ("compact", "fixed") or item.get("table_entry")) and len(text) > limit:
        raise ValueError(prefix + f"{len(text)} caracteres. Limite de {limit}.")
    for marker in "*^/r%+&":
        if text.count(marker) != en.count(marker):
            raise ValueError(prefix + f"preserve as ocorrências de {marker}.")
    for c in set(text):
        if c.islower() and text.count(c) > en.count(c):
            raise ValueError(prefix + "use letras maiúsculas.")
    if "ABCDEFGHIJKLMNOPQRSTUVWXYZ" in en:
        raise ValueError(prefix + "alfabeto de entrada protegido.")
    if not text.startswith(item.get("prefix", "")):
        raise ValueError(prefix + "preserve os bytes iniciais de controle.")


def encode(item, text):
    data = text.encode("ascii")
    if item.get("high_bit"):
        return data[:-1] + bytes([data[-1] | 128])
    return data + bytes([item["terminator"]])


def build(original, blocks, log=print):
    if len(original) != SIZE or hashlib.sha256(original).hexdigest() != SHA256:
        raise ValueError("ROM incompatível. Use Starflight (USA, Europe) v1.1 original, sem cabeçalho.")
    rom = bytearray(original + b"\xff" * SIZE)
    cursor = SIZE
    fixed = moved = pointers = kept = 0
    used = set()

    def write(pos, old, new):
        end = pos + len(old)
        if (len(old) != len(new) or not 0x200 <= pos < end <= SIZE
                or original[pos:end] != old or not used.isdisjoint(range(pos, end))):
            raise ValueError(f"Dados divergentes ou sobrepostos em 0x{pos:06X}.")
        used.update(range(pos, end))
        rom[pos:end] = new

    for block in blocks:
        if block.get("relocate_compact"):
            # Apenas sequências verificadas, com coordenadas e FF final.
            # Uma referência intermediária deve apontar para sua própria linha.
            start = int(block["start_offset_hex"], 16)
            pos = start
            if not block["items"][0]["references"]:
                raise ValueError(f"Bloco sem referência em {start:06X}.")
            for item in block["items"]:
                en, pt = item["english"], item["portuguese"]
                validate(item, policy(block, item), pt)
                control = bytes(item["ctrl_bytes"])
                old = control + encode(item, en)
                if (item["offset"] != pos + 2 or len(control) != 2
                        or original[pos:pos+len(old)] != old):
                    raise ValueError(f"Linha compacta inválida em {pos:06X}.")
                for ref in item["references"]:
                    write(int(ref, 16), pos.to_bytes(4, "big"), cursor.to_bytes(4, "big"))
                    pointers += 1
                data = control + encode(item, pt)
                if cursor + len(data) + 2 > len(rom):
                    raise ValueError("Sem espaço para o bloco compacto.")
                rom[cursor:cursor+len(data)] = data
                pos += len(old)
                cursor += len(data)
                moved += int(pt != en)
                kept += int(pt == en)
            if original[pos] != 255:
                raise ValueError(f"Fim de bloco inválido em {pos:06X}.")
            cursor = (cursor + 2) & ~1  # espaço FF de fim e alinhamento
            continue
        for item in block["items"]:
            mode = policy(block, item)
            en, pt, off = item["english"], item["portuguese"], item["offset"]
            validate(item, mode, pt)
            if pt == en:
                kept += 1
                continue
            old = encode(item, en)
            if original[off:off + len(old)] != old:
                raise ValueError(f"Texto original divergente em 0x{off:06X}.")
            if "ctrl_bytes" in item and original[off-2:off] != bytes(item["ctrl_bytes"]):
                raise ValueError(f"Controle divergente em 0x{off:06X}.")
            if mode == "fixed":
                # O último caractere de alguns menus carrega o bit de fim.
                # Não deslocar a próxima linha nem os controles de posição.
                pad = item.get("pad", " ")
                padded = pt.rjust(len(en), pad) if item.get("high_bit") else pt.ljust(len(en), pad)
                data = encode(item, padded)
                if item.get("independent"):
                    data = encode(item, pt).ljust(len(old), b"\xff")
                write(off, old, data)
                fixed += 1
            else:
                data = encode(item, pt)
                if cursor + len(data) > len(rom):
                    raise ValueError("Não há mais espaço para textos na ROM expandida.")
                rom[cursor:cursor + len(data)] = data
                for ref in item["references"]:
                    write(int(ref, 16), off.to_bytes(4, "big"), cursor.to_bytes(4, "big"))
                    pointers += 1
                cursor = (cursor + len(data) + 1) & ~1
                moved += 1
    if not fixed + moved:
        raise ValueError("Não há traduções para aplicar.")
    graphics.apply(rom, original, cursor, write)
    # A instrução de pouso divide a área com a tabela de desenho da grade.
    if (rom[0x19356:0x1935a] != original[0x19356:0x1935a]
            or rom[0x1970b:0x1972b] != original[0x1970b:0x1972b]):
        raise ValueError("A instrução ou a borda do mapa de pouso foi deslocada.")
    # Mesmo ajuste de inicialização da versão anterior, antes da soma final.
    write(0xFFFD0, b"\x66\x02", b"\x4e\x71")
    checksum = sum(v for v, in struct.iter_unpack(">H", rom[0x200:SIZE])) & 0xffff
    rom[0x18e:0x190] = checksum.to_bytes(2, "big")
    log(f"{fixed + moved} textos aplicados ({fixed} no lugar e {moved} realocados).")
    log(f"{kept} entradas preservadas. {pointers} ponteiros atualizados.")
    log(f"Checksum do intervalo do cabeçalho: {checksum:04X}.")
    return bytes(rom)


def save_atomic(path, data):
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_bytes(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def compile_rom(log_callback=print):
    original = source_file().read_bytes()
    blocks = json.loads(JSON_INPUT.read_text(encoding="utf-8"))
    output = build(original, blocks, log_callback)
    save_atomic(ROM_OUTPUT, output)
    log_callback(f"Arquivo gerado em {ROM_OUTPUT}")


if __name__ == "__main__":
    try:
        compile_rom()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"Erro ao compilar: {exc}")
