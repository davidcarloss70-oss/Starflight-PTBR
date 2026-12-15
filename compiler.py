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


# Estas listas são lidas em sequência. Somente a primeira linha tem ponteiro.
# Cada par redistribui o espaço sem tocar no byte seguinte à lista.
MENU_SLOTS = {}


def _split_menu(first, second, end, new_first):
    cut = first + new_first + 1  # inclui o separador 00
    MENU_SLOTS[first] = (first, new_first)
    MENU_SLOTS[second] = (cut, end - cut - 1)  # segunda linha termina com 00


_split_menu(0x70d39, 0x70d47, 0x70d4c, 12)
_split_menu(0x7627c, 0x76285, 0x7628f, 9)
_split_menu(0x763c3, 0x763d7, 0x763df, 17)
# As duas últimas listas terminam com o bit alto do último caractere.
MENU_SLOTS.update({0x762a5: (0x762a5, 7), 0x762ab: (0x762ad, 6),
                   0x762f8: (0x762f8, 6), 0x762fe: (0x762ff, 8)})


def limit_for(item):
    if item["offset"] in MENU_SLOTS:
        return MENU_SLOTS[item["offset"]][1]
    return item.get("max_length", len(item["english"]))


def validate(item, mode, text):
    en = item["english"]
    prefix = item["offset_hex"] + " - "
    if mode == "preserve" and text != en:
        raise ValueError(prefix + "item protegido.")
    if text == en:
        if item["offset"] in MENU_SLOTS:
            raise ValueError(prefix + "mantenha o rótulo ajustado ao espaço do menu.")
        return
    if not text.strip() or not text.isascii() or not text.isprintable():
        raise ValueError(prefix + "use texto ASCII sem acentos. Use r para quebra de linha.")
    limit = limit_for(item)
    if (mode in ("compact", "fixed") or item.get("table_entry")) and len(text) > limit:
        raise ValueError(prefix + f"{len(text)} caracteres. Limite de {limit}.")
    for marker in "*^/r%+&":
        if text.count(marker) != en.count(marker):
            raise ValueError(prefix + f"preserve as ocorrências de {marker}.")
    for c in set(text):
        if c.islower() and text.count(c) > en.count(c):
            raise ValueError(prefix + "use letras maiúsculas.")
    if item.get("high_bit") and text[-1] in " !.":
        raise ValueError(prefix + "termine o rótulo com uma letra ou um número.")
    if item.get("artifact_row") and not all(ch in " ABCDEFGHIJKLMNOPQRSTUVWXYZ!" for ch in text):
        raise ValueError(prefix + "use apenas letras maiúsculas e espaços no painel de artefatos.")
    if item["offset"] == 0x1f417:
        if not text.endswith("r") or any(not t.strip() for t in text[:-1].split("r")):
            raise ValueError(prefix + "preserve os quatro assuntos e o r final.")
    if item["offset"] == 0x1f37e and text[16:17] != " ":
        raise ValueError(prefix + "preserve o espaço da opção na posição 17.")
    if "ABCDEFGHIJKLMNOPQRSTUVWXYZ" in en:
        raise ValueError(prefix + "alfabeto de entrada protegido.")
    if not text.startswith(item.get("prefix", "")):
        raise ValueError(prefix + "preserve os bytes iniciais de controle.")


