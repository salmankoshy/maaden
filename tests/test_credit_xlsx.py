"""Evaluates the workbook's formulas with a small Python evaluator and compares to src/credit.py.
This checks formula logic and references; it is not a spreadsheet-engine recalculation."""
import re

import numpy as np
import pytest
from openpyxl import load_workbook

from src import credit, credit_mc, credit_xlsx
from src.report_utils import load_items

REF = re.compile(r"(?:(\w+)!)?\$?\b([A-Z]{1,2})\$?(\d+)\b(?::\$?([A-Z]{1,2})\$?(\d+))?")


class Evaluator:
    def __init__(self, wb):
        self.wb, self.cache = wb, {}

    def get(self, sheet, col, row):
        key = (sheet, col, row)
        if key not in self.cache:
            v = self.wb[sheet][f"{col}{row}"].value
            self.cache[key] = self.formula(v, sheet) if isinstance(v, str) and v.startswith("=") else v
        return self.cache[key]

    def formula(self, text, sheet):
        def sub(m):
            s = m[1] or sheet
            if m[4]:
                return "[" + ",".join(repr(self.get(s, m[2], r)) for r in range(int(m[3]), int(m[5]) + 1)) + "]"
            return repr(self.get(s, m[2], int(m[3])))
        env = {"MAX": max, "SUM": sum, "IF": lambda c, a, b: a if c else b}
        return eval(REF.sub(sub, text[1:]), {"__builtins__": {}}, env)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    inp = credit.load_inputs()
    path = tmp_path_factory.mktemp("x") / "m.xlsx"
    model = credit_mc.load_model()
    _, E = credit_mc.make_paths(inp, model, n_paths=200)
    plain = tmp_path_factory.mktemp("y") / "plain.xlsx"
    args = (inp, credit.breakeven_table(inp), credit.funding_gap_table(inp), credit_mc.capex_table(E, inp, model))
    credit_xlsx.build(plain, *args)
    credit_xlsx.build(path, *args, load_items())
    return inp, load_workbook(path), load_workbook(plain)


def test_metrics_formulas_match_python(built):
    inp, wb, _ = built
    ev, m = Evaluator(wb), credit.metrics(inp)
    py = {**{k: v for k, v in m.items() if not isinstance(v, dict)},
          **{f"ebitda_cushion_{k}": v for k, v in m["ebitda_cushion"].items()}}
    names = {wb["Metrics"][f"A{i}"].value: i for i in range(3, wb["Metrics"].max_row + 1)}
    assert set(names) == set(py)
    for k, i in names.items():
        assert ev.get("Metrics", "B", i) == pytest.approx(py[k], abs=0.01), k


@pytest.mark.parametrize("capex", [None, 9000.0, 21000.0])
def test_waterfall_formulas_match_python(built, capex):
    inp, wb, _ = built
    c = inp["capex_guidance"] if capex is None else capex
    wb["Waterfall"][credit_xlsx.CAPEX_CELL].value = c
    ev = Evaluator(wb)
    w = credit.waterfall(inp["ebitda"], c, inp)
    rows = {wb["Waterfall"][f"A{i}"].value: i for i in range(7, 16)}
    py = {"Interest": w["interest"], "Tax": w["tax"], "FCF": w["fcf"], "Gross debt": w["D"][1:], "Leverage (x)": w["L"]}
    for name, arr in py.items():
        got = [ev.get("Waterfall", col, rows[name]) for col in "CDEFG"]
        np.testing.assert_allclose(got, arr, atol=0.01, err_msg=name)
    wb["Waterfall"][credit_xlsx.CAPEX_CELL].value = inp["capex_guidance"]


def test_maturities_sum_to_principal(built):
    inp, wb, _ = built
    ev = Evaluator(wb)
    assert ev.get("Maturities", "B", 9) == pytest.approx(inp["principal"], abs=0.01)
    assert ev.get("Maturities", "C", 7) == pytest.approx(0.2343, abs=0.0001)


def test_sheet_contract(built):
    inp, wb, _ = built
    assert wb.sheetnames[:5] == ["Inputs", "Metrics", "Waterfall", "Breakeven", "Maturities"]
    ws = wb["Waterfall"]
    assert ws[credit_xlsx.CAPEX_CELL].value == inp["capex_guidance"]
    assert ws[credit_xlsx.CAPEX_CELL].fill.fgColor.rgb.endswith("FFFF00")
    assert ws["C3"].value == credit_xlsx.CAPEX_LABEL
    src = [str(r[4].value) for r in wb["Inputs"].iter_rows(min_row=3)]
    assert not any("PLACEHOLDER" in s for s in src)
    assert "ANALYST" in src
    assert "Python" in wb["Breakeven"]["A1"].value


def test_only_known_functions(built):
    _, wb, _ = built
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    assert set(re.findall(r"([A-Z]+)\(", c.value)) <= {"MAX", "SUM", "IF"}, c.coordinate


@pytest.mark.parametrize("capex", [None, 21000.0])
def test_funding_sheet_formulas_match_python(built, capex):
    inp, wb, _ = built
    c = inp["capex_guidance"] if capex is None else capex
    wb["Waterfall"][credit_xlsx.CAPEX_CELL].value = c
    ev = Evaluator(wb)
    gap = credit.funding_gap(credit.waterfall(inp["ebitda"], c, inp)["D"], inp)
    got = [ev.get("Funding gap", col, 4) for col in "BCDEF"]
    np.testing.assert_allclose(got, gap["cumulative_deficit"], atol=0.01)
    assert [ev.get("Funding gap", col, 7) == "GAP" for col in "BCDEF"] == gap["by_year"].tolist()
    wb["Waterfall"][credit_xlsx.CAPEX_CELL].value = inp["capex_guidance"]


def test_value_sheets_added_after_unchanged_formula_sheets(built):
    _, wb, plain = built
    assert wb.sheetnames == plain.sheetnames + ["Policies", "Frontier"]
    for name in plain.sheetnames:
        a = [[c.value for c in row] for row in plain[name].iter_rows()]
        b = [[c.value for c in row] for row in wb[name].iter_rows()]
        assert a == b, name


def test_value_sheets_hold_values_and_match_json(built):
    _, wb, _ = built
    for name in ("Policies", "Frontier"):
        ws = wb[name]
        assert "not live" in ws["A1"].value
        assert not any(isinstance(c.value, str) and c.value.startswith("=") for row in ws.iter_rows() for c in row)
    q12 = load_items()["q12_optimize"]
    ws = wb["Frontier"]
    first = q12["frontier"][0]
    assert ws["A6"].value == first["config"]
    want = first[f"gbm_{q12['limits_shown'][0]}"]
    assert ws["B6"].value == (credit_xlsx.INFEASIBLE if want is None else want)
    q7 = [r for r in load_items()["q7_collar"]["gbm"]["rows"] if r["ratio"] > 0][0]
    assert wb["Policies"]["C6"].value == q7["p"] and wb["Policies"]["A6"].value == q7["capex"]
