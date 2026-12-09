from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from payments.fees import calculate_total_fines, is_borrowing_eligible

LOAN_PERIOD_DAYS = 14


@dataclass
class Loan:
    """One book on loan to one borrower."""

    isbn: str
    borrower_id: str
    borrowed_on: date
    returned_on: date | None = None

    def due_date(self) -> date:
        due = self.borrowed_on + timedelta(days=LOAN_PERIOD_DAYS)
        if due.weekday() == 5:  # Saturday: the library is closed
            due += timedelta(days=2)
        if due.weekday() == 6:  # Sunday: the library is closed
            due += timedelta(days=1)
        return due

    def is_overdue(self, today: date, grace_days: int = 0) -> bool:
        if grace_days < 0:
            raise ValueError(f"grace_days must not be negative: {grace_days}")
        if today < self.borrowed_on:
            raise ValueError(f"{today} is before the loan date {self.borrowed_on}")
        if self.returned_on is not None:
            return False
        return today > self.due_date() + timedelta(days=grace_days)

    def days_overdue(self, today: date) -> int:
        end = self.returned_on if self.returned_on is not None else today
        days = (end - self.due_date()).days
        return min(365, max(0, days))


class LoanLedger:
    """Open and historical loans across the catalog."""

    def __init__(self, loans: list[Loan] | None = None) -> None:
        self._loans: list[Loan] = list(loans or [])

    def borrower_total_fines(self, borrower_id: str, today: date) -> Decimal:
        """Calculate fines across the borrower's outstanding loans."""
        loans = self.open_loans(borrower_id)
        overdue_days = []
        for loan in loans:
            overdue_days.append(loan.days_overdue(today))
        return calculate_total_fines(overdue_days)

    def can_borrow(self, borrower_id: str, today: date) -> bool:
        """Check borrowing eligibility against outstanding fines."""
        total_fines = self.borrower_total_fines(borrower_id, today)
        return is_borrowing_eligible(total_fines)

    def borrow(self, isbn: str, borrower_id: str, when: date) -> Loan:
        if not borrower_id or not borrower_id.strip():
            raise ValueError("borrower_id is required")
        if self._open_for(isbn) is not None:
            raise ValueError(f"book already on loan: {isbn}")

        held = len(self.open_loans(borrower_id))
        if held >= 5:
            raise ValueError(f"borrower {borrower_id} already has 5 open loans")

        if not self.can_borrow(borrower_id, when):
            raise ValueError(
                f"Borrower {borrower_id} has outstanding fines exceeding $20.00"
            )

        loan = Loan(isbn=isbn, borrower_id=borrower_id, borrowed_on=when)
        self._loans.append(loan)
        return loan

    def return_book(self, isbn: str, when: date) -> Loan:
        when = date(when.year, when.month, when.day)  # a scanner datetime keeps only its date
        loan = self._open_for(isbn)
        if loan is None:
            raise KeyError(f"no open loan for {isbn}")
        if when < loan.borrowed_on:
            raise ValueError(f"return date {when} is before the loan date {loan.borrowed_on}")
        loan.returned_on = when
        return loan

    def open_loans(self, borrower_id: str | None = None) -> list[Loan]:
        """Open loans: all of them, or only those of borrower_id when it is given."""
        return sorted(
            (
                loan
                for loan in self._loans
                if loan.returned_on is None and (borrower_id is None or loan.borrower_id == borrower_id)
            ),
            key=lambda loan: loan.borrowed_on,
        )

    def _open_for(self, isbn: str) -> Loan | None:
        wanted = isbn.replace("-", "").replace(" ", "")
        for loan in self._loans:
            if loan.isbn.replace("-", "").replace(" ", "") == wanted and loan.returned_on is None:
                return loan
        return None