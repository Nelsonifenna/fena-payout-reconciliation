import subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from import_reports import cents, read_report, reconcile

HERE = Path(__file__).parent

class ImportTests(unittest.TestCase):
    def test_cents(self):
        self.assertEqual(cents("$29.00"), 2900)
        self.assertEqual(cents("(1.00)"), -100)
        self.assertEqual(cents(""), 0)

    def test_sample_fee_discrepancy(self):
        sales = read_report(HERE / "sample/sales.csv")
        payout = read_report(HERE / "sample/payout.csv")
        findings = reconcile(sales, payout)
        kinds = {(f["kind"], f.get("component")) for f in findings}
        self.assertIn(("component", "fees"), kinds)

    def test_fee_refund_swap_is_net_only_trap(self):
        base = {"period": "2026-12", "product": "x", "gross": 10000, "fees": 800,
                "refunds": 500, "tax": 200, "carryover": 0, "payout": 8500}
        swapped = dict(base, fees=900, refunds=400)
        findings = reconcile([base], [swapped])
        self.assertTrue(any(f["kind"] == "net_only_trap" for f in findings))

    def test_cli_sample_exit_1(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "import_reports.py"),
             "--sales", str(HERE / "sample/sales.csv"),
             "--payout", str(HERE / "sample/payout.csv")],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("discrepancies=", result.stdout)

if __name__ == "__main__":
    unittest.main()
