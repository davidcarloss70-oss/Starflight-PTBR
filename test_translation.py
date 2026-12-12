"""Execute com python -m unittest -v. Os testes de integração usam a cópia local."""
import json
import re
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import compiler as c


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
                if mode == "compact":
                    if item["references"]:
                        ref = int(item["references"][0], 16)
                        pos = int.from_bytes(out[ref:ref+4], "big")
                    row = bytes(item["ctrl_bytes"]) + pt.encode() + b"\xff"
                    self.assertEqual(out[pos:pos+len(row)], row, key)
                    pos += len(row)
                elif pt == en:
                    self.assertEqual(original[off:off+len(old)], out[off:off+len(old)], key)
                elif mode == "fixed":
                    raw = out[off:off+len(old)]
                    if item.get("high_bit"):
                        self.assertTrue(raw[-1] & 128)
                        self.assertEqual(raw[:-1] + bytes([raw[-1] & 127]), pt.encode(), key)
                    else:
                        self.assertEqual(raw[-1], old[-1], key)
                        self.assertTrue(raw.startswith(pt.encode()), key)
                else:
                    for ptr in item["references"]:
                        ref = int(ptr, 16)
                        pos = int.from_bytes(out[ref:ref+4], "big")
                        self.assertGreaterEqual(pos, c.SIZE)
                        self.assertEqual(pos % 2, 0)
                        self.assertEqual(out[pos:pos+len(pt)+1], c.encode(item, pt), key)
            if block.get("relocate_compact"):
                self.assertEqual(out[pos], 255)
        self.assertEqual(original[0x1970b:0x1972b], out[0x1970b:0x1972b])
        self.assertEqual(original[0x1be8c:0x1be90], out[0x1be8c:0x1be90])


if __name__ == "__main__":
    unittest.main()
