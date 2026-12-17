"""Check decision coverage and reject common invalid inputs."""
import json
import unittest
from build import HERE, generate

class SourcingReview(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((HERE/"selection.json").read_text())
        self.items = {r["refs"][0]:r for r in self.doc["changes"]}

    def rejected(self, phrase):
        with self.assertRaisesRegex(ValueError, phrase):
            generate(self.doc)

    def test_replay(self):
        for name, data in generate(self.doc).items():
            self.assertEqual((HERE/name).read_bytes(), data.encode())

    def test_wrong_release(self):
        self.doc["base"] = "older"
        self.rejected("wrong revision")

    def test_partial_group(self):
        self.items["U101"]["refs"].remove("U1103")
        self.rejected("partial MPN")

    def test_owner_migration(self):
        self.items["C407"]["refs"].append("U401")
        self.rejected("partial MPN")

    def test_no_summing_or_counting_a_different_grade(self):
        x = self.items["U121"]
        x["other_leads"] = [{"mpn":x["mpn"],"stock":80},{"mpn":"LM5164DDAT","stock":8500}]
        self.rejected("insufficient unpooled")

    def test_wrong_recovery(self):
        self.items["U101"].update(action="substitute",mpn="LTC4367HMS8-1#TRPBF")
        self.rejected("protected identity")

    def test_wrong_excitation_decade(self):
        self.items["R1404"]["mpn"]="CPF0603B14K3E1"
        self.rejected("excitation identity")

    def test_polarity(self):
        self.items["D103"]["mpn"],self.items["D1101"]["mpn"]="SMCJ24CA","SMCJ24A"
        self.rejected("TVS direction")

    def test_47_is_not_68(self):
        self.items["L151"]["mpn"]="XGL6030-472MEC"
        self.rejected("inductance")

    def test_missing_line(self):
        self.doc["changes"].pop()
        self.rejected("findings coverage")

if __name__ == "__main__":
    unittest.main()
