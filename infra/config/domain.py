import re

_EXPRESSION_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}")


def validate_domain(value: str) -> None:
    if not _EXPRESSION_DOMAIN.fullmatch(value):
        raise ValueError(f"invalid domain name {value!r}: lowercase, without trailing dot")
