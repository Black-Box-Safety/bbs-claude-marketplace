#!/usr/bin/env python3
"""test_fill_obs_packet.py — who signs, and what name goes where, on Packet B.

Run it:
    python3 test_fill_obs_packet.py

Parker's rulings, executed rather than trusted to a comment:

- **DGS PD 843 "Name of DVBE" is the legal name** (2026-09-18, confirmed
  2026-09-28: "do legal name").
- **CalRecycle 74, OBS 1000 and Darfur OBS 1500 company names are the legal
  name** (2026-09-28: "Yes, they can match legal name").
- **Rep-signed lines — OBS 4007(B) bidder, Darfur OBS 1500, CalRecycle 74, OBS
  1000 — may be signed by any BBS employee the rep names** (2026-09-28; OBS 1000
  added 2026-10-01). No default signer; a non-BBS signer stops the run; a
  signature is applied only for one of the six delegates (2026-10-01), as the
  delegate's PNG of record — a signature field is never written as text.
- **The limit** (2026-10-01): signatures only when the quote total incl. tax is
  strictly under signature_delegation.limit_usd; otherwise every line is blank.

Expected values are read out of vendor_profile.json at test time, never typed
here. These call `build_field_values()` — the exact list the filler writes —
and do not open a PDF. No real California form PDF exists in this repo, so none
of this is evidence about a rendered packet.

Stdlib only, no pytest, so it runs wherever the plugin is installed.
"""
import contextlib
import io
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import fill_obs_packet as fop  # noqa: E402

# PyMuPDF as the engine imported it, by its current name (None if not installed).
fitz = fop._signing().fitz
# main() refuses a PyMuPDF outside the engine's verified window, so a full run can
# only happen inside it. Outside, the end-to-end runs skip and naspo-quote's
# test_installed_pymupdf_is_inside_the_verified_window fails once, loudly.
RUNNABLE = fitz is not None and not fop._signing().pymupdf_problem(fitz)

with open(fop.VENDOR_PROFILE, encoding="utf-8") as _fh:
    VP = json.load(_fh)
TEMPLATE = os.path.join(os.path.dirname(HERE), "assets", "inputs_template.json")

PD843_NAME = "DVBE Dec. DGS PD 843 - Name of DVBE"
DARFUR_NAME = "Darfur OBS 1500 - CompanyVendor Name Printed"
OBS1000_NAME = "OBS 1000 - Business Name"
CR_PRINT, CR_TITLE = "DORRR CalRec 74 - Print Name", "DORRR CalRec 74 - Title"
# (signature field, its date field) for each rep-signed line
SIGNED = {
    "CalRecycle 74": ("DORRR CalRec 74 - Signature", "DORRR CalRec 74 - Date"),
    "OBS 4007(B) Bidder": ("OBS RFQ 4007(B) - Bidder Signature", "OBS RFQ 4007(B) - Bidder Sig Date"),
    "Darfur OBS 1500": ("Darfur OBS 1500 - By Authorized Signature", "Darfur OBS 1500 - Date"),
    "OBS 1000": (None, "OBS 1000 - Date"),
}
OWNER_SIGNED = {
    "DGS PD 843 DV owner": ("DGS PD 843 - DVBE Owner/ Signature 1", "DVBE Dec. DGS PD 843 - Date Signed 1"),
    "STD 204 authorized payee": ("Payee Data Record STD 204 - Auth Rep. Signature",
                                 "Payee Data Record STD 204 - Auth Rep Sign Date"),
}
LIMIT = VP["signature_delegation"]["limit_usd"]   # read from the profile, never typed
LEGAL = VP["business_identity"]["legal_name"]
SHORT = VP["business_identity"]["short_name"]
DOMAIN = VP["contact"]["email"].rsplit("@", 1)[1]


DELEGATES = fop.load_profile()["signature_delegates"]  # roles resolved by the loader


def _delegate(name):
    return next(d for d in DELEGATES if d["name"] == name)


