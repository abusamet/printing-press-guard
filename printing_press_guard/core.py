# SPDX-License-Identifier: MIT
"""Offline printing-press job audit for Bangladesh print shops.

A job is quoted on a slip, part of the money is taken up front, proof
approval gates production, paper is counted in reams, and the balance
often stays due after delivery. This module audits a plain CSV export
of that job book and flags the leaks: overdue jobs, ready jobs nobody
collected, printing started without proof approval or advance, paper
shortage, total mismatches and balances still due after delivery.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, Iterable, List, Optional

ACTIVE_STATUSES = {"quoted", "design", "proof", "printing", "finishing", "ready"}
DONE_STATUSES = {"delivered", "cancelled"}
CRITICAL_FLAGS = {"OVERDUE", "OVERPAID", "PAPER_SHORT", "PRINTING_WITHOUT_PROOF"}


def _num(value: object) -> float:
    try:
        return float(str(value).strip().replace(",", "") or 0)
    except ValueError:
        return 0.0


def _date(value: object) -> Optional[date]:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def mask_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) < 7:
        return "***"
    return digits[:4] + "***" + digits[-3:]


@dataclass
class Job:
    job_id: str
    customer: str
    phone: str
    item: str
    quantity: float
    unit_price: float
    stated_total: float
    advance: float
    paid: float
    order_date: Optional[date]
    promise_date: Optional[date]
    delivered_date: Optional[date]
    status: str
    proof_approved: bool
    paper_stock_ream: float
    paper_needed_ream: float
    design_charge: float
    finishing_charge: float
    flags: List[str] = field(default_factory=list)

    @property
    def expected_total(self) -> float:
        return round(
            self.quantity * self.unit_price
            + self.design_charge
            + self.finishing_charge,
            2,
        )

    @property
    def collected(self) -> float:
        return round(self.advance + self.paid, 2)

    @property
    def balance(self) -> float:
        return round(self.expected_total - self.collected, 2)

    @property
    def advance_pct(self) -> float:
        if self.expected_total <= 0:
            return 0.0
        return round(100.0 * self.advance / self.expected_total, 1)

    @property
    def verdict(self) -> str:
        priority = [
            "OVERPAID",
            "PRINTING_WITHOUT_PROOF",
            "PAPER_SHORT",
            "OVERDUE",
            "READY_NOT_COLLECTED",
            "NO_ADVANCE",
            "PROOF_PENDING",
            "TOTAL_MISMATCH",
            "BALANCE_DUE",
            "DUE_TODAY",
        ]
        for flag in priority:
            if flag in self.flags:
                return flag
        if self.status == "delivered":
            return "DELIVERED_SETTLED"
        if self.status == "cancelled":
            return "CANCELLED"
        return "ON_TRACK"


def parse_jobs(rows: Iterable[Dict[str, str]]) -> List[Job]:
    jobs: List[Job] = []
    for row in rows:
        get = lambda key: str(row.get(key) or "").strip()  # noqa: E731
        jobs.append(
            Job(
                job_id=get("job_id"),
                customer=get("customer"),
                phone=get("phone"),
                item=get("item"),
                quantity=_num(get("quantity")),
                unit_price=_num(get("unit_price")),
                stated_total=_num(get("total")),
                advance=_num(get("advance")),
                paid=_num(get("paid")),
                order_date=_date(get("order_date")),
                promise_date=_date(get("promise_date")),
                delivered_date=_date(get("delivered_date")),
                status=get("status").lower() or "quoted",
                proof_approved=get("proof_approved").lower()
                in {"yes", "y", "true", "1", "approved"},
                paper_stock_ream=_num(get("paper_stock_ream")),
                paper_needed_ream=_num(get("paper_needed_ream")),
                design_charge=_num(get("design_charge")),
                finishing_charge=_num(get("finishing_charge")),
            )
        )
    return jobs


def audit(jobs: List[Job], today: date) -> Dict[str, object]:
    seen: Dict[str, int] = {}
    for job in jobs:
        flags: List[str] = []
        seen[job.job_id] = seen.get(job.job_id, 0) + 1
        if job.job_id and seen[job.job_id] > 1:
            flags.append("DUPLICATE_JOB_ID")
        if job.stated_total and abs(job.stated_total - job.expected_total) > 0.5:
            flags.append("TOTAL_MISMATCH")
        if job.balance < -0.5:
            flags.append("OVERPAID")
        active = job.status in ACTIVE_STATUSES and not job.delivered_date
        if active and job.promise_date:
            if job.promise_date < today:
                if job.status == "ready":
                    flags.append("READY_NOT_COLLECTED")
                else:
                    flags.append("OVERDUE")
            elif job.promise_date == today:
                flags.append("DUE_TODAY")
        if job.status in {"printing", "finishing"} and not job.proof_approved:
            flags.append("PRINTING_WITHOUT_PROOF")
        if job.status in {"design", "proof"} and not job.proof_approved:
            if job.promise_date and (job.promise_date - today).days <= 1:
                flags.append("PROOF_PENDING")
        if job.status in {"printing", "finishing", "ready"} and job.advance <= 0:
            flags.append("NO_ADVANCE")
        if active and job.paper_needed_ream > job.paper_stock_ream > 0:
            flags.append("PAPER_SHORT")
        if active and job.paper_needed_ream > 0 and job.paper_stock_ream == 0:
            flags.append("PAPER_SHORT")
        if job.status == "delivered" and job.balance > 0.5:
            flags.append("BALANCE_DUE")
        job.flags = flags

    active_jobs = [j for j in jobs if j.status in ACTIVE_STATUSES]
    summary = {
        "jobs": len(jobs),
        "active": len(active_jobs),
        "overdue": sum(1 for j in jobs if "OVERDUE" in j.flags),
        "ready_not_collected": sum(
            1 for j in jobs if "READY_NOT_COLLECTED" in j.flags
        ),
        "paper_short": sum(1 for j in jobs if "PAPER_SHORT" in j.flags),
        "printing_without_proof": sum(
            1 for j in jobs if "PRINTING_WITHOUT_PROOF" in j.flags
        ),
        "receivable_taka": round(
            sum(max(j.balance, 0.0) for j in jobs if j.status != "cancelled"), 2
        ),
        "overdue_value_taka": round(
            sum(j.expected_total for j in jobs if "OVERDUE" in j.flags), 2
        ),
        "ready_uncollected_value_taka": round(
            sum(
                j.expected_total
                for j in jobs
                if "READY_NOT_COLLECTED" in j.flags
            ),
            2,
        ),
        "critical": sum(
            1 for j in jobs if CRITICAL_FLAGS.intersection(j.flags)
        ),
    }
    return {"summary": summary, "jobs": [job_row(j) for j in jobs]}


def job_row(job: Job) -> Dict[str, object]:
    return {
        "job_id": job.job_id,
        "customer": job.customer,
        "phone_masked": mask_phone(job.phone),
        "item": job.item,
        "status": job.status,
        "expected_total": job.expected_total,
        "advance": job.advance,
        "advance_pct": job.advance_pct,
        "balance": job.balance,
        "promise_date": job.promise_date.isoformat() if job.promise_date else "",
        "flags": job.flags,
        "verdict": job.verdict,
        "message_en": draft_en(job),
        "message_bn": draft_bn(job),
    }


def draft_en(job: Job) -> str:
    if "READY_NOT_COLLECTED" in job.flags:
        return (
            f"Assalamu alaikum {job.customer}, your {job.item} (job {job.job_id}) "
            f"is ready. Balance Tk {job.balance:,.0f}. Please collect it today."
        )
    if "OVERDUE" in job.flags:
        return (
            f"Assalamu alaikum {job.customer}, job {job.job_id} ({job.item}) "
            "missed its promised date. We are prioritising it and will confirm "
            "the new delivery time shortly."
        )
    if "PROOF_PENDING" in job.flags or "PRINTING_WITHOUT_PROOF" in job.flags:
        return (
            f"Assalamu alaikum {job.customer}, please approve the proof for "
            f"job {job.job_id} ({job.item}) so printing can start on time."
        )
    if "BALANCE_DUE" in job.flags:
        return (
            f"Assalamu alaikum {job.customer}, Tk {job.balance:,.0f} is still "
            f"due for job {job.job_id} ({job.item}). Please clear it at your "
            "convenience."
        )
    if "NO_ADVANCE" in job.flags:
        return (
            f"Assalamu alaikum {job.customer}, job {job.job_id} ({job.item}) "
            "has started without an advance. Please send the advance so we "
            "can keep the delivery date."
        )
    return ""


def draft_bn(job: Job) -> str:
    if "READY_NOT_COLLECTED" in job.flags:
        return (
            f"আসসালামু আলাইকুম {job.customer}, আপনার {job.item} (জব {job.job_id}) "
            f"তৈরি। বাকি {job.balance:,.0f} টাকা। আজই সংগ্রহ করুন।"
        )
    if "OVERDUE" in job.flags:
        return (
            f"আসসালামু আলাইকুম {job.customer}, জব {job.job_id} ({job.item}) "
            "নির্ধারিত তারিখ পেরিয়ে গেছে। আমরা অগ্রাধিকার দিয়ে কাজ করছি, "
            "নতুন ডেলিভারির সময় শীঘ্রই জানাব।"
        )
    if "PROOF_PENDING" in job.flags or "PRINTING_WITHOUT_PROOF" in job.flags:
        return (
            f"আসসালামু আলাইকুম {job.customer}, জব {job.job_id} ({job.item})-এর "
            "প্রুফ অনুমোদন করুন, যাতে সময়মতো ছাপা শুরু করা যায়।"
        )
    if "BALANCE_DUE" in job.flags:
        return (
            f"আসসালামু আলাইকুম {job.customer}, জব {job.job_id} ({job.item})-এর "
            f"{job.balance:,.0f} টাকা বাকি আছে। সুবিধামতো পরিশোধ করুন।"
        )
    if "NO_ADVANCE" in job.flags:
        return (
            f"আসসালামু আলাইকুম {job.customer}, জব {job.job_id} ({job.item}) "
            "অগ্রিম ছাড়াই শুরু হয়েছে। ডেলিভারির তারিখ রাখতে অগ্রিম পাঠান।"
        )
    return ""


def quote(
    quantity: float,
    unit_price: float,
    design_charge: float = 0.0,
    finishing_charge: float = 0.0,
    advance_pct: float = 50.0,
) -> Dict[str, float]:
    if quantity <= 0 or unit_price < 0:
        raise ValueError("quantity must be positive and unit_price non-negative")
    if not 0 <= advance_pct <= 100:
        raise ValueError("advance_pct must be between 0 and 100")
    total = round(quantity * unit_price + design_charge + finishing_charge, 2)
    advance = round(total * advance_pct / 100.0, 2)
    return {
        "total": total,
        "advance_due": advance,
        "balance_on_delivery": round(total - advance, 2),
    }


def read_csv(text: str) -> List[Job]:
    return parse_jobs(csv.DictReader(io.StringIO(text)))