def centered(position, text):
    # As mensagens de fim de jogo usam linhas de 40 células.
    if len(text) > 40:
        raise ValueError("Linha longa demais para a tela de fim de jogo.")
    return position[:1] + bytes([(position[1] & 128) + 2*((40-len(text))//2)])


def encode(item, text):
    data = text.encode("ascii")
    if item.get("high_bit"):
        return data[:-1] + bytes([data[-1] | 128])
    return data + bytes([item["terminator"]])


def artifact_rows(blocks):
    return sorted((i for b in blocks for i in b["items"] if i.get("artifact_row")),
                  key=lambda i: i["offset"])


def pack_artifacts(blocks, original, rom, cursor, write):
    """A tabela tem 17 ponteiros, com três entradas para o Ovo Negro."""
    rows = artifact_rows(blocks)
    if not rows:
        return cursor, 0
    by_offset = {item["offset"]: item for item in rows}
    targets = {}
    visited = set()
    refs = 0
    for ref in range(0x76658, 0x7669c, 4):
        address = original[ref:ref+4]
        start = int.from_bytes(address, "big")
        if start not in targets:
            targets[start] = cursor
            data = bytearray()
            pos = start
            while pos < 0x76833:
                if original[pos] == 0:
                    data.append(0)
                    pos += 1
                    continue
                item = by_offset.get(pos)
                if item is None or pos in visited:
                    raise ValueError(f"Linha de artefato ausente ou sobreposta em {pos:06X}.")
                visited.add(pos)
                old = encode(item, item["english"])
                if original[pos:pos+len(old)] != old:
                    raise ValueError(f"Descrição de artefato divergente em {pos:06X}.")
                data.extend(encode(item, item["portuguese"]))
                pos += len(old)
                if item.get("high_bit"):
                    break
            if not data or not data[-1] & 128 or cursor+len(data) > len(rom):
                raise ValueError(f"Descrição de artefato inválida em {start:06X}.")
            rom[cursor:cursor+len(data)] = data
            cursor = (cursor+len(data)+1) & ~1
        write(ref, address, targets[start].to_bytes(4, "big"))
        refs += 1
    if len(visited) != len(rows):
        raise ValueError("Há linhas de artefato sem referência.")
    return cursor, refs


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
                if item.get("center"):
                    control = centered(control, pt)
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
            if item.get("artifact_row"):
                moved += int(pt != en)
                kept += int(pt == en)
                continue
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
                target, width = MENU_SLOTS.get(off, (off, len(en)))
                padded = pt.rjust(width, pad) if item.get("high_bit") else pt.ljust(width, pad)
                data = encode(item, padded)
                if item.get("center"):
                    ctrl = original[off-2:off]
                    # O próximo par de coordenadas vem logo após o FF.
                    # Manter a largura evita antecipar o fim da sequência.
                    left = min((40-len(pt))//2, 40-width)
                    write(off-2, ctrl, ctrl[:1] + bytes([(ctrl[1] & 128) | 2*left]))
                    data = encode(item, (" " * ((40-len(pt))//2-left) + pt).ljust(width))
                if item.get("independent"):
                    data = encode(item, pt).ljust(len(old), b"\xff")
                write(target, original[target:target+len(data)], data)
                if off in (0x320f0, 0x32a5c):
                    # As ruínas compartilham sequências de três registros.
                    # A primeira começa depois de um ponteiro. As demais
                    # começam na quebra r, e não na letra seguinte.
                    base = 0x32056 if off == 0x320f0 else 0x3208e
                    before_breaks = [k for k, ch in enumerate(en) if ch == "r"]
                    after_breaks = [k for k, ch in enumerate(pt) if ch == "r"]
                    for n, (before, after) in enumerate(zip(before_breaks, after_breaks)):
                        ref = base + 4*n
                        write(ref, (off+before).to_bytes(4, "big"), (off+after).to_bytes(4, "big"))
                        pointers += 1
                if off == 0x768e7:
                    # DIS + ARMED. virou IN + ATIVAS.
                    write(0xf682, (off+3).to_bytes(4, "big"), (off+2).to_bytes(4, "big"))
                    pointers += 1
                if off == 0x1f417:
                    # Cada assunto após a quebra tem ponteiro próprio na tabela.
                    for n, (before, after) in enumerate(zip(en.split("r")[:-1], pt.split("r")[:-1])):
                        ref = 0x1f44a + n*4
                        write(ref, off.to_bytes(4, "big"), target.to_bytes(4, "big"))
                        off += len(before)+1
                        target += len(after)+1
                        pointers += 1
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
    cursor, artifact_refs = pack_artifacts(blocks, original, rom, cursor, write)
    pointers += artifact_refs
    graphics.apply(rom, original, cursor, write)
    # A instrução de pouso divide a área com a tabela de desenho da grade.
    if (rom[0x19356:0x1935a] != original[0x19356:0x1935a]
            or rom[0x1970b:0x1972b] != original[0x1970b:0x1972b]):
        raise ValueError("A instrução ou a borda do mapa de pouso foi deslocada.")
    # Mesmo ajuste de inicialização da versão anterior, antes da soma final.
    write(0xFFFD0, b"\x66\x02", b"\x4e\x71")
    import credito
    credito.aplicar(rom, 0x110000)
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