def _inputs(signer, rep=None):
    with open(TEMPLATE, encoding="utf-8") as fh:
        inp = json.load(fh)
    if rep is not None:
        inp["rep"] = rep
    inp["signer"] = signer
    inp["quote_total_incl_tax"] = LIMIT - 0.01
    return inp


def _plan(inp):
    return {ln["label"]: ln for ln in fop.signing_plan(fop.load_profile(), inp)["lines"]}


def _fields(inp):
    return {f["field_id"]: f["value"]
            for f in fop.build_field_values(fop.load_profile(), inp)}


def _exit_message(inp):
    try:
        _fields(inp)
    except SystemExit as e:
        return str(e.code)
    raise AssertionError("expected the run to stop, and it wrote fields")


def _parker(**over):
    d = _delegate("Parker Marshall")
    return dict({"name": d["name"], "title": "Sales Manager", "email": d["email"]}, **over)


def _employee(**over):
    delegate_emails = {d["email"].lower() for d in DELEGATES}
    email = "test.rep@" + DOMAIN
    assert email not in delegate_emails
    return dict({"name": "Test Rep", "title": "Account Manager", "email": email}, **over)


KIM_REP = {"name": "Kim Quezon", "title": "Sales", "email": "kim@" + DOMAIN}


def _never_typed(got):
    for sig, _date in list(SIGNED.values()) + list(OWNER_SIGNED.values()):
        assert sig is None or sig not in got, "%s written as text" % sig


def _assert_signed(got, inp, name):
    _never_typed(got)
    plan = _plan(inp)
    for line, (_sig, date) in SIGNED.items():
        assert plan[line]["delegate"]["name"] == name, (line, plan[line]["delegate"])
        assert got.get(date) == inp["signature_date"], (line, got.get(date))


def _assert_blank(got, inp=None):
    _never_typed(got)
    for line, (_sig, date) in SIGNED.items():
        assert date not in got, "%s dated on a line nobody has signed" % line
        if inp is not None:
            assert _plan(inp)[line]["delegate"] is None, line


# ---------- company names ----------

def test_pd843_name_of_dvbe_is_legal_name():
    assert LEGAL != SHORT
    assert _fields(_inputs(_parker()))[PD843_NAME] == LEGAL


def test_pd843_follows_the_profile_not_a_literal():
    real = fop.load_profile

    def patched():
        p = real()
        p["legal_name"] = "Profile Legal Name, Inc."
        return p
    fop.load_profile = patched
    try:
        got = _fields(_inputs(_employee()))
    finally:
        fop.load_profile = real
    assert got[PD843_NAME] == got[DARFUR_NAME] == got[OBS1000_NAME] == "Profile Legal Name, Inc."


def test_calrecycle_obs1000_darfur_company_name_is_legal_name():
    got = _fields(_inputs(_employee()))
    assert got[DARFUR_NAME] == LEGAL and got[OBS1000_NAME] == LEGAL
    cr = [a for a in fop.ANNOTATIONS if a["page"] == 15]
    assert len(cr) == 1 and cr[0]["key"] == "legal_name", cr
    assert fop.load_profile()[cr[0]["key"]] == LEGAL


# ---------- the template ----------

def test_template_has_no_prefilled_signer():
    with open(TEMPLATE, encoding="utf-8") as fh:
        t = json.load(fh)
    assert "signature" not in t.get("rep", {}), "template carries a typed signature"
    assert not any(str(v).strip() for v in t.get("signer", {}).values()), t.get("signer")


def test_no_signer_stops_missing():
    msg = _exit_message(_inputs({}))
    assert msg.startswith("[MISSING — NEEDS INPUT] Signer"), msg
    with open(TEMPLATE, encoding="utf-8") as fh:
        assert _exit_message(json.load(fh)).startswith("[MISSING — NEEDS INPUT]")


def test_signer_without_email_stops_missing():
    assert _exit_message(_inputs({"name": "Test Rep", "title": "x"})).startswith(
        "[MISSING — NEEDS INPUT]")


# ---------- BBS employees only ----------

