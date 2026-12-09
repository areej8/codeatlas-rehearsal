from datetime import date
from decimal import Decimal

import pytest

from loans import Loan, LoanLedger
from payments.fees import calculate_total_fines, is_borrowing_eligible


TODAY = date(2026, 10, 12)
BORROWED_ON = date(2026, 8, 3)
BORROWER = "student-01"


def make_overdue_ledger(loan_count: int) -> LoanLedger:
    return LoanLedger([
        Loan(f"book-{index}", BORROWER, BORROWED_ON)
        for index in range(loan_count)
    ])


@pytest.mark.parametrize(
    ("overdue_days", "expected"),
    [
        ([], Decimal("0.00")),
        ([0, 1, 3], Decimal("1.00")),
        ([40, 41], Decimal("20.00")),
    ],
)
def test_calculate_total_fines(
    overdue_days: list[int], expected: Decimal
) -> None:
    assert calculate_total_fines(overdue_days) == expected


@pytest.mark.parametrize(
    ("total_fines", "expected"),
    [
        (Decimal("0.00"), True),
        (Decimal("19.50"), True),
        (Decimal("20.00"), True),
        (Decimal("20.50"), False),
    ],
)
def test_borrowing_eligibility_threshold(
    total_fines: Decimal, expected: bool
) -> None:
    assert is_borrowing_eligible(total_fines) is expected


def test_borrow_allows_exactly_twenty_dollars_in_fines() -> None:
    ledger = make_overdue_ledger(2)
    loan = ledger.borrow("new-book", BORROWER, TODAY)
    assert loan in ledger.open_loans(BORROWER)


def test_borrow_rejects_more_than_twenty_dollars_in_fines() -> None:
    ledger = make_overdue_ledger(3)
    with pytest.raises(ValueError, match=r"outstanding fines exceeding \$20\.00"):
        ledger.borrow("new-book", BORROWER, TODAY)
    assert len(ledger.open_loans(BORROWER)) == 3


def test_returned_loans_are_excluded() -> None:
    ledger = make_overdue_ledger(3)
    ledger.return_book("book-0", TODAY)
    assert ledger.borrower_total_fines(BORROWER, TODAY) == Decimal("20.00")


def test_current_loans_and_other_borrowers_add_no_fines() -> None:
    ledger = LoanLedger([
        Loan("book-0", BORROWER, TODAY),
        Loan("book-1", "student-02", BORROWED_ON),
    ])
    assert ledger.borrower_total_fines(BORROWER, TODAY) == Decimal("0.00")