"""Compare the pinned Agent policy with every decision in the design."""

from connector_audit import DESIGN, MODES, matrix
from connectors.policy import ADAPTERS, CEILING, classify


def main():
    rows = matrix(DESIGN.read_text())
    expected = {key: dict(zip(MODES, pair, strict=True)) for key, pair in rows.items()}
    if CEILING != expected or {classify(op) for op in ADAPTERS} != set(rows):
        raise SystemExit("Agent operations or decisions differ from the approval table")
    print(f"Matched all {len(rows) * len(MODES)} decisions in the pinned Agent")


if __name__ == "__main__":
    main()