def test_non_bbs_signer_refused():
    msg = _exit_message(_inputs({"name": "Agency Buyer", "email": "buyer@cdcr.ca.gov"}))
    assert msg.startswith("REFUSED"), msg


def test_nameless_signer_with_non_bbs_email_refused():
    """The domain check runs before the name check."""
    assert _exit_message(_inputs({"email": "buyer@cdcr.ca.gov"})).startswith("REFUSED")


def test_double_at_refused():
    msg = _exit_message(_inputs({"name": "X", "email": "x@evil.com@" + DOMAIN}))
    assert msg.startswith("REFUSED"), msg


def test_non_ascii_lookalike_email_refused():
    # KELVIN SIGN (U+212A) lower-cases to "k"; it must not pass as a BBS address
    msg = _exit_message(_inputs({"name": "Kim", "email": "\u212aim@" + DOMAIN}))
    assert msg.startswith("REFUSED"), msg


def test_lookalike_domain_refused():
    msg = _exit_message(_inputs({"name": "X", "email": "x@evil" + DOMAIN}))
    assert msg.startswith("REFUSED"), msg


# ---------- delegates ----------

def test_delegate_signer_signs_all_three_lines():
    inp = _inputs(_parker())
    got = _fields(inp)
    _assert_signed(got, inp, "Parker Marshall")
    assert got[CR_PRINT] == "Parker Marshall" and got[CR_TITLE] == "Sales Manager"


def test_parker_via_recorded_alias_signs():
    alias = _delegate("Parker Marshall")["aliases"][0]
    inp = _inputs(_parker(email=alias))
    _assert_signed(_fields(inp), inp, "Parker Marshall")


def test_rep_names_parker_on_a_bid_kim_prepared():
    inp = _inputs(_parker(), rep=KIM_REP)
    got = _fields(inp)
    _assert_signed(got, inp, "Parker Marshall")
    assert got["OBS RFQ 4007(B) - Business Contact Person"] == "Kim Quezon"


def test_parkers_name_with_another_email_is_flagged_as_email_mismatch():
    inp = _inputs(_parker(email="parker.m@" + DOMAIN))
    _assert_blank(_fields(inp), inp)
    block = fop.signer_confirmation(fop.load_profile(), inp)
    assert any("email does not match the delegate's recorded address" in l for l in block), block
    assert not any("not a signature delegate" in l for l in block)


def test_delegate_email_with_another_name_is_not_applied():
    inp = _inputs(_employee(email=_delegate("Parker Marshall")["email"]))
    _assert_blank(_fields(inp))


def test_signature_text_is_never_free_text():
    """A typed `signature` in the inputs is ignored; the delegate's PNG is applied."""
    inp = _inputs(_parker(name="parker   marshall", signature="Somebody Else"))
    inp["rep"]["signature"] = "Somebody Else"
    got = _fields(inp)
    _assert_signed(got, inp, "Parker Marshall")
    assert "Somebody Else" not in got.values()


# ---------- any other BBS employee ----------

def test_non_delegate_signer_blank_and_flagged_on_all_three_lines():
    signer = _employee()
    inp = _inputs(signer)
    got = _fields(inp)
    _assert_blank(got)
    assert got[CR_PRINT] == signer["name"] and got[CR_TITLE] == signer["title"]
    block = fop.signer_confirmation(fop.load_profile(), inp)
    flag = [l for l in block if "SIGNATURE REQUIRED" in l]
    assert len(flag) == 1 and signer["name"] in flag[0], flag
    for line in SIGNED:
        assert line in flag[0], line


def test_non_delegate_asking_for_a_delegates_name_gets_nothing():
    for d in DELEGATES:
        got = _fields(_inputs(_employee(signature=d["name"])))
        _assert_blank(got)


