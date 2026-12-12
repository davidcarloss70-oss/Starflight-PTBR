"""Execute com python -m unittest -v. Os testes de integração usam a cópia local."""
import json
import re
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import compiler as c
import graphics
from make_patch import apply_patch


class Catalog(unittest.TestCase):
    def setUp(self):
        self.blocks = json.loads(c.JSON_INPUT.read_text("utf-8"))
        self.items = {i["offset"]: i for b in self.blocks for i in b["items"]}

    def test_catalog(self):
        self.assertEqual(len(self.items), sum(len(b["items"]) for b in self.blocks))
        for block in self.blocks:
            for item in block["items"]:
                en, pt = item["english"], item["portuguese"]
                c.validate(item, c.policy(block, item), pt)
                # Coordenadas planetárias e de sistemas, sem confundir com valores monetários.
                coords = r"\b\d{1,3}[NS] X \d{1,3}[EW]\b|\b\d{1,3},\s?\d{1,3}\b"
                def locations(s):
                    s = re.sub(r"\b(?:50,000|100,000|500,000|699,000,000|13,000|2,000|10,000)\b", "", s)
                    return sorted(x.replace(" ", "") for x in re.findall(coords, s))
                self.assertEqual(locations(en), locations(pt), item["offset_hex"])

    def test_reject_invalid_edits(self):
        item = self.items[0x196FA]
        for text in ["X" * 18, "POUSÁR", "A\nB", "", "a"]:
            with self.assertRaises(ValueError):
                c.validate(item, "fixed", text)
        cap = next(i for i in self.items.values() if "*" in i["english"] and "^" in i["english"])
        with self.assertRaises(ValueError):
            c.validate(cap, "move", cap["portuguese"].replace("*", ""))

    def test_wrong_rom_preserves_previous_output(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "original.bin"
            result = Path(folder) / "saida.bin"
            result.write_bytes(b"OK")
            with patch.object(c, "source_file", return_value=source), patch.object(c, "ROM_OUTPUT", result):
                for data in [b"", bytes(c.SIZE)]:
                    source.write_bytes(data)
                    with self.assertRaises(ValueError):
                        c.compile_rom()
                    self.assertEqual(result.read_bytes(), b"OK")

    def test_lzss(self):
        for data in (b"ABCDEFG", b"ABC"*1840, bytes(range(256))*22):
            packed = graphics.pack(data)
            self.assertEqual(graphics.unpack(packed, 0), (data, len(packed)))

    def test_campaign_messages(self):
        try:
            source = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        out = c.build(source, self.blocks, lambda _: None)
        subjects = self.items[0x1f417]["portuguese"].split("r")
        self.assertEqual(len(subjects), 5)
        for n, text in enumerate(subjects[:4]):
            target = struct.unpack_from(">I", out, 0x1f44a+n*4)[0]
            self.assertEqual(out[target:target+len(text)+1], (text+"r").encode())
        self.assertEqual(out[0x1f38e:0x1f398].strip(), b"DECLARAR")
        # As 7 sequências precisam chegar ao FF duplo, sem perder a segunda linha.
        for n in range(7):
            pos = struct.unpack_from(">I", out, 0x387bc+4*n)[0]
            for _ in range(1 if n == 4 else 2):
                expected = self.items[pos+2]["portuguese"].encode()
                stop = out.index(255, pos+2)
                self.assertEqual(out[pos+2:stop].strip(), expected)
                pos = stop+1
            self.assertEqual(out[pos], 255)

    def test_ruins_and_sensor(self):
        try:
            source = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        out = c.build(source, self.blocks, lambda _: None)
        expected = []
        for a in sorted(a for a in self.items if 0x320f0 <= a <= 0x34774):
            entry = self.items[a]["portuguese"].removeprefix("Gt")
            expected.append(entry)
            if a in (0x320f0, 0x32a5c):
                expected.extend(entry[n:] for n, ch in enumerate(entry) if ch == "r")
        self.assertEqual(len(expected), 40)
        for n, s in enumerate(expected, 1):
            pos = struct.unpack_from(">I", out, 0x3204e+4*n)[0]
            self.assertEqual(out[pos:out.index(255, pos)].rstrip(), s.rstrip().encode(), n)
        for ref, word in [(0xf678, b"INATIVAS."), (0xf682, b"ATIVAS.")]:
            pos = struct.unpack_from(">I", out, ref)[0]
            self.assertEqual(out[pos:out.index(255, pos)], word)

    def test_artifact_panels(self):
        try:
            source = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        out = c.build(source, self.blocks, lambda _: None)
        seen = set()
        for ref in range(0x76658, 0x7669c, 4):
            old = struct.unpack_from(">I", source, ref)[0]
            pos = struct.unpack_from(">I", out, ref)[0]
            self.assertGreaterEqual(pos, c.SIZE)
            start = pos
            while pos < start+80:
                if source[old] == 0:
                    self.assertEqual(out[pos], 0)
                    old += 1
                    pos += 1
                    continue
                item = self.items[old]
                seen.add(old)
                data = c.encode(item, item["portuguese"])
                self.assertEqual(data, out[pos:pos+len(data)])
                pos += len(data)
                old += len(c.encode(item, item["english"]))
                if data[-1] & 128:
                    break
            else:
                self.fail(f"Descrição sem terminador em {start:06X}")
        self.assertEqual(len(seen), len(c.artifact_rows(self.blocks)))

    def test_menu_boundaries(self):
        slots = sorted(c.MENU_SLOTS)
        for off, next_off in zip(slots[::2], slots[1::2]):
            first, second = self.items[off], self.items[next_off]
            pos, width = c.MENU_SLOTS[off]
            cut, size = c.MENU_SLOTS[next_off]
            self.assertEqual(pos, off)
            self.assertEqual(pos+width+1, cut)
            self.assertEqual(cut+size, next_off+len(second["english"]))
            self.assertFalse(second["references"])
            self.assertEqual(first["terminator"], 0)
        with self.assertRaises(ValueError):
            c.validate(self.items[0x70f96], "fixed", "  INVENT.")
        with self.assertRaises(ValueError):
            c.validate(self.items[0x1f417], "fixed", "TEXTOrrrASSUNTOr")

    def test_map_guard(self):
        try:
            source = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        block = next(b for b in self.blocks if self.items[0x196fa] in b["items"])
        block["keep_in_place"] = False
        with self.assertRaisesRegex(ValueError, "mapa de pouso"):
            c.build(source, self.blocks, lambda _: None)

    def test_graphics_and_patch(self):
        try:
            source = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        out = c.build(source, self.blocks, lambda _: None)
        ips = c.BASE / "Starflight-PTBR-v1.1.ips"
        self.assertEqual(apply_patch(source, ips.read_bytes()), out)
        for bank, layout, refs, maps, titles, buttons in graphics.SCREENS:
            old_bank = graphics.unpack(source, bank)[0]
            old_map = graphics.unpack(source, layout)[0]
            width = len(titles)*40
            allowed = {y*width + x + n for x, y, _ in buttons for n in range(6)}
            for page, (en, pt) in enumerate(titles):
                allowed.update(y*width + page*40 + 4 + n for y in range(3)
                               for n in range(2*max(len(en), len(pt))))
            for ref, addr in zip(refs, maps):
                new_bank = int.from_bytes(out[ref:ref+4], "big")
                new_map = int.from_bytes(out[addr:addr+4], "big") - 4
                self.assertGreaterEqual(min(new_bank, new_map), c.SIZE)
                tiles = graphics.unpack(out, new_bank)[0]
                grid = graphics.unpack(out, new_map)[0]
                self.assertEqual(len(tiles), int.from_bytes(out[ref+10:ref+12], "big"))
                self.assertEqual(len(grid), len(old_map))
                for i, (cell,) in enumerate(struct.iter_unpack(">H", grid)):
                    off = (cell & 2047)*32
                    self.assertLess(off, len(tiles))
                    if i not in allowed:
                        self.assertEqual(grid[2*i:2*i+2], old_map[2*i:2*i+2])
                        self.assertEqual(tiles[off:off+32], old_bank[off:off+32])
        self.assertEqual(out[0xb9f90:0xb9fcc], source[0xb9f90:0xb9fcc])
        self.assertEqual(out[0xb9fcc+64:0xba10c], source[0xb9fcc+64:0xba10c])

    def test_rom_layout(self):
        try:
            original = c.source_file().read_bytes()
        except ValueError:
            self.skipTest("ROM local ausente")
        out = c.build(original, self.blocks, lambda _: None)
        self.assertEqual(len(out), 2*c.SIZE)
        self.assertEqual(original[0x1a0:0x1a8], out[0x1a0:0x1a8])
        self.assertEqual(int.from_bytes(out[0x18e:0x190], "big"),
                         sum(struct.unpack(f">{(c.SIZE-512)//2}H", out[512:c.SIZE])) & 65535)
        for block in self.blocks:
            for item in block["items"]:
                off = item["offset"]
                en, pt = item["english"], item["portuguese"]
                key = item["offset_hex"]
                old = c.encode(item, en)
                self.assertEqual(original[off:off+len(old)], old, key)
                mode = c.policy(block, item)
                if item.get("artifact_row"):
                    self.assertEqual(out[off:off+len(old)], old)
                elif mode == "compact":
                    if item["references"]:
                        ref = int(item["references"][0], 16)
                        pos = int.from_bytes(out[ref:ref+4], "big")
                    ctrl = bytes(item["ctrl_bytes"])
                    if item.get("center"):
                        ctrl = c.centered(ctrl, pt)
                    row = ctrl + pt.encode() + b"\xff"
                    self.assertEqual(out[pos:pos+len(row)], row, key)
                    pos += len(row)
                elif pt == en:
                    self.assertEqual(original[off:off+len(old)], out[off:off+len(old)], key)
                elif mode == "fixed":
                    target, width = c.MENU_SLOTS.get(off, (off, len(en)))
                    raw = out[target:target+width+int(not item.get("high_bit"))]
                    if item.get("high_bit"):
                        self.assertTrue(raw[-1] & 128)
                        self.assertEqual(raw[:-1] + bytes([raw[-1] & 127]), pt.encode(), key)
                    else:
                        self.assertEqual(raw[-1], old[-1], key)
                        if item.get("center"):
                            self.assertEqual(raw[:-1].strip(), pt.encode(), key)
                            x = (out[off-1] & 127)//2 + len(raw) - len(raw.lstrip())
                            self.assertEqual(x, (40-len(pt))//2)
                        else:
                            self.assertTrue(raw.startswith(pt.encode()), key)
                else:
                    for ptr in item["references"]:
                        ref = int(ptr, 16)
                        pos = int.from_bytes(out[ref:ref+4], "big")
                        self.assertGreaterEqual(pos, c.SIZE)
                        self.assertEqual(pos % 2, 0)
                        expected = c.encode(item, pt)
                        self.assertEqual(out[pos:pos+len(expected)], expected, key)
            if block.get("relocate_compact"):
                self.assertEqual(out[pos], 255)
        self.assertEqual(original[0x1970b:0x1972b], out[0x1970b:0x1972b])
        self.assertEqual(original[0x1be8c:0x1be90], out[0x1be8c:0x1be90])


if __name__ == "__main__":
    unittest.main()
