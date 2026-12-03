#!/usr/bin/env python3
"""test_packet_c.py — CDCR Packet C is assembled, filled through the vetted
engine, keeps the agency's values, and signs only under the limit.

Run it:
    python3 test_packet_c.py

The PDFs are built with PyMuPDF at test time from the form table's markers and
FORM_FIELDS' own IDs, so no state form is committed. To run the same flow on
real blanks, set BBS_BLANK_FORMS to a folder holding OBS4007C.pdf, Darfur.pdf,
CalRecycle74.pdf, OBS1000.pdf, PD843.pdf and STD204.pdf (the end-to-end test
uses them instead). Needs pymupdf; skips without it. Stdlib otherwise.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import fill_packet_c as fpc  # noqa: E402

fcf = fpc._signing()
# PyMuPDF as the engine imported it, by its current name (None if not installed).
fitz = fcf.fitz
TABLE = fcf.load_form_table()
with open(fpc.VENDOR_PROFILE, encoding="utf-8") as _fh:
    VP = json.load(_fh)
LIMIT = VP["signature_delegation"]["limit_usd"]
REPS = {r["role"]: r for r in VP["authorized_representatives"]}
PARKER = REPS["sales_manager"]


def _add_field(page, name, rect, field_type, value=None):
    """Add one form field named exactly `name`, on any PyMuPDF from 1.25 to 2.x.

    PyMuPDF 2.x's add_widget files every new widget under a parent field and
    writes the name into it unescaped, split on dots. Real IDs break that:
    "OBS RFQ 4007C) - Bidder Signature" has a stray ")" and the STD 204 address
    label has dots, and both raise "invalid key in dict". So the widget goes in
    under a plain placeholder and the real name is written afterwards, escaped,
    onto whichever object carries /T: the parent field on 2.x, the widget itself
    on 1.2x. The filler only reads, fills and deletes widgets, so it is not
    exposed to this; only a fixture that creates fields is.
    """
    doc = page.parent
    w = fitz.Widget()
    w.field_name, w.rect, w.field_type = f"bbs{doc.xref_length()}", rect, field_type
    if value is not None:
        w.field_value = value
    annot = page.add_widget(w)
    kind, parent = doc.xref_get_key(annot.xref, "Parent")
    holder = int(parent.split()[0]) if kind == "xref" else annot.xref
    doc.xref_set_key(holder, "T", fitz.get_pdf_str(name))


def _synthetic(path, kind, prefill=None):
    """One page carrying `kind`'s markers and every FORM_FIELDS ID for it."""
    fmap = fpc.FORM_FIELDS[kind]
    doc = fitz.open()
    page = doc.new_page(height=1400)
    page.insert_text((30, 30), " ".join(TABLE[kind]["markers"]), fontsize=8)
    names = list(fmap.get("text", {})) + list(fmap.get("signer_fields", {}).values())
    names += [fmap["sign"][1]] + list((prefill or {}))
    y = 60
    for name in dict.fromkeys(names):
        _add_field(page, name, fitz.Rect(30, y, 400, y + 14), fitz.PDF_WIDGET_TYPE_TEXT,
                   (prefill or {}).get(name))
        y += 18
    for name in fmap.get("checks", {}):
        _add_field(page, name, fitz.Rect(420, y, 432, y + 12),
                   fitz.PDF_WIDGET_TYPE_CHECKBOX)
        y += 18
    _add_field(page, fmap["sign"][0], fitz.Rect(30, y, 300, y + 16),
               fitz.PDF_WIDGET_TYPE_SIGNATURE)
    doc.save(path)
    doc.close()


def _png(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 20), False)
    pix.clear_with(0)
    pix.save(path)


AGENCY = {"OBS RFQ 4007(C) - Solicitation": "CEN-26-0412",
          "OBS RFQ 4007(C) - Buyer Name": "T. Ryan Kemp"}
KINDS = ("OBS4007C", "Darfur", "CalRecycle74", "PD843", "STD204")


def _setup(d, total, signer=None, kinds=KINDS):
    blanks = os.environ.get("BBS_BLANK_FORMS")
    paths = []
    for kind in kinds:
        path = os.path.join(d, kind + ".pdf")
        if blanks:
            src = fitz.open(os.path.join(blanks, kind + ".pdf"))
            if kind == "OBS4007C":
                for p in src:
                    for w in p.widgets() or []:
                        if w.field_name in AGENCY:
                            w.field_value = AGENCY[w.field_name]
                            w.update()
            src.save(path)
            src.close()
        else:
            _synthetic(path, kind, AGENCY if kind == "OBS4007C" else None)
        paths.append(path)
    root = os.path.join(d, "Black Box Safety - MASTER")
    for r in REPS.values():
        if r.get("signature_image"):
            _png(fcf.resolve_sig_path(r["signature_image"], root))
    signer = signer or {"name": PARKER["name"], "title": PARKER["title"],
                        "email": PARKER["email"]}
    inp = {"product_summary": "MSA gas detector kit", "signature_date": "10.1.26",
           "rep": {"name": "Kim Quezon", "title": "Account Manager",
                   "email": REPS["rep_kim"]["email"]},
           "signer": signer, "quote_total_incl_tax": total, "quote_ref": "SQ-TEST",
           "master_root": root, "attachments": paths[1:]}
    ip = os.path.join(d, "inputs.json")
    with open(ip, "w") as fh:
        json.dump(inp, fh)
    return paths[0], ip, os.path.join(d, "out", "packet.pdf")