def test_confirmation_block_format():
    inp = _inputs(_employee())
    first = fop.signer_confirmation(fop.load_profile(), inp)[0]
    assert first.startswith("Signer: Test Rep <test.rep@%s> — applied to: " % DOMAIN), first
    assert ("CalRecycle 74, OBS 4007(B) Bidder, Darfur OBS 1500, OBS 1000 "
            "(blank for hand signature)") in first
    assert "CalRecycle 74 PCRC/SABRC = NA/NA — confirm before sending." in first
    inp = _inputs(_parker())
    assert "(delegated signature applied)" in fop.signer_confirmation(fop.load_profile(), inp)[0]


# ---------- the profile's delegation ----------

def test_delegation_roles_resolve_to_representatives():
    roles = VP["signature_delegation"]["delegates"]
    reps = {r["role"]: r for r in VP["authorized_representatives"]}
    # The six (Parker, 2026-10-01): Griffin, Parker, Joey, Kim, Aanya, Jackson.
    assert sorted(reps[r]["name"] for r in roles) == sorted([
        "Griffin Forsyth", "Parker Marshall", "Joey Magliato", "Kim Quezon",
        "Aanya Samarasinghe", "Jackson Dalton"]), roles
    assert [d["name"] for d in DELEGATES] == [reps[r]["name"] for r in roles]
    assert "pmarshall@" + DOMAIN in _delegate("Parker Marshall")["aliases"]
    for r in roles:
        img = reps[r]["signature_image"]
        assert img is None or img.startswith("MASTER/Signatures/"), (r, img)
    assert "signature_image" not in VP["default_rep"], "Parker's image moved to sales_manager"
    for name in ("Joyce Newell", "Jeff Azar", "Amy Leath"):
        assert name not in [reps[r]["name"] for r in roles], name


def test_obs1000_is_a_rep_signed_line():
    assert "OBS 1000" in fop.SIGNER_LINES
    assert _plan(_inputs(_parker()))["OBS 1000"]["line"] == "rep"


# ---------- DV-owner lines ----------

def test_dv_owner_lines_stay_jacksons_whoever_signs():
    owner = next(r for r in VP["authorized_representatives"] if r["role"] == "dvbe_owner")
    inp = _inputs(_employee(), rep=KIM_REP)
    got = _fields(inp)
    _never_typed(got)
    plan = _plan(inp)
    for line, (_sig, date) in OWNER_SIGNED.items():
        assert plan[line]["delegate"]["name"] == owner["name"], line
        assert got[date] == inp["signature_date"], line


# ---------- the limit (R1b) ----------

def test_limit_just_under_signs_every_line():
    inp = _inputs(_parker())
    inp["quote_total_incl_tax"] = "$" + format(LIMIT - 0.01, ",.2f")
    assert all(ln["delegate"] for ln in _plan(inp).values())


def test_limit_at_over_missing_or_unreadable_withholds_every_line():
    for total in (LIMIT, LIMIT + 0.01, "$250,000.00" if LIMIT == 250000 else LIMIT, None, "",
                  "TBD", -5):
        inp = _inputs(_parker())
        inp["quote_total_incl_tax"] = total
        plan = _plan(inp)
        assert all(ln["delegate"] is None for ln in plan.values()), total
        got = _fields(inp)
        _never_typed(got)
        for _sig, date in list(SIGNED.values()) + list(OWNER_SIGNED.values()):
            assert date not in got, (total, date)
        block = fop.signer_confirmation(fop.load_profile(), inp)
        assert sum("SIGNATURE REQUIRED" in l for l in block) == len(plan), (total, block)


def test_missing_png_stops_before_any_packet():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        inp = _inputs(_parker())
        inp["master_root"] = d          # an empty MASTER: no PNG in Signatures/
        plan = fop.signing_plan(fop.load_profile(), inp)
        try:
            fop.check_images(plan, inp)
        except SystemExit as e:
            assert "SIGNATURE REQUIRED" in str(e.code) and "No packet written" in str(e.code)
        else:
            raise AssertionError("a missing PNG must stop the run")


