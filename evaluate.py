"""Run the extractor over the labelled set and print field-level accuracy.

    python evaluate.py                 # report, and fail if below baseline.json
    python evaluate.py --baseline none # report only

CI runs this on every push, so a change that makes extraction worse fails
the build instead of reaching users.
"""
import argparse
import json
import sys
from pathlib import Path

from docextract import FIELDS, RegexExtractor, evaluate
from samples import SAMPLES


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--baseline", default="baseline.json",
                        help="JSON file with min_overall_accuracy, or 'none'")
    args = parser.parse_args(argv)

    raw = evaluate(RegexExtractor(), SAMPLES, derive=False)
    checked = evaluate(RegexExtractor(), SAMPLES, derive=True)

    print(f"{len(SAMPLES)} documents, {len(FIELDS)} fields each\n")
    print(f"{'field':<16}{'extractor only':>16}{'+ arithmetic':>16}")
    for name in FIELDS:
        print(f"{name:<16}{raw.field_accuracy[name]:>16.0%}{checked.field_accuracy[name]:>16.0%}")
    print(f"{'overall':<16}{raw.overall:>16.1%}{checked.overall:>16.1%}")
    print(f"{'needs review':<16}{raw.needs_review:>16}{checked.needs_review:>16}")
    print(f"\nstill wrong: {', '.join(checked.misses) or 'nothing'}")

    path = Path(args.baseline)
    if args.baseline == "none" or not path.exists():
        print("\nno baseline file, reporting only")
        return 0
    floor = json.loads(path.read_text())["min_overall_accuracy"]
    if checked.overall + 1e-9 < floor:
        print(f"\nFAIL: overall accuracy {checked.overall:.1%} is below the baseline {floor:.1%}")
        return 1
    print(f"\nOK: overall accuracy {checked.overall:.1%} (baseline {floor:.1%})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
