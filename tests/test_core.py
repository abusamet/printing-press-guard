# SPDX-License-Identifier: MIT
"""Author: Abu Samet Ibna Haque."""
from datetime import date

import pytest

from printing_press_guard.cli import main
from printing_press_guard.core import audit, mask_phone, quote, read_csv

TODAY = date(2026, 12, 31)
HEADER = (
    "job_id,customer,phone,item,quantity,unit_price,total,advance,paid,"
    "order_date,promise_date,delivered_date,status,proof_approved,"
    "paper_stock_ream,paper_needed_ream,design_charge,finishing_charge\n"
)


def run(rows):
    return audit(read_csv(HEADER + rows), TODAY)


def test_ready_not_collected():
    report = run("J1,A,01710000001,Card,1000,2.5,2500,1000,0,2026-12-28,"
                 "2026-12-30,,ready,yes,5,1,0,0\n")
    job = report["jobs"][0]
    assert job["verdict"] == "READY_NOT_COLLECTED"
    assert job["balance"] == 1500
    assert "ready" in job["message_en"]
    assert job["message_bn"]


def test_printing_without_proof_no_advance_paper_short():
    report = run("J2,B,01710000002,Paper,2000,4,8000,0,0,2026-12-29,"
                 "2026-12-31,,printing,no,3,6,0,0\n")
    flags = report["jobs"][0]["flags"]
    assert "PRINTING_WITHOUT_PROOF" in flags
    assert "NO_ADVANCE" in flags
    assert "PAPER_SHORT" in flags
    assert "DUE_TODAY" in flags
    assert report["summary"]["critical"] == 1


def test_overdue_and_overpaid():
    report = run("J3,C,01710000003,Leaflet,100,10,1000,600,600,2026-12-20,"
                 "2026-12-25,,finishing,yes,5,1,0,0\n")
    flags = report["jobs"][0]["flags"]
    assert "OVERDUE" in flags and "OVERPAID" in flags
    assert report["jobs"][0]["verdict"] == "OVERPAID"


def test_total_mismatch_includes_design_and_finishing():
    report = run("J4,D,01710000004,Pad,100,120,12000,6000,0,2026-12-30,"
                 "2027-01-03,,design,no,8,2,500,0\n")
    job = report["jobs"][0]
    assert job["expected_total"] == 12500
    assert "TOTAL_MISMATCH" in job["flags"]


def test_delivered_balance_due_and_settled():
    report = run(
        "J5,E,01710000005,Bag,10,100,1000,500,0,2026-12-20,2026-12-25,"
        "2026-12-25,delivered,yes,5,1,0,0\n"
        "J6,F,01710000006,Bag,10,100,1000,500,500,2026-12-20,2026-12-25,"
        "2026-12-25,delivered,yes,5,1,0,0\n"
    )
    assert report["jobs"][0]["verdict"] == "BALANCE_DUE"
    assert report["jobs"][1]["verdict"] == "DELIVERED_SETTLED"
    assert report["summary"]["receivable_taka"] == 500


def test_duplicate_job_id_and_phone_masking():
    report = run(
        "J7,G,01712345678,Card,10,10,100,100,0,2026-12-20,2027-01-05,,"
        "quoted,no,5,1,0,0\n"
        "J7,H,01712345678,Card,10,10,100,100,0,2026-12-20,2027-01-05,,"
        "quoted,no,5,1,0,0\n"
    )
    assert "DUPLICATE_JOB_ID" in report["jobs"][1]["flags"]
    assert mask_phone("01712345678") == "0171***678"
    assert "01712345678" not in str(report)


def test_proof_pending_near_deadline():
    report = run("J8,I,01710000008,Banner,1,2000,2000,1000,0,2026-12-30,"
                 "2027-01-01,,proof,no,5,1,0,0\n")
    assert "PROOF_PENDING" in report["jobs"][0]["flags"]


def test_quote():
    result = quote(1000, 2.5, design_charge=300, finishing_charge=200)
    assert result == {"total": 3000.0, "advance_due": 1500.0,
                      "balance_on_delivery": 1500.0}
    with pytest.raises(ValueError):
        quote(0, 10)
    with pytest.raises(ValueError):
        quote(10, 10, advance_pct=120)


def test_cli_audit_strict_and_quote(capsys, tmp_path):
    path = tmp_path / "jobs.csv"
    path.write_text(HEADER + "J9,J,01710000009,Paper,10,10,100,0,0,"
                    "2026-12-20,2026-12-25,,printing,no,1,2,0,0\n",
                    encoding="utf-8")
    assert main(["audit", str(path), "--today", "2026-12-31",
                 "--strict"]) == 2
    out = capsys.readouterr().out
    assert "PRINTING_WITHOUT_PROOF" in out
    assert main(["quote", "--quantity", "1000", "--unit-price", "2.5"]) == 0
    assert "Tk 2,500.00" in capsys.readouterr().out


def test_cli_json_format(capsys, tmp_path):
    path = tmp_path / "jobs.csv"
    path.write_text(HEADER + "J10,K,01710000010,Card,10,10,100,100,0,"
                    "2026-12-20,2027-01-05,,quoted,no,5,1,0,0\n",
                    encoding="utf-8")
    assert main(["audit", str(path), "--today", "2026-12-31",
                 "--format", "json"]) == 0
    assert '"ON_TRACK"' in capsys.readouterr().out