def test_a_delegate_with_no_png_on_file_gets_blank_flagged_rep_lines():
    if fitz is None:  # _pngs() draws the stand-in signature images with PyMuPDF
        return
    import tempfile
    kim = _delegate("Kim Quezon")
    assert kim["signature_image"] is None
    with tempfile.TemporaryDirectory() as d:
        inp = _inputs({"name": kim["name"], "title": "Account Manager", "email": kim["email"]})
        inp["master_root"] = os.path.join(d, "Black Box Safety - MASTER")
        _pngs(inp["master_root"])
        plan = fop.signing_plan(fop.load_profile(), inp)
        fop.check_images(plan, inp)                       # no stop
        by = {ln["label"]: ln for ln in plan["lines"]}
        for line in SIGNED:
            assert by[line]["delegate"] is None, line
            assert "Kim Quezon): no signature image on file yet" in by[line]["flag"], line
        for line in OWNER_SIGNED:                         # Jackson's PNG is on file
            assert by[line]["delegate"]["role"] == "dvbe_owner", line
        got = fop.build_field_values(fop.load_profile(), inp, plan)
        values = {f["field_id"]: f["value"] for f in got}
        for _sig, date in SIGNED.values():
            assert date not in values, date


def test_printed_grand_total_must_agree_with_the_quote_total():
    inp = _inputs(_parker())
    printed = fop.worksheet_total(inp)
    assert printed > 0
    inp["quote_total_incl_tax"] = round(printed - 1, 2)           # quote total below the worksheet
    assert all(ln["delegate"] is None for ln in _plan(inp).values())
    inp["quote_total_incl_tax"] = round(printed * 1.0775, 2)       # plus tax: fine
    assert all(ln["delegate"] for ln in _plan(inp).values())
    big = dict(inp, line_items=[dict(inp["line_items"][0], qty=1, unit_price=LIMIT)])
    big["quote_total_incl_tax"] = LIMIT - 0.01                     # typed under, printed at the limit
    assert all(ln["delegate"] is None for ln in _plan(big).values())


def _signing_inputs(d):
    inp = _inputs(_parker())
    inp["master_root"] = os.path.join(d, "Black Box Safety - MASTER")
    _pngs(inp["master_root"])
    return inp


def _stamp_on(pdf, inp):
    """stamp_signatures on the packet at pdf, in memory, as main() runs it.
    Returns (flags, stamped page numbers, widget names left)."""
    plan = fop.signing_plan(fop.load_profile(), inp)
    fop.check_images(plan, inp)
    doc = fop._signing().open_pdf(pdf)  # by bytes: no Windows lock on the temp dir
    try:
        flags = fop.stamp_signatures(doc, plan)
        stamped = [p.number + 1 for p in doc if p.get_images()]
        left = [w.field_name for p in doc for w in (p.widgets() or [])]
    finally:
        doc.close()
    return flags, stamped, left


def test_stamping_flags_a_page_the_form_table_cannot_identify():
    if fitz is None:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pdf = os.path.join(d, "p.pdf")
        _synthetic_packet(pdf, pd843_header=None)
        flags, _, _ = _stamp_on(pdf, _signing_inputs(d))
        assert len(flags) == 1 and "page 21 is not identified as PD843" in flags[0], flags


def _synthetic_packet(path, obs1000_sigs=1, pd843_header="PD843"):
    """24 pages; the signature pages carry the form table's markers and fields."""
    fcf = fop._signing()
    table = fcf.load_form_table()
    by_page = {ln[2]: ln for ln in fop.SIGNATURE_LINES}
    doc = fitz.open()
    for pno in range(1, 25):
        page = doc.new_page()
        ln = by_page.get(pno)
        if not ln:
            continue
        kind = pd843_header if pno == 21 else ln[5]
        if kind:
            page.insert_text((40, 40), " ".join(table[kind]["markers"]), fontsize=9)
        names = [ln[1]] if ln[1] else ["OBS 1000 sig %d" % i for i in range(obs1000_sigs)]
        for i, name in enumerate(names):
            w = fitz.Widget()
            w.field_name, w.rect = name, fitz.Rect(40, 80 + 30 * i, 300, 98 + 30 * i)
            w.field_type = fitz.PDF_WIDGET_TYPE_SIGNATURE if not ln[1] else fitz.PDF_WIDGET_TYPE_TEXT
            page.add_widget(w)
    doc.save(path)
    doc.close()


