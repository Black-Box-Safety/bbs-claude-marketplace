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

The packet runs only on a PyMuPDF inside fill_ca_forms.PYMUPDF_SPEC (main() stops
outside it), so on any other version those tests skip and test_fill_ca_forms.py's
window test fails once, naming the install line. The three tests at the end call the
engine's fill_form directly and run on whatever PyMuPDF is installed: they rebuild
the two real-blank shapes PyMuPDF 2.x fills wrong, and they are what to run before
lifting PYMUPDF_CEILING.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import fill_packet_c as fpc  # noqa: E402

fcf = fpc._signing()
import pdf_fixture  # noqa: E402  (naspo-quote/scripts, put on the path by _signing())

# PyMuPDF as the engine imported it, by its current name (None if not installed).
fitz = fcf.fitz
# The packet itself runs only inside the verified window; main() stops outside it.
RUNNABLE = fitz is not None and not fcf.pymupdf_problem(fitz)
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
            src = fpc._signing().open_pdf(os.path.join(blanks, kind + ".pdf"))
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
    doc = fpc._signing().open_pdf(path)  # by bytes: no Windows lock on the temp dir
    stamped = [p.number + 1 for p in doc if any(
        img for img in p.get_images())]
    values = {w.field_name: w.field_value for p in doc for w in (p.widgets() or [])}
    pages = doc.page_count
    doc.close()
    return stamped, values, pages


def test_under_the_limit_assembles_fills_and_signs():
    if not RUNNABLE:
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
    if not RUNNABLE:
        return
    for total in (LIMIT, LIMIT + 1, None, "TBD"):
        with tempfile.TemporaryDirectory() as d:
            packet, ip, out = _setup(d, total)
            code, text = _run(packet, ip, out)
            assert not code, (total, code)
            assert "SIGNATURES WITHHELD" in text, (total, text)
            assert text.count("⚑ SIGNATURE REQUIRED") == 5, (total, text)


def test_a_delegate_without_a_png_gets_blank_flagged_lines_and_jackson_still_signs():
    if not RUNNABLE:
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
    if not RUNNABLE:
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
    if not RUNNABLE:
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
    if not RUNNABLE:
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


# ---------- what PyMuPDF 2.x fills wrong ----------
# The real blanks' shapes, rebuilt with pdf_fixture (raw objects, the same file on every
# PyMuPDF) under FORM_FIELDS' own IDs, and filled by the engine's fill_form directly.

def _state(name):
    """A button state as FORM_FIELDS writes it ('DVBE#20is#20a...') to the text it spells."""
    return re.sub(r"#([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), name)


def _fill(d, kind, build, spec):
    form = pdf_fixture.Form()
    build(form, form.page(" ".join(TABLE[kind]["markers"]), height=1400))
    form.save(os.path.join(d, kind + ".pdf"))
    fcf.fill_form(dict(spec, form="other", src=kind + ".pdf", out=kind + "-out.pdf"),
                  {}, d, d)
    return fcf.open_pdf(os.path.join(d, kind + "-out.pdf"))  # by bytes: no Windows lock


def test_pd843_broker_agent_declaration_carries_its_value():
    # On the DGS PD 843 blank the declaration is a radio that is its own field, with no
    # /V until one is chosen. PyMuPDF 2.x sets the box's look (/AS) and writes no /V,
    # so the page shows the box ticked and the form carries no answer.
    if fitz is None:
        return
    (name, choice), = fpc.FORM_FIELDS["PD843"]["radios"].items()
    with tempfile.TemporaryDirectory() as d:
        doc = _fill(d, "PD843", lambda f, page: f.field(page, name, "radio", (30, 60, 42, 72),
                                                        on=_state(choice["on"])),
                    {"radios": {name: choice}})
        (w,) = [w for w in doc[0].widgets() if w.field_name == name]
        value, state = doc.xref_get_key(w.xref, "V"), doc.xref_get_key(w.xref, "AS")
        doc.close()
    assert state == ("name", "/" + _state(choice["on"])), state   # PyMuPDF reads names decoded
    # 1.2x writes /V as a text string rather than a name; it still carries the answer.
    assert value[0] in ("name", "string") and value[1].lstrip("/") == _state(choice["on"]), (
        f"PyMuPDF {fitz.VersionBind}: PD 843 {name!r} shows {state[1]} but its value is "
        f"{value[1]}")


def test_std204_payee_name_and_address_are_written_at_the_fill_size():
    # On the DGS STD 204 blank these two IDs are dotted names Acrobat filed as a field
    # tree; the widget at the end carries its own /DA at 10 pt. PyMuPDF 2.x leaves the
    # /DA of any widget with a parent alone, so they print at 10 pt instead of 8 pt.
    if fitz is None:
        return
    names = [n for n in fpc.FORM_FIELDS["STD204"]["text"] if "." in n]
    assert names, "FORM_FIELDS['STD204'] no longer holds a dotted ID; rebuild this test"

    def build(form, page):
        for i, n in enumerate(names):
            form.field(page, n, "text", (30, 60 + 20 * i, 400, 74 + 20 * i), tree=True,
                       da="/Helv 10 Tf 0 g")
    with tempfile.TemporaryDirectory() as d:
        doc = _fill(d, "STD204", build, {"text": {n: "x" for n in names}})
        das = {w.field_name: doc.xref_get_key(w.xref, "DA")[1] for w in doc[0].widgets()}
        doc.close()
    for n in names:
        assert re.search(r"/Helv 8 Tf", das.get(n, "")), (
            f"PyMuPDF {fitz.VersionBind}: STD 204 {n[:30]!r}... kept DA {das.get(n)!r}")


def test_the_fixture_builds_every_form_fields_id_exactly():
    # add_widget on PyMuPDF 2.x splits an ID on "." and writes it unescaped, so a stray
    # ")" or a dot either fails or makes another field. pdf_fixture must not.
    if fitz is None:
        return
    names = set()
    for fmap in fpc.FORM_FIELDS.values():
        for key in ("text", "checks", "radios"):
            names |= set(fmap.get(key, {}))
        names |= set(fmap.get("signer_fields", {}).values()) | set(fmap["sign"][:2])
    dotted = sorted(n for n in names if "." in n)

    def build(form, page):
        for i, n in enumerate(sorted(names)):
            form.field(page, n, "text", (30, 40 + 16 * i, 400, 52 + 16 * i))
        tree_page = form.page()
        for i, n in enumerate(dotted):
            form.field(tree_page, n, "text", (30, 40 + 16 * i, 400, 52 + 16 * i), tree=True)
    with tempfile.TemporaryDirectory() as d:
        doc = _fill(d, "OBS4007C", build, {})
        flat = {w.field_name for w in doc[0].widgets()}
        tree = {w.field_name for w in doc[1].widgets()}
        doc.close()
    assert flat == names, sorted(names ^ flat)
    assert tree == set(dotted), sorted(set(dotted) ^ tree)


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
    ran = (f"pymupdf {fitz.VersionBind}" + ("" if RUNNABLE else ", outside the verified window: "
                                             "packet tests skipped")
           if fitz else "pymupdf NOT installed, PDF tests skipped")
    print(f"\n{len(tests) - failed}/{len(tests)} passed ({ran})")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
