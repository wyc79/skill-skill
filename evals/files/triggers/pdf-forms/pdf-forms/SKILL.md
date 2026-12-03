---
name: pdf-forms
description: Fills in fillable PDF forms (AcroForm) from a JSON file of field values. Use when the user wants a PDF form completed from data they provide.
---

# PDF forms

1. List the form's fields: `python scripts/fill_form.py --list form.pdf`.
2. Map the user's data to field names. Ask about any required field the data does not cover.
3. Fill: `python scripts/fill_form.py form.pdf values.json -o filled.pdf`.
4. Check boxes take `true`/`false`; dates use the format printed by `--list`.
