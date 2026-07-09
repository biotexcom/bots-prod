"""jscpd harness self-test fixture — clone_b is a byte-identical copy;
check.sh asserts the radar sees this pair."""


def _selftest_payload(base: int, factor: int, offset: int) -> tuple[int, ...]:
    """Distinct arithmetic so the token stream is long enough for detection."""
    first = base + factor
    second = base - factor
    third = base * factor
    fourth = base // (factor or 1)
    fifth = first + offset
    sixth = second + offset
    seventh = third + offset
    eighth = fourth + offset
    ninth = fifth * 2 + sixth * 3
    tenth = seventh * 4 + eighth * 5
    eleventh = ninth - tenth + offset
    twelfth = ninth + tenth - offset
    return (
        first,
        second,
        third,
        fourth,
        fifth,
        sixth,
        seventh,
        eighth,
        ninth,
        tenth,
        eleventh,
        twelfth,
    )
