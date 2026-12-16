"""A/B test unit tests. Run: python3 -m pytest tests/test_ab.py"""
from __future__ import annotations

import csv
import json

import pytest

from offerbound_agent import ab


def test_assign_is_stable_and_valid():
    k = "greenhouse#acme#8469122"
    assert ab.assign(k) in ("A", "B")
    assert all(ab.assign(k) == ab.assign(k) for _ in range(5))


def test_assign_is_roughly_fifty_fifty():
    keys = [f"greenhouse#board#{i}" for i in range(2000)]
    share_b = sum(ab.assign(k) == "B" for k in keys) / len(keys)
    assert 0.45 < share_b < 0.55


def test_new_experiment_reshuffles():
    keys = [f"ashby#x#{i}" for i in range(200)]
    same = sum(ab.assign(k, "exp1") == ab.assign(k, "exp2") for k in keys)
    assert 60 < same < 140          # independent splits agree about half the time


@pytest.mark.parametrize("group,outcome", [
    ("Rejected after interview", "interview"), ("In progress", "interview"), ("Offer", "interview"),
    ("Rejected without interview", "rejected"), ("Closed or withdrawn", "withdrawn"),
    ("No response yet", "none"), ("", "none")])
def test_outcome_of_excel_group_names(group, outcome):
    assert ab.outcome_of({"Group": group}) == outcome


@pytest.mark.parametrize("stage,reached,outcome", [
    ("Applied", "Applied", "none"), ("Screen", "Screen", "interview"), ("Offer", "Offer", "interview"),
    ("Rejected", "Interview", "interview"), ("Rejected", "Applied", "rejected"),
    ("Withdrawn", "Applied", "withdrawn")])
def test_outcome_of_save_csv_columns(stage, reached, outcome):
    assert ab.outcome_of({"stage": stage, "reached": reached}) == outcome


def test_real_export_headers_round_trip(tmp_path, capsys):
    """Header row copied from the tracker's Excel export and from its Save CSV."""
    for header, row in [
        (["Group", "Date", "Company", "Role", "Channel", "Stage", "Furthest stage"],
         ["In progress", "2026-12-01", "Acme", "Platform Engineer", "", "Screen", "Screen"]),
        (["date", "company", "role", "channel", "stage", "reached"],
         ["2026-12-01", "Acme", "Platform Engineer", "", "Screen", "Screen"])]:
        csv_path = tmp_path / "t.csv"
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([header, row])
        ap = tmp_path / "a.json"
        ap.write_text(json.dumps([{"company": "Acme", "role": "Platform Engineer", "variant": "B",
                                   "experiment": ab.EXPERIMENT}]))
        ab.main(["report", str(csv_path), "--applied", str(ap)])
        out = json.loads(capsys.readouterr().out)
        assert out["interview"]["B"]["hits"] == 1


def test_join_uses_each_tracker_row_once():
    applied = [{"company": "Acme", "role": "Platform Engineer", "variant": "A", "experiment": ab.EXPERIMENT},
               {"company": "Acme", "role": "Platform Engineer II", "variant": "B", "experiment": ab.EXPERIMENT}]
    rows = [{"Company": "Acme", "Role": "Platform Engineer", "Group": "In progress"}]
    j = ab.join(applied, rows)
    assert sorted(x["outcome"] for x in j) == ["interview", "none"]


def test_withdrawn_is_not_counted():
    joined = [{"variant": "A", "outcome": "withdrawn"}, {"variant": "A", "outcome": "none"},
              {"variant": "B", "outcome": "none"}]
    assert ab.summarize(joined, "replied")["A"]["n"] == 1


def test_join_survives_missing_keys():
    assert ab.join([{"variant": "A", "experiment": ab.EXPERIMENT}], [])[0]["outcome"] == "none"


def test_fisher_known_values():
    # Lady tasting tea: [[3,1],[1,3]] two-sided p = 0.4857
    assert abs(ab.fisher_two_sided(3, 1, 1, 3) - 0.4857) < 1e-3
    assert ab.fisher_two_sided(5, 5, 5, 5) == pytest.approx(1.0)
    assert ab.fisher_two_sided(20, 0, 0, 20) < 1e-6


def _applied(n_a, n_b):
    out = []
    for i in range(n_a):
        out.append({"company": f"Co{i}", "role": "Platform Engineer", "variant": "A", "experiment": ab.EXPERIMENT})
    for i in range(n_b):
        out.append({"company": f"Bo{i}", "role": "Platform Engineer", "variant": "B", "experiment": ab.EXPERIMENT})
    out.append({"company": "Old", "role": "Platform Engineer"})     # before the experiment: ignored
    return out


def test_join_matches_company_and_role():
    applied = [{"company": "Northwind (agency)", "role": "Platform Engineer (Dublin)", "variant": "B",
                "experiment": ab.EXPERIMENT},
               {"company": "Contoso", "role": "SRE", "variant": "A", "experiment": ab.EXPERIMENT},
               {"company": "Old", "role": "x"}]
    rows = [{"Company": "Northwind Recruitment (agency)", "Role": "Platform Engineer", "Group": "In progress"},
            {"Company": "Contoso", "Role": "Data Scientist", "Group": "Rejected without interview"}]
    j = ab.join(applied, rows)
    assert [(x["company"], x["outcome"]) for x in j] == [("Northwind (agency)", "interview"), ("Contoso", "none")]


def test_summarize_small_sample_says_wait():
    applied = _applied(5, 5)
    rows = [{"Company": "Bo0", "Role": "Platform Engineer", "Group": "In progress"}]
    s = ab.summarize(ab.join(applied, rows), "interview")
    assert s["A"] == {"n": 5, "hits": 0, "rate": 0.0} and s["B"]["hits"] == 1
    assert s["enough_data"] is False and s["verdict"].startswith("not enough data")


def test_summarize_detects_clear_difference():
    applied = _applied(40, 40)
    rows = [{"Company": f"Bo{i}", "Role": "Platform Engineer", "Group": "In progress"} for i in range(20)]
    rows += [{"Company": f"Co{i}", "Role": "Platform Engineer", "Group": "In progress"} for i in range(3)]
    s = ab.summarize(ab.join(applied, rows), "interview")
    assert s["B"]["rate"] == 0.5 and s["A"]["rate"] == 0.075
    assert s["p_value"] < 0.05 and s["verdict"] == "difference is significant"


def test_report_cli(tmp_path, capsys):
    ap = tmp_path / "applied.json"
    ap.write_text(json.dumps(_applied(2, 2)))
    csv_path = tmp_path / "t.csv"
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["Group", "Company", "Role"])
        w.writeheader()
        w.writerow({"Group": "Rejected without interview", "Company": "Co0", "Role": "Platform Engineer"})
    ab.main(["report", str(csv_path), "--applied", str(ap)])
    out = json.loads(capsys.readouterr().out)
    assert out["replied"]["A"]["hits"] == 1 and out["interview"]["A"]["hits"] == 0


def test_assign_cli(capsys):
    ab.main(["assign", "lever#x#1"])
    assert capsys.readouterr().out.strip() in ("A", "B")
