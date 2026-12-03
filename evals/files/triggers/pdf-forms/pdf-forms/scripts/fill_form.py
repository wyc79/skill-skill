"""Fill an AcroForm PDF from a JSON mapping of field name -> value."""
import argparse
import json

from pypdf import PdfReader, PdfWriter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("values", nargs="?")
    ap.add_argument("-o", "--output", default="filled.pdf")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    reader = PdfReader(args.pdf)
    fields = reader.get_fields() or {}
    if args.list:
        for name, f in fields.items():
            print(name, f.get("/FT"), f.get("/V"))
        return
    values = json.load(open(args.values, encoding="utf-8"))
    writer = PdfWriter()
    writer.append(reader)
    for page in writer.pages:
        writer.update_page_form_field_values(page, values)
    with open(args.output, "wb") as out:
        writer.write(out)


if __name__ == "__main__":
    main()
