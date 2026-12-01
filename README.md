# doc-extract-eval

[![ci](https://github.com/byte-haseeb/doc-extract-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/byte-haseeb/doc-extract-eval/actions/workflows/ci.yml)

How I build document extraction I can trust: pull fields out of invoices, check the numbers in plain code, and measure field-level accuracy against a labelled set on every change.

This is a small public version written from scratch. In client work, the same approach (moving arithmetic out of the model, labelled eval sets, CI that blocks a merge when accuracy drops) took field accuracy from about 78% to 94% on a 400-document set. That code is under NDA. The documents here are synthetic, and so are the numbers they produce.

## What's in it

- **`docextract.py`**
  - `RegexExtractor`: a rule-based baseline. Anything that turns text into an `Invoice` can replace it, such as an LLM call or a vision model.
  - `fill_derivable`: fills missing money fields with plain arithmetic (subtotal from line items, total = subtotal + tax, and so on).
  - `validate`: flags anything that doesn't reconcile (line quantity × price, line sum vs subtotal, subtotal + tax vs total, missing required fields), so a person reviews it instead of it flowing downstream.
  - `evaluate`: field-level accuracy, a needs-review count, and a list of what's still wrong.
- **`samples.py`**: 12 labelled invoices made to be uneven: decimal commas, different labels and date formats, a cut-off total, an OCR typo ("T0tal"), a line that doesn't add up, and a currency mentioned in a note.
- **`evaluate.py`**: prints the report and fails if overall accuracy drops below `baseline.json`.

## Results on the sample set

From CI (`python evaluate.py`):

| field | extractor only | + arithmetic checks |
|---|---:|---:|
| invoice_number | 83% | 83% |
| invoice_date | 100% | 100% |
| supplier | 100% | 100% |
| currency | 100% | 100% |
| subtotal | 92% | 100% |
| tax | 92% | 100% |
| total | 83% | 100% |
| **overall** | **92.9%** | **97.6%** |
| documents needing review | 4 | 2 |

The checks recover the cut-off total, the missing tax line, the missing subtotal and the "T0tal" typo, because those fields can be calculated from the others. The 2 documents still flagged for review need a person: one has a line where 16 × 45.00 is printed as 702.00, and the other has its invoice number under a "Ref:" label the baseline doesn't know. `baseline.json` locks overall accuracy at 97%, so CI fails if a change makes extraction worse.

## Dates

`parse_date` reads ISO dates, numeric dates with `/` or `.`, month names, and ordinals such as "14th March 2026". In a numeric date, a number above 12 has to be the day, so 03/14/2026 and 14/03/2026 both come out as 14 March. When both numbers could be a month (03/04/2026), it reads day-first. For a supplier you know writes US dates, use `RegexExtractor(day_first=False)`. Impossible dates like 31/02/2026 return `None`, which `validate` then reports as a missing date.

## Run it

```
python -m unittest -v
python evaluate.py
```

There are no dependencies beyond the Python standard library (3.10+).

## Plugging in a model

```python
from docextract import Invoice, evaluate
from samples import SAMPLES

def llm_extractor(text: str) -> Invoice:
    data = call_your_model(text)  # return JSON matching the Invoice fields
    return Invoice(**data)

print(evaluate(llm_extractor, SAMPLES).overall)
```

The arithmetic checks and the accuracy gate stay the same whichever extractor you use, so you can swap models and compare them on the same numbers.

## Known gaps

The rule-based baseline still misses invoice numbers under unusual labels ("Ref:") or with spaces ("SL 20431").

## License

MIT