def _pngs(root):
    fcf = fop._signing()
    for d in DELEGATES:
        if d["signature_image"]:
            path = fcf.resolve_sig_path(d["signature_image"], root)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 20), False)
            pix.clear_with(0)
            pix.save(path)


def test_stamping_puts_a_png_on_every_line_and_no_text():
    if fitz is None:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pdf = os.path.join(d, "p.pdf")
        _synthetic_packet(pdf)
        flags, stamped, left = _stamp_on(pdf, _signing_inputs(d))
        assert flags == [], flags
        assert stamped == [2, 15, 16, 19, 21, 24], stamped
        assert left == [], left


def test_stamping_flags_obs1000_when_its_field_is_ambiguous():
    if fitz is None:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pdf = os.path.join(d, "p.pdf")
        _synthetic_packet(pdf, obs1000_sigs=2)
        flags, _, _ = _stamp_on(pdf, _signing_inputs(d))
        assert len(flags) == 1 and "OBS 1000" in flags[0] and "found 2" in flags[0], flags


def test_stamping_stops_when_a_signature_page_reads_as_another_form():
    if fitz is None:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pdf = os.path.join(d, "p.pdf")
        _synthetic_packet(pdf, pd843_header="CalRecycle74")
        try:
            _stamp_on(pdf, _signing_inputs(d))
        except SystemExit as e:
            assert "page 21 reads as CalRecycle74, not PD843" in str(e.code), e.code
        else:
            raise AssertionError("a moved page must stop the run")


# The whole run, as a rep runs it: blank packet + inputs.json -> one packet.
# bbs-sales 0.16.10 died on every signed run on Windows (Kim, CDCR CMC-12-01-26):
# PyMuPDF still held a scratch copy of the packet open, and Windows will not
# rename over or delete an open file. Linux allows both, so nothing here saw it.
# Since 0.16.11 the packet is filled, annotated and signed in memory and written
# once through fill_ca_forms.write_pdf (whose lock handling is tested in
# naspo-quote's test_fill_ca_forms.py). These pin the run end to end; on the
# Windows CI runner the locks are real.

def _full_blank(path, inp, **packet):
    """A stand-in for the blank CDCR packet: _synthetic_packet's signature pages
    plus a widget for every field the filler writes, on that field's page.
    Real CDCR names go in through /T, because PyMuPDF 2.x's add_widget rejects
    some of them (it splits on "." and leaves parentheses unbalanced)."""
    _synthetic_packet(path, **packet)
    with open(path, "rb") as fh:
        doc = fitz.open(stream=fh.read(), filetype="pdf")
    plan = fop.signing_plan(fop.load_profile(), inp)
    per_page = {}
    for i, fv in enumerate(fop.build_field_values(fop.load_profile(), inp, plan)):
        k = per_page[fv["page"]] = per_page.get(fv["page"], 0) + 1
        placeholder = "stand-in %d" % i
        w = fitz.Widget()
        w.field_name = placeholder
        w.rect = fitz.Rect(320, 100 + 16 * k, 560, 112 + 16 * k)
        w.field_type = (fitz.PDF_WIDGET_TYPE_CHECKBOX if str(fv["value"]).startswith("/")
                        else fitz.PDF_WIDGET_TYPE_TEXT)
        xref = doc[fv["page"] - 1].add_widget(w).xref
        # 1.x puts /T on the widget; 2.x on a parent field it creates. Rename
        # whichever object carries the placeholder.
        while doc.xref_get_key(xref, "T") != ("string", placeholder):
            parent = doc.xref_get_key(xref, "Parent")
            assert parent[0] == "xref", "no field carries %r" % placeholder
            xref = int(parent[1].split()[0])
        doc.xref_set_key(xref, "T", fitz.get_pdf_str(fv["field_id"]))
    doc.save(path)
    doc.close()


