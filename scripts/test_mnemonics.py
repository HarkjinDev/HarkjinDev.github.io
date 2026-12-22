import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
from gen_mem import extract_mnemonics, mnemonics_in
from validate_subnotes import check_cards, topic_mnemonics


class MnemonicTests(unittest.TestCase):
    def test_text(self):
        long_name = "착방업정이 / 경프계 / 전벤정검 / 현업정검 / 아연작검 / 계분예제평"
        text = f"<SSAA/FAFA> <IC/ICM/IM> 〈한A2〉 ＜직연집＞ <태라단 / 태단 / 태세단> < {long_name} >"
        self.assertEqual(list(mnemonics_in(text)), [
            "<SSAA/FAFA>", "<IC/ICM/IM>", "<한A2>", "<직연집>", "<태라단 / 태단 / 태세단>", f"<{long_name}>"])
        self.assertEqual(list(mnemonics_in("<" + "가" * 60 + ">")), ["<" + "가" * 60 + ">"])

    def test_non_mnemonics(self):
        for text in ["&·<·>·", "μ < μ0), 우측(μ > μ0", "x < y > z", "a < 10 > b", "<--->"]:
            self.assertEqual(list(mnemonics_in(text)), [])

    def test_markup(self):
        body = """<body><h3>테스트</h3><p>&lt;SSAA/<b>FAFA&gt;</b> &lt;가나다&gt; &lt;가나다&gt;</p>
          <code>&lt;code&gt;</code><span data-tex="inline">&lt;math&gt;</span>
          <table><tr><td>&lt;가</td><td>나&gt;</td></tr></table></body>"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.html"
            path.write_text(body, encoding="utf-8")
            self.assertEqual(extract_mnemonics(path), [("테스트", "<SSAA/FAFA>"), ("테스트", "<가나다>")])
        self.assertEqual(topic_mnemonics(BeautifulSoup(body, "html.parser").body), {"<SSAA/FAFA>", "<가나다>"})

    def test_card_integrity(self):
        card = dict(fname="nw", domain="NW", topic="TCP", mnemonic="<SSAA/FAFA>")
        expected = {("nw", "NW", "TCP", "<SSAA/FAFA>")}
        check_cards(expected, [card])
        for cards in [[], [card, card], [dict(card, mnemonic="<·>")], [dict(card, topic="UDP")]]:
            with self.assertRaises(ValueError):
                check_cards(expected, cards)


if __name__ == "__main__":
    unittest.main()
