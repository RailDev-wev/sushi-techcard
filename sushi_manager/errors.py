"""Custom exceptions used across the application.

Having our own exception classes lets the GUI catch "expected" problems
(bad input, missing stock, broken data file) and show a friendly message,
while real bugs still crash loudly.
"""


class KitchenError(Exception):
    """Base class for all application-specific errors."""


class ValidationError(KitchenError):
    """Raised when user input is invalid (empty name, negative price, ...)."""


class NotFoundError(KitchenError):
    """Raised when an ingredient or recipe with the given name does not exist."""


class DuplicateError(KitchenError):
    """Raised when trying to add something that already exists."""


class InUseError(KitchenError):
    """Raised when deleting an ingredient that is still used in a recipe."""


class InsufficientStockError(KitchenError):
    """Raised when there is not enough stock to produce the requested portions.

    `shortages` maps ingredient name -> missing amount, so the caller can
    show exactly what is missing.
    """

    def __init__(self, shortages):
        self.shortages = shortages
        details = ", ".join(f"{name}: need {amount:g} more" for name, amount in shortages.items())
        super().__init__(f"Not enough stock ({details})")


class StorageError(KitchenError):
    """Raised when the data file cannot be read or written."""