def _run_packet(d, make_deal=True, **packet):
    """Run main() on a stand-in packet. Returns (deal folder, printed, exit)."""
    inp = _signing_inputs(d)
    blank = os.path.join(d, "blank.pdf")
    _full_blank(blank, inp, **packet)
    inputs = os.path.join(d, "inputs.json")
    with open(inputs, "w", encoding="utf-8") as fh:
        json.dump(inp, fh)
    deal = os.path.join(d, "deal")
    if make_deal:
        os.makedirs(deal)
    argv, out, code = sys.argv, io.StringIO(), None
    sys.argv = ["fill_obs_packet.py", blank, inputs, os.path.join(deal, "packet.pdf")]
    try:
        with contextlib.redirect_stdout(out):
            fop.main()
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = argv
    return deal, out.getvalue(), code


def test_a_run_writes_one_signed_packet_and_nothing_else():
    if not RUNNABLE:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        real_open, by_path = fitz.open, []

        def spy(*args, **kw):
            if args and isinstance(args[0], (str, os.PathLike)):
                by_path.append(args[0])
            return real_open(*args, **kw)

        fitz.open = spy
        try:
            deal, printed, code = _run_packet(d)
        finally:
            fitz.open = real_open
        assert code is None, code
        assert by_path == [], "PyMuPDF opened the packet by path: %r" % by_path
        assert os.listdir(deal) == ["packet.pdf"], os.listdir(deal)
        assert "Signatures stamped: 6" in printed, printed
        doc = fop._signing().open_pdf(os.path.join(deal, "packet.pdf"))
        try:
            stamped = [p.number + 1 for p in doc if p.get_images()]
            first_page = doc[1].get_text()
            dvbe = [w.field_value for w in doc[1].widgets()
                    if w.field_name == "OBS RFQ 4007(B) - DVBE Checkbox"]
        finally:
            doc.close()
        assert stamped == [2, 15, 16, 19, 21, 24], stamped
        assert LEGAL in first_page, "the Business Name annotation is missing"
        assert dvbe and dvbe[0] not in ("", "Off", False), dvbe


def test_a_run_that_stops_writes_nothing():
    if not RUNNABLE:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        deal, _printed, code = _run_packet(d, pd843_header="CalRecycle74")
        assert "No packet written" in str(code), code
        assert os.listdir(deal) == [], os.listdir(deal)


def test_a_run_as_windows_runs_it_keeps_dashes_and_prints_flags():
    """The script run as Claude Code runs it, with Windows' defaults forced on:
    a piped stdout in cp1252 (no ⚑), and every text-mode open() without an
    encoding made an error (on Windows it would read UTF-8 as cp1252). The
    inputs come with a byte-order mark, as Notepad can save them, and a dash and
    a curly apostrophe that must reach the packet exactly as written."""
    if not RUNNABLE:
        return
    if sys.version_info < (3, 10):
        return  # -X warn_default_encoding arrived in 3.10
    import subprocess
    import tempfile
    summary = "Breakaway lanyards — 36’’, black"
    with tempfile.TemporaryDirectory() as d:
        inp = _signing_inputs(d)
        inp["product_summary"] = summary
        blank = os.path.join(d, "blank.pdf")
        _full_blank(blank, inp, obs1000_sigs=2)  # an ambiguous OBS 1000 -> a ⚑ line
        inputs = os.path.join(d, "inputs.json")
        with open(inputs, "w", encoding="utf-8-sig") as fh:
            json.dump(inp, fh, ensure_ascii=False)
        out = os.path.join(d, "packet.pdf")
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        run = subprocess.run(
            [sys.executable, "-X", "warn_default_encoding",
             "-W", "error::EncodingWarning:__main__",
             "-W", "error::EncodingWarning:fill_ca_forms",
             os.path.join(HERE, "fill_obs_packet.py"), blank, inputs, out],
            capture_output=True, env=env)
        stdout = run.stdout.decode("utf-8")
        assert run.returncode == 0, (stdout, run.stderr.decode("utf-8", "replace"))
        assert "⚑ SIGNATURE REQUIRED — OBS 1000" in stdout, stdout
        doc = fop._signing().open_pdf(out)
        try:
            got = [w.field_value for p in doc for w in (p.widgets() or [])
                   if w.field_name == "DVBE Dec. DGS PD 843 - Desc"]
        finally:
            doc.close()
        assert got == [summary], got


