"""
run_tests.py - Automatic Test Runner for Vole Machine Simulator (Role C)

Kullanim:
    python tests/run_tests.py              # Tum birim + program testlerini calistirir
    python tests/run_tests.py --unit-only  # Sadece float8.py birim testlerini calistirir
    python tests/run_tests.py --semantic   # Bosluk/baslik format farklarini esnek karsilastirir
    python tests/run_tests.py --report     # tests/TEST_REPORT.md dosyasini otomatik uretir
"""

from __future__ import annotations

import argparse
import ast
import difflib
import re
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TESTS_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import float8  # noqa: E402


class TestFloat8Module(unittest.TestCase):
    """float8.py icin kapsamli bit duzeyi birim testleri."""

    def test_decode_textbook_examples(self) -> None:
        # 2.5 = 0 110 1010 (0x6A): sign=0, exp=6-4=2, mant=10 (0b1010)
        self.assertEqual(float8.decode_fields(0x6A), (0, 2, 0b1010))
        # 0.125 = 0 010 1000 (0x28): sign=0, exp=2-4=-2, mant=8 (0b1000)
        self.assertEqual(float8.decode_fields(0x28), (0, -2, 0b1000))
        # -0.9375 = 1 100 1111 (0xCF): sign=1, exp=4-4=0, mant=15 (0b1111)
        self.assertEqual(float8.decode_fields(0xCF), (1, 0, 0b1111))
        # 0 = 0 000 0000 (0x00)
        self.assertEqual(float8.decode_fields(0x00), (0, -4, 0))

    def test_encode_normalization_and_zero(self) -> None:
        self.assertEqual(float8.encode_fields(0, 2, 0b1010), 0x6A)
        # Unnormalized mantissa 0b0100 at exp=0 -> 0.25 -> normalized 0b1000 at exp=-1 -> 0x38
        self.assertEqual(float8.encode_fields(0, 0, 0b0100), 0x38)
        # Zero mantissa with any sign/exponent -> always 0x00
        self.assertEqual(float8.encode_fields(1, 3, 0), 0x00)
        self.assertEqual(float8.encode_fields(0, 0, 0), 0x00)

    def test_textbook_truncation_never_rounded(self) -> None:
        # Brookshear Kural 6: 2.5 (0x6A) + 0.125 (0x28) = 2.5 (0x6A)
        self.assertEqual(float8.add_float8(0x6A, 0x28), 0x6A)
        # 2.5 (0x6A) + 0.375 (0x3C) = 2.875 -> yuvarlansa 3.0 (0x6C) olurdu, kirpilinca 2.75 (0x6B)
        self.assertEqual(float8.add_float8(0x6A, 0x3C), 0x6B)
        # Negatif sayilarda da kirpma (sifira dogru mantissa kirpmasi): -2.5 + (-0.375) = -2.75 (0xEB)
        self.assertEqual(float8.add_float8(0xEA, 0xBC), 0xEB)

    def test_standard_additions(self) -> None:
        # 1.5 (0x5C) + 1.25 (0x5A) = 2.75 (0x6B)
        self.assertEqual(float8.add_float8(0x5C, 0x5A), 0x6B)
        # 0.5 (0x48) + 0.5 (0x48) = 1.0 (0x58)
        self.assertEqual(float8.add_float8(0x48, 0x48), 0x58)
        # 0 + x = x ve x + 0 = x
        self.assertEqual(float8.add_float8(0x00, 0x6A), 0x6A)
        self.assertEqual(float8.add_float8(0xEA, 0x00), 0xEA)

    def test_signed_cancellation_and_left_shift_normalization(self) -> None:
        # 1.0 (0x58) + (-0.9375) (0xCF) = +0.0625 (0x18)
        self.assertEqual(float8.add_float8(0x58, 0xCF), 0x18)
        # 0.9375 (0x4F) + (-1.0) (0xD8) = -0.0625 (0x98)
        self.assertEqual(float8.add_float8(0x4F, 0xD8), 0x98)
        # x + (-x) = 0x00 (asla 0x80 olmamali)
        self.assertEqual(float8.add_float8(0x6A, 0xEA), 0x00)
        self.assertEqual(float8.add_float8(0x7F, 0xFF), 0x00)

    def test_underflow_to_zero(self) -> None:
        # 9/256 (0x09) + (-8/256) (0x88) = 1/256 = 0.1000_2 * 2^(-7) -> us -7 < -4 -> 0x00
        self.assertEqual(float8.add_float8(0x09, 0x88), 0x00)
        # Negatif underflow da 0x00 donmeli: -9/256 (0x89) + 8/256 (0x08) = -1/256 -> 0x00
        self.assertEqual(float8.add_float8(0x89, 0x08), 0x00)
        # En kucuk pozitif normalize sayi korunmali: 9/256 (0x09) + (-1/256 = 0x81) = 8/256 = 1/32 (0x08)
        self.assertEqual(float8.add_float8(0x09, 0x81), 0x08)

    def test_upper_boundary_and_overflow(self) -> None:
        # 3.75 (0x6F) + 3.75 (0x6F) = 7.5 (0x7F, max pozitif)
        self.assertEqual(float8.add_float8(0x6F, 0x6F), 0x7F)
        # -3.75 (0xEF) + (-3.75) (0xEF) = -7.5 (0xFF, min negatif)
        self.assertEqual(float8.add_float8(0xEF, 0xEF), 0xFF)
        # Kritik sinir: 7.5 (0x7F) + 0.25 (0x38) = 7.75 = 0.11111_2 * 2^3 -> kirpilinca 7.5 (0x7F), OVERFLOW YOK!
        self.assertEqual(float8.add_float8(0x7F, 0x38), 0x7F)
        # 7.5 (0x7F) + 0.5 (0x48) = 8.0 = 0.1000_2 * 2^4 -> us 4 > 3 -> FLOAT OVERFLOW!
        with self.assertRaises(float8.FloatOverflowError):
            float8.add_float8(0x7F, 0x48)
        # 4.0 (0x78) + 4.0 (0x78) = 8.0 -> FLOAT OVERFLOW!
        with self.assertRaises(float8.FloatOverflowError):
            float8.add_float8(0x78, 0x78)
        # Overflow kontrolu
        with self.assertRaises(OverflowError):
            float8.add_float8(0xF8, 0xF8)

    def test_to_float_printing_helper(self) -> None:
        self.assertEqual(float8.to_float(0x00), 0.0)
        self.assertEqual(float8.to_float(0x80), 0.0)  # mantissa 0 ise -0.0 degil 0.0
        self.assertEqual(float8.to_float(0x6A), 2.5)
        self.assertEqual(float8.to_float(0x28), 0.125)
        self.assertEqual(float8.to_float(0xCF), -0.9375)
        self.assertEqual(float8.to_float(0x7F), 7.5)
        self.assertEqual(float8.to_float(0xFF), -7.5)
        self.assertEqual(float8.to_float(0x08), 0.03125)

    def test_technical_constraint_no_python_float_in_opcode6(self) -> None:
        """
        Teknik kisit kontrolu: decode_fields, encode_fields, _bit_length ve add_float8
        icinde Python float(), float sabiti, '/' bolmesi veya '**' us alma KULLANILAMAZ.
        """
        source = Path(float8.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        restricted_funcs = {"bit_length", "decode_fields", "encode_fields", "add_float8"}

        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in restricted_funcs:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, float):
                        self.fail(f"{node.name} icinde float sabiti bulundu: {sub.value}")
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "float":
                        self.fail(f"{node.name} icinde float() cagrisi bulundu!")
                    if isinstance(sub, ast.BinOp) and isinstance(sub.op, (ast.Div, ast.Pow)):
                        self.fail(f"{node.name} icinde '/' veya '**' operatoru bulundu!")