def _run(*argv):
    out, code = io.StringIO(), None
    real = sys.argv
    sys.argv = ["fill_packet_c.py", *argv]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            fpc.main()
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = real
    return code, out.getvalue()


def _inspect(path):
    doc = fitz.open(path)
    stamped = [p.number + 1 for p in doc if any(
        img for img in p.get_images())]
    values = {w.field_name: w.field_value for p in doc for w in (p.widgets() or [])}
    pages = doc.page_count
    doc.close()
    return stamped, values, pages


def test_under_the_limit_assembles_fills_and_signs():
    if fitz is None:
        return
    with tempfile.TemporaryDirectory() as d:
        packet, ip, out = _setup(d, LIMIT - 0.01)
        code, text = _run(packet, ip, out)
        assert not code, (code, text)
        _stamped, values, _pages = _inspect(out)
        assert "Signatures stamped: 5" in text, text   # 4007(C), Darfur, CalRec, PD 843, STD 204
        assert "OBS1000       MISSING" in text and "GSPD05105     MISSING" in text, text
        assert values["OBS RFQ 4007(C) - Business Name"] == VP["business_identity"]["legal_name"]
        assert values["OBS RFQ 4007(C) - Buyer Name"] == "T. Ryan Kemp"     # agency's, kept
        assert values["OBS RFQ 4007(C) - Solicitation"] == "CEN-26-0412"
        assert "kept agency value" in text


def test_at_or_over_the_limit_or_no_total_writes_it_unsigned():
    if fitz is None:
        return
    for total in (LIMIT, LIMIT + 1, None, "TBD"):
        with tempfile.TemporaryDirectory() as d:
            packet, ip, out = _setup(d, total)
            code, text = _run(packet, ip, out)
            assert not code, (total, code)
            assert "SIGNATURES WITHHELD" in text, (total, text)
            assert text.count("⚑ SIGNATURE REQUIRED") == 5, (total, text)


def test_a_delegate_without_a_png_gets_blank_flagged_lines_and_jackson_still_signs():
    if fitz is None:
        return
    kim = REPS["rep_kim"]
    with tempfile.TemporaryDirectory() as d:
        packet, ip, out = _setup(d, LIMIT - 0.01, signer={
            "name": kim["name"], "title": kim["title"], "email": kim["email"]})
        code, text = _run(packet, ip, out)
        assert not code, (code, text)
        assert "Signatures stamped: 2" in text, text            # PD 843 and STD 204
        assert text.count("no signature image on file yet") == 3, text


def test_empty_inputs_are_reported_not_silently_blank():
    if fitz is None:
        return
    with tempfile.TemporaryDirectory() as d:
        packet, ip, out = _setup(d, LIMIT - 0.01)
        with open(ip) as fh:
            inp = json.load(fh)
        inp["product_summary"] = ""
        with open(ip, "w") as fh:
            json.dump(inp, fh)
        code, text = _run(packet, ip, out)
        assert not code, (code, text)
        assert "needs `product_summary`" in text, text


def test_a_non_delegate_signer_gets_no_rep_stamps_but_jackson_still_signs():
    if fitz is None:
        return
    joyce = {"name": "Joyce Newell", "title": "POs", "email": "joyce@" +
             VP["contact"]["email"].rsplit("@", 1)[1]}
    with tempfile.TemporaryDirectory() as d:
        packet, ip, out = _setup(d, LIMIT - 0.01, signer=joyce)
        code, text = _run(packet, ip, out)
        assert not code, (code, text)
        assert "Signatures stamped: 2" in text, text            # PD 843 and STD 204
        assert text.count("not one of the six delegates") == 3, text


def test_not_a_packet_c_stops():
    if fitz is None:
        return
    with tempfile.TemporaryDirectory() as d:
        packet, ip, out = _setup(d, LIMIT - 0.01, kinds=("Darfur", "CalRecycle74"))
        code, _text = _run(packet, ip, out)
        assert code and "not a Packet C" in str(code), code
        assert not os.path.exists(out)


def test_form_fields_cover_every_signed_kind_in_the_table():
    signed = {k for k, v in TABLE.items() if v["line"]} - {"OBS4007B", "STD205"}
    assert signed <= set(fpc.FORM_FIELDS), signed - set(fpc.FORM_FIELDS)
    for kind, fmap in fpc.FORM_FIELDS.items():
        assert fmap["sign"][2] == TABLE[kind]["line"], kind


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    # Name the PyMuPDF that ran: without it the PDF tests return early and still
    # count as passed, so a bare "7/7" cannot tell a real run from a skipped one.
    ran = f"pymupdf {fitz.__version__}" if fitz else "pymupdf NOT installed, PDF tests skipped"
    print(f"\n{len(tests) - failed}/{len(tests)} passed ({ran})")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
