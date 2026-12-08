import os


def database_url() -> str:
    return os.environ["DATABASE_URL"]


SUPPORT_REFUND_LIMIT_CENTS = 200_00
VAT_RATE_PERCENT = 20
