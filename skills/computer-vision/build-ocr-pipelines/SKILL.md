---
name: build-ocr-pipelines
description: Extract text and fields from scans, photos and screenshots with the right engine, page preparation, reading order and confidence handling. Use when Tesseract returns garbage or an empty page, columns are mixed together, digits are confused, PaddleOCR misses small text, or OCR errors reach a database unnoticed.
license: MIT
metadata:
  subcategory: recognition
  technologies: tesseract, paddleocr, doctr, opencv
  stage: implement
  level: mid
  environment: any
  tools: tesseract, paddleocr, pdftotext
  outputs: OCR pipeline, field validators, character and field accuracy report
  related: enhance-degraded-images, preprocess-images-without-artifacts, evaluate-vision-models, evaluate-third-party-dependencies
  version: '1.0'
  provenance: original
---

# Build OCR pipelines

End state: each extracted field carries a value, a confidence, a position on the page and a validation result, and uncertain fields go to a person.

## Decisions

| Input | Start with |
|---|---|
| PDF created digitally | No OCR: read the text layer with `pdftotext -layout`; OCR only pages without text |
| Clean scans, printed text, CPU only, one language | Tesseract 5 |
| Photos, rotated text, mixed scripts | A detector-recogniser such as PaddleOCR or docTR (both Apache-2.0) |
| Complex tables and layout | Layout model or document VLM, checked against the raw OCR |
| Handwriting | A dedicated model or service; test on your writers |

Read the terms of the weights as well as the code. Surya's code is Apache-2.0, but its weights have a modified OpenRAIL-M licence with a revenue limit.

## Workflow

1. **Collect 200 real pages with truth**, including the worst ones, before choosing an engine.
2. **Normalise geometry**: orientation, perspective, skew. A skew of 2 degrees is enough to break line segmentation.
3. **Give characters enough pixels.** Tesseract works best near 300 DPI. Enlarge small text; do not binarise by default, as Tesseract and neural engines do their own.
4. **Recognise with the correct layout mode**: `--psm 6` for a uniform block, `7` for one line, `8` for one word, `11` for sparse text. The default, 3, expects a full page.

   ```bash
   tesseract total.png out --oem 1 --psm 7 -l eng \
     -c load_system_dawg=0 -c load_freq_dawg=0 -c tessedit_char_whitelist="0123456789.,-" tsv
   ```

5. **Order the text** by layout blocks before joining lines.
6. **Validate fields**: checksums (IBAN, VAT), line items that add up to the total, date ranges, known suppliers. This catches more errors than any engine change.

## Pitfalls

- **"Empty page" for a small crop** means the page mode expected paragraphs, or the crop has no margin. Add about 10 pixels of white border and use mode 7.
- **Light text on dark background** fails in Tesseract 4 and later. Invert it.
- **Dictionaries "correct" codes.** Serial numbers become words. Turn dictionaries off for codes, as shown above.
- **PaddleOCR reports missing small text** as nothing at all. Look at `text_det_limit_side_len` and `text_det_limit_type`, which control resizing before detection, and at `text_det_unclip_ratio` when first or last letters are cut.
- **Optional modules cost time and can harm.** Page unwarping and orientation classifiers may distort flat scans; enable them only for photos.
- **Vision language models repair text silently.** They return the plausible total, not the printed one, and give no usable confidence. Cross-check numbers with a conventional recogniser.
- **Mean confidence hides the one wrong digit.** Use the minimum over a field.
- **O and 0, 1 and l, comma and point** depend on locale. Resolve by field type, not by global replacement.
- **PDFs with a bad hidden text layer** come from earlier OCR. Test whether extracted words are in a dictionary before trusting it.

## Verify

- Report character error rate, and separately exact-match rate per field; 1% character errors can mean 10% wrong amounts.
- Plot field accuracy against confidence to choose the review threshold, and measure the share that then needs review.
- Compare results on the same page at 150, 200 and 300 DPI, and rotated by 3 degrees.
- Draw recognised boxes and reading order on the page for multi-column samples.

## References

- [Tesseract: improving quality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)
- [PaddleOCR documentation](https://www.paddleocr.ai/latest/en/index.html)
- [docTR](https://mindee.github.io/doctr/)