def parse_cli_args_from_program(program_path: Path) -> list[str]:
    """Test dosyasinin basindaki '; ARGS: --trace --start 10' yorumunu okur."""
    for line in program_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(";"):
            match = re.match(r"^;\s*ARGS:\s*(.+)$", stripped, re.IGNORECASE)
            if match:
                return match.group(1).split()
        else:
            break
    return []


def extract_semantic_tokens(text: str) -> dict[str, object]:
    """Format farklarindan bagimsiz olarak cikti satirlarini, durma nedenini, PC ve R0..RF degerlerini cikarir."""
    upper = text.upper()
    stop_reason = None
    for candidate in ("FLOAT OVERFLOW", "INVALID INSTRUCTION", "STEP LIMIT REACHED", "HALT"):
        if candidate in upper:
            stop_reason = candidate
            break

    pc_match = re.search(r"PC\s*[=:]\s*([0-9A-F]{2})", upper)
    pc_val = pc_match.group(1) if pc_match else None

    regs: dict[str, str] = {}
    for reg_match in re.finditer(r"\bR([0-9A-F])\s*[=:]\s*([0-9A-F]{2})\b", upper):
        regs[f"R{reg_match.group(1)}"] = reg_match.group(2)

    return {"stop_reason": stop_reason, "pc": pc_val, "registers": regs}


def discover_program_tests() -> list[tuple[Path, Path]]:
    """tests/ klasorundeki (*.txt, *.expected.txt) ciftlerini bulur."""
    pairs: list[tuple[Path, Path]] = []
    for expected_path in sorted(TESTS_DIR.glob("*.expected.txt")):
        base_name = expected_path.name[: -len(".expected.txt")]
        program_path = TESTS_DIR / f"{base_name}.txt"
        if program_path.exists():
            pairs.append((program_path, expected_path))
    return pairs


