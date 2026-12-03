"""pdf_fixture.py — build a stand-in California form for the tests, one field at a time,
as raw PDF objects. Test support only: nothing here runs during a fill.

Not PyMuPDF's Page.add_widget. From PyMuPDF 2.0 that call splits a field name on "." into
a field hierarchy and writes each part into the PDF unescaped, so a real ID such as STD
204's "MAILING ADDRESS (number, street, apt. or suite no.) ..." or OBS 4007(C)'s
"OBS RFQ 4007C) - Bidder Signature" either fails to build or becomes a different field
than the blank carries, and every other name gains a parent field it never had. Writing
the objects directly gives the same file on every PyMuPDF, shaped the way the real blanks
are: one field-widget per name, or, with `tree=True`, a dotted name filed the way Acrobat
filed it on the DGS STD 204 (payee name and address): each part before a "." is an
ancestor field holding only its /T, and the widget holds the last part, its type and its
own default appearance.

    form = Form()
    page = form.page("STATE OF CALIFORNIA ... header markers", height=1400)
    form.field(page, "Print Name", "text", (30, 60, 400, 74), value="prefilled")
    form.field(page, "I declare ...", "radio", (30, 80, 42, 92), on="DVBE is a broker")
    form.field(page, "MAILING ADDRESS (... apt. or suite no.) ...", "text", rect, tree=True)
    form.save(path)

Rectangles are (x0, y0, x1, y1) with y measured down from the top, as fitz.Rect is.
PyMuPDF comes from the engine (fill_ca_forms.fitz), so the fixture is built with the same
library the fill under test uses.
"""
from fill_ca_forms import fitz

TEXT_DA = "0 g /Helv 10 Tf"


def _text(s):
    """A PDF text string any name survives: UTF-16BE with its byte-order mark, hex-coded."""
    return "<FEFF" + str(s).encode("utf-16-be").hex().upper() + ">"


def _name(s):
    """A PDF name object, with every character outside the plain set #-escaped."""
    return "/" + "".join(c if c.isascii() and c.isalnum() else "#%02X" % ord(c)
                         for c in str(s))


class Form:
    def __init__(self):
        self.doc = fitz.open()
        self._fields = []
        self._annots = {}
        self._helv = self._obj("<</Type/Font/Subtype/Type1/BaseFont/Helvetica"
                               "/Encoding/WinAnsiEncoding>>")

    def _obj(self, source, stream=None):
        xref = self.doc.get_new_xref()
        self.doc.update_object(xref, source)
        if stream is not None:
            self.doc.update_stream(xref, stream)
        return xref

    def page(self, header="", height=792, fontsize=8):
        page = self.doc.new_page(height=height)
        if header:
            page.insert_text((30, 30), header, fontsize=fontsize)
        return page

    def _appearance(self, rect):
        """/AP with an `on` and an Off look; returns the source to splice in for state `on`."""
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        box = "<</Type/XObject/Subtype/Form/BBox[0 0 %g %g]/Resources<<>>>>" % (w, h)
        on = self._obj(box, b"0 g 2 2 %g %g re f" % (w - 4, h - 4))
        off = self._obj(box, b"")
        return lambda state: "/AP<</N<<%s %d 0 R/Off %d 0 R>>>>" % (_name(state), on, off)

    def field(self, page, name, kind, rect, value=None, on="Yes", tree=False, da=TEXT_DA):
        """Add one field. kind: text, check, radio or sig. `value` prefills a text field.
        `on` is a button's on-state as written, e.g. "DVBE is a broker or agent"."""
        height = page.rect.height
        x0, y0, x1, y1 = rect
        widget = ("/Type/Annot/Subtype/Widget/F 4/P %d 0 R/Rect[%g %g %g %g]"
                  % (page.xref, x0, height - y1, x1, height - y0))
        if kind == "text":
            own = "/FT/Tx/DA(%s)" % da + ("/V%s" % _text(value) if value else "")
        elif kind == "check":
            own = "/FT/Btn/V/Off"
            widget += "/AS/Off" + self._appearance(rect)(on)
        elif kind == "radio":   # as on DGS PD 843: no /V until one is chosen
            own = "/FT/Btn/Ff 49152"
            widget += "/AS/Off" + self._appearance(rect)(on)
        elif kind == "sig":
            own = "/FT/Sig"
        else:
            raise ValueError("unknown field kind %r" % kind)
        parts = str(name).split(".") if tree else [str(name)]
        if tree and len(parts) < 2:
            raise ValueError("tree=True needs a dotted name, got %r" % name)
        parent = None
        for part in parts[:-1]:
            node = self._obj("<</T%s%s>>" % (_text(part),
                                             "/Parent %d 0 R" % parent if parent else ""))
            if parent:
                self.doc.xref_set_key(parent, "Kids", "[%d 0 R]" % node)
            else:
                top = node
            parent = node
        annot = self._obj("<<%s/T%s%s%s>>" % (widget, _text(parts[-1]), own,
                                              "/Parent %d 0 R" % parent if parent else ""))
        if parent:
            self.doc.xref_set_key(parent, "Kids", "[%d 0 R]" % annot)
        field = top if parent else annot
        self._fields.append(field)
        self._annots.setdefault(page.number, []).append(annot)
        return annot

    def save(self, path):
        for pno, annots in self._annots.items():
            self.doc.xref_set_key(self.doc[pno].xref, "Annots",
                                  "[%s]" % " ".join("%d 0 R" % a for a in annots))
        self.doc.xref_set_key(
            self.doc.pdf_catalog(), "AcroForm",
            "<</Fields[%s]/DA(/Helv 0 Tf 0 g)/DR<</Font<</Helv %d 0 R>>>>>>"
            % (" ".join("%d 0 R" % f for f in self._fields), self._helv))
        self.doc.save(path)
        self.doc.close()