def test_a_run_under_windows_file_locking():
    """On Linux, emulate Windows: os.replace and os.remove refuse a file this
    process still holds open. On Windows the OS enforces it for real."""
    if not RUNNABLE:
        return
    import tempfile
    fd_dir = "/proc/self/fd"
    if os.name != "nt" and not os.path.isdir(fd_dir):
        return  # no way to see open files here; the Windows CI runner covers it

    def held(path):
        if os.name == "nt" or not os.path.exists(path):
            return False
        path = os.path.realpath(path)
        for fd in os.listdir(fd_dir):
            try:
                if os.path.realpath(os.readlink(os.path.join(fd_dir, fd))) == path:
                    return True
            except OSError:
                pass
        return False

    real_replace, real_remove = os.replace, os.remove

    def replace(src, dst):
        if held(src) or held(dst):
            raise PermissionError(13, "Access is denied (emulated): %s -> %s" % (src, dst))
        return real_replace(src, dst)

    def remove(path):
        if held(path):
            raise PermissionError(32, "in use by another process (emulated): %s" % path)
        return real_remove(path)

    with tempfile.TemporaryDirectory() as d:
        os.replace, os.remove = replace, remove
        try:
            deal, _printed, code = _run_packet(d)
        finally:
            os.replace, os.remove = real_replace, real_remove
        assert code is None, code
        assert os.listdir(deal) == ["packet.pdf"], os.listdir(deal)


def test_a_mistyped_deal_folder_stops_and_creates_nothing():
    """Before 0.16.16 a missing output folder failed the run; 0.16.16's write_pdf
    created it, so a typo in the deal path put the signed packet in a new folder
    nobody would look in. The run must stop, and make no folder."""
    if not RUNNABLE:
        return
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        deal, _printed, code = _run_packet(d, make_deal=False)
        assert code and str(code).startswith("STOP:"), code
        assert "does not exist" in str(code) and "No packet written" in str(code), code
        assert not os.path.exists(deal), "the run created the mistyped folder"


def test_pymupdf_2x_stops_main_before_anything_is_written():
    """Packet B is held to the engine's verified PyMuPDF window, as the NASPO filler
    and Packet C are. Modelled on naspo-quote's test of the same name."""
    if fitz is None:
        return  # require_dependencies() stops first without PyMuPDF installed
    import tempfile
    engine = fop._signing()

    class Fitz2:
        VersionBind = "2.2"

        @staticmethod
        def open(*args, **kw):
            raise AssertionError("main() opened a PDF on PyMuPDF 2.x")

    with tempfile.TemporaryDirectory() as d:
        deal = os.path.join(d, "deal")
        os.makedirs(deal)
        inputs = os.path.join(d, "inputs.json")
        with open(inputs, "w", encoding="utf-8") as fh:
            json.dump(_signing_inputs(d), fh)
        argv, real, code = sys.argv, engine.fitz, None
        sys.argv = ["fill_obs_packet.py", os.path.join(d, "blank.pdf"), inputs,
                    os.path.join(deal, "packet.pdf")]
        engine.fitz = Fitz2
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                fop.main()
        except SystemExit as e:
            code = e.code
        finally:
            sys.argv, engine.fitz = argv, real
        assert code and str(code).startswith("STOP: PyMuPDF 2.2 is installed"), code
        assert engine.PYMUPDF_SPEC in str(code), code
        assert os.listdir(deal) == [], os.listdir(deal)


def main():
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = []
    for name, fn in tests:
        try:
            fn()
        except Exception:
            failed.append(name)
            print("FAIL %s" % name)
            traceback.print_exc()
        else:
            print("ok   %s" % name)
    print("\n%d/%d passed" % (len(tests) - len(failed), len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