def run_program_tests(semantic: bool = False) -> tuple[int, int, list[dict[str, str]]]:
    """vole.py mevcutsa tests/ altindaki tum makine dili test programlarini kosturur."""
    vole_py = PROJECT_ROOT / "vole.py"
    pairs = discover_program_tests()
    results: list[dict[str, str]] = []

    if not pairs:
        print("\n[BILGI] tests/ klasorunde *.expected.txt eslesmeli program testi bulunamadi.")
        return 0, 0, results

    if not vole_py.exists():
        print(
            f"\n[ATLANDI] '{vole_py.name}' henuz proje dizininde yok (Rol A & Rol B modulleri bekleniyor)."
        )
        print(f"          Bulunan hazir program testi sayisi: {len(pairs)}")
        for prog, exp in pairs:
            print(f"            - {prog.name}  (beklenen: {exp.name})")
            results.append(
                {
                    "name": prog.name,
                    "status": "SKIPPED (vole.py bekleniyor)",
                    "details": "Rol A/B entegrasyonu sonrasi otomatik kosacak",
                }
            )
        return 0, 0, results

    print(f"\n=== Vole Makine Dili Program Testleri ({len(pairs)} test) ===")
    passed = 0
    failed = 0

    for program_path, expected_path in pairs:
        extra_args = parse_cli_args_from_program(program_path)
        cmd = [sys.executable, str(vole_py), str(program_path), *extra_args]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(PROJECT_ROOT))
        actual = proc.stdout.strip().replace("\r\n", "\n")
        expected = expected_path.read_text(encoding="utf-8").strip().replace("\r\n", "\n")

        if not semantic:
            ok = actual == expected
        else:
            ok = extract_semantic_tokens(actual) == extract_semantic_tokens(expected)

        if ok:
            passed += 1
            print(f"  [PASS] {program_path.name}")
            results.append({"name": program_path.name, "status": "PASS", "details": "Beklenen cikti ile eslesti"})
        else:
            failed += 1
            print(f"  [FAIL] {program_path.name}")
            diff = "\n".join(
                difflib.unified_diff(
                    expected.splitlines(),
                    actual.splitlines(),
                    fromfile=expected_path.name,
                    tofile=f"actual ({program_path.name})",
                    lineterm="",
                )
            )
            print(diff)
            if proc.stderr:
                print(f"  [STDERR]\n{proc.stderr.strip()}")
            results.append({"name": program_path.name, "status": "FAIL", "details": "Cikti farki bulundu"})

    return passed, failed, results


def write_markdown_report(unit_passed: int, unit_total: int, prog_results: list[dict[str, str]]) -> Path:
    """Takim test raporunu (tests/TEST_REPORT.md) uretir."""
    report_path = TESTS_DIR / "TEST_REPORT.md"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        "# Vole Machine Simulator — Otomatik Test Raporu",
        "",
        f"- **Olusturulma Tarihi:** {now}",
        f"- **float8.py Birim Testleri:** {unit_passed}/{unit_total} PASS",
        "",
        "## Makine Dili Test Programlari (`tests/`)",
        "",
        "| Test Dosyasi | Durum | Aciklama |",
        "| :--- | :--- | :--- |",
    ]
    for item in prog_results:
        lines.append(f"| `{item['name']}` | **{item['status']}** | {item['details']} |")

    lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Vole Machine Simulator Test Runner (Role C)")
    parser.add_argument("--unit-only", action="store_true", help="Sadece float8.py birim testlerini calistir")
    parser.add_argument("--semantic", action="store_true", help="Cikti format bosluklarindan bagimsiz karsilastir")
    parser.add_argument("--report", action="store_true", help="tests/TEST_REPORT.md dosyasini olustur")
    args = parser.parse_args()

    print("=== Bolum 1: float8.py Bit Duzeyi Birim Testleri ===")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestFloat8Module)
    runner = unittest.TextTestRunner(verbosity=2)
    unit_result = runner.run(suite)
    unit_total = unit_result.testsRun
    unit_failed = len(unit_result.failures) + len(unit_result.errors)
    unit_passed = unit_total - unit_failed

    prog_failed = 0
    prog_results: list[dict[str, str]] = []
    if not args.unit_only:
        _, prog_failed, prog_results = run_program_tests(semantic=args.semantic)

    if args.report:
        report_file = write_markdown_report(unit_passed, unit_total, prog_results)
        print(f"\n[RAPOR] Test raporu olusturuldu: {report_file}")

    return 0 if (unit_failed == 0 and prog_failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
