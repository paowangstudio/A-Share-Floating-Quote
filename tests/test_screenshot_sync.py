import unittest
from stock_floater.ocr_import import _number,parse,plan,Evidence

class ScreenshotTests(unittest.TestCase):
    def table(self, header="成本/现价", top="51.103", bottom="61.940"):
        w=[(40,20,"市值",20),(300,20,"持仓/可用",20),(550,20,header,20),
           (120,90,"测试股份",26),(400,90,"3400",25),(630,90,top,26),
           (120,145,"210,596.00",20),(400,145,"0",20),(630,145,bottom,20)]
        return parse(w,1000,w)[0]

    def test_reversed_header(self):
        self.assertEqual(self.table(),self.table("现价/成本","61.940","51.103"))
        self.assertEqual(self.table()[0][2:],("3400","51.103"))

    def test_units_and_decimal(self):
        self.assertEqual(_number("51,103",True),"51.103")
        self.assertFalse(_number("47.97万"))
        self.assertFalse(self.table(top="51103")[0][3])

    def test_no_currency_or_negative_cost_conversion(self):
        for cost in ("HK$51.103","-51.103"):
            fields,proof=self.table(top=cost)
            self.assertTrue(proof.issue)
            with self.assertRaises(ValueError):
                plan([],["测试股份","600000","3400","51.103"],proof)

    def test_inconsistent_value(self):
        with self.assertRaises(ValueError):
            plan([],["测试股份","600000","3400","51.103"],Evidence("61.940","12"))
