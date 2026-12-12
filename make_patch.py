"""Gera o patch IPS local e testa a reconstrução byte por byte."""
import compiler as c
import json


def make_patch(source, target):
    if len(target) != 2*c.SIZE or len(source) != c.SIZE:
        raise ValueError("Tamanhos inesperados")
    patch = bytearray(b"PATCH")
    # Cada diferença no primeiro MiB é uma sequência literal.
    pos = 0
    while pos < len(source):
        if source[pos] == target[pos]:
            pos += 1
            continue
        start = pos
        while pos < len(source) and target[pos] != source[pos] and pos-start < 65535:
            pos += 1
        patch.extend(start.to_bytes(3, "big"))
        patch.extend((pos-start).to_bytes(2, "big"))
        patch.extend(target[start:pos])
    # Na expansão os dados são novos. Codificar a cauda FF por repetição.
    last = len(target.rstrip(b"\xff"))
    while pos < len(target):
        size = min(65535, (last if pos < last else len(target))-pos)
        patch.extend(pos.to_bytes(3, "big"))
        if pos < last:
            patch.extend(size.to_bytes(2, "big"))
            patch.extend(target[pos:pos+size])
        else:
            patch.extend(b"\0\0" + size.to_bytes(2, "big") + b"\xff")
        pos += size
    patch.extend(b"EOF")
    return patch


def apply_patch(source, patch):
    result = bytearray(source)
    pos = 5
    while patch[pos:pos+3] != b"EOF":
        offset = int.from_bytes(patch[pos:pos+3], "big")
        size = int.from_bytes(patch[pos+3:pos+5], "big")
        pos += 5
        if size:
            data = patch[pos:pos+size]
            pos += size
        else:
            data = patch[pos+2:pos+3] * int.from_bytes(patch[pos:pos+2], "big")
            pos += 3
        result[offset:offset+len(data)] = data
    return result


if __name__ == "__main__":
    source = c.source_file().read_bytes()
    target = c.build(source, json.loads(c.JSON_INPUT.read_text(encoding="utf-8")))
    patch = make_patch(source, target)
    if apply_patch(source, patch) != target:
        raise ValueError("Falha na verificação do IPS")
    c.save_atomic(c.BASE / "Starflight-PTBR-v1.1.ips", patch)
    print(f"Patch verificado, {len(patch)} bytes.")
