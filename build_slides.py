# /// script
# dependencies = ["python-pptx>=1.0", "pillow"]
# ///
"""ОНМД МКР deck builder (copied from the СІР deck builder). PowerPoint version of a deck (same content modules as build.py), with speaker notes on every slide.
Style copies the user's Edge AI example: white, Arial, dark-blue titles, plain bullets, slide numbers.

uv run build_pptx.py iso_content Трепалін_КІ-61мп_доповідь1_ISO31000
"""
import importlib
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Pt

NAVY, GRAY, BLACK = RGBColor(0x1F, 0x3A, 0x68), RGBColor(0x55, 0x55, 0x55), RGBColor(0x22, 0x22, 0x22)
W, H = 12192000, 6858000
L, T = Emu(700000), Emu(450000)
CW = W - 2 * L
TEMPLATE = "/Users/yo1am/Documents/University/Edge AI Running Neural Networks on Small Devices.pptx"


def text(slide, x, y, w, h, lines, size, color=BLACK, bold=False, align=None, bullets=False, numbered=False):
    tf = slide.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        prefix = f"{i + 1}. " if numbered else ("• " if bullets else "")
        r = p.add_run()
        r.text = prefix + line
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Arial", Pt(size), bold, color
        p.space_after = Pt(size * 0.6)
        if align:
            p.alignment = align
    return tf


def head(slide, s):
    text(slide, L, T, CW, Emu(800000), [s["title"]], 32, NAVY, bold=True)
    if s.get("lead"):
        text(slide, L, T + Emu(750000), CW, Emu(450000), [s["lead"]], 16, GRAY)
    return T + Emu(1300000 if s.get("lead") else 1000000)


def build(s, slide, n):
    k = s["kind"]
    if k in ("title", "thanks"):
        top = Emu(2100000 if k == "title" else 2800000)
        text(slide, L, top, CW, Emu(1000000), [s["title"]], (48 if len(s["title"]) <= 30 else 36) if k == "title" else 44, NAVY, True, PP_ALIGN.CENTER)
        if k == "title":
            text(slide, L, top + Emu(1050000), CW, Emu(500000), [s["subtitle"]], 22, align=PP_ALIGN.CENTER)
            text(slide, L, top + Emu(2000000), CW, Emu(1400000), s["meta"], 16, GRAY, align=PP_ALIGN.CENTER)
        return
    y = head(slide, s)
    h = H - y - Emu(500000)
    if k in ("bullets", "conclusion"):
        text(slide, L, y, CW, h, s["items"], 20, bullets=True)
    elif k in ("agenda", "sources"):
        text(slide, L, y, CW, h, s["items"], 20 if k == "agenda" else 14, numbered=True)
    elif k == "stat":
        text(slide, L, y, CW, Emu(800000), [s["big"]], 32, NAVY, True)
        text(slide, L, y + Emu(700000), CW, Emu(400000), [s["caption"]], 16, GRAY)
        text(slide, L, y + Emu(1300000), CW, h - Emu(1300000), [f"{a}: {b}" for a, b in s["side"]], 20, bullets=True)
    elif k == "table":  # a plain list; pptx tables import into Keynote right-aligned and without borders
        text(slide, L, y, CW, h, [f"{a}: {b}" for a, b in s["rows"]], 20, bullets=True)
    elif k == "matrix":
        size = Emu(600000)
        tbl = slide.shapes.add_table(5, 5, L + Emu(300000), y + Emu(350000), size * 5, size * 5).table
        for r in range(5):
            tbl.rows[r].height = size
            for c in range(5):
                tbl.columns[c].width = size
                score = (5 - r) * (c + 1)  # likelihood (top = high) x consequence
                cell = tbl.cell(r, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(0x9F, 0xD3, 0x9B) if score <= 4 else (
                    RGBColor(0xF3, 0xDC, 0x7A) if score <= 12 else RGBColor(0xE8, 0x87, 0x7C))
        text(slide, L + Emu(300000), y, Emu(3000000), Emu(350000), ["↑ Ймовірність"], 14)
        text(slide, L + Emu(300000), y + Emu(350000) + size * 5, size * 5, Emu(350000), ["Наслідки →"], 14, align=PP_ALIGN.CENTER)
        text(slide, L + Emu(4000000), y + Emu(350000), CW - Emu(4000000), h,
             ["Зелена зона: прийняти, стежити", "Жовта: потрібні заходи", "Червона: негайні рішення керівництва"], 20, bullets=True)
    elif k == "image":
        from PIL import Image  # wide charts go full width with a caption line; square ones sit next to the bullets
        iw, ih = Image.open(s["image"]).size
        if iw / ih > 1.6:
            pic_h = min(int(CW * ih / iw), h - Emu(700000))
            slide.shapes.add_picture(s["image"], L + (CW - int(pic_h * iw / ih)) // 2, y, height=pic_h)
            if s.get("items"):
                text(slide, L, y + pic_h + Emu(120000), CW, Emu(600000), ["  ·  ".join(s["items"])], 14, GRAY, align=PP_ALIGN.CENTER)
        else:
            pic = slide.shapes.add_picture(s["image"], L, y, height=h)
            if s.get("items"):
                text(slide, L + pic.width + Emu(300000), y + Emu(400000), CW - pic.width - Emu(300000), h, s["items"], 18, bullets=True)
    else:
        raise ValueError(k)
    text(slide, W - Emu(1000000), H - Emu(500000), Emu(600000), Emu(300000), [str(n)], 12, GRAY, align=PP_ALIGN.RIGHT)


def main():
    module, base = sys.argv[1], sys.argv[2]
    # python-pptx's built-in template does not import into Keynote; the user's own Edge AI deck does, so reuse its package
    prs = Presentation(TEMPLATE)
    ids = prs.slides._sldIdLst
    for sid in list(ids):
        prs.part.drop_rel(sid.rId)
        ids.remove(sid)
    blank = prs.slide_layouts.get_by_name("Title and body")
    slides = [s for s in importlib.import_module(module).SLIDES if s["kind"] != "section"]
    for n, s in enumerate(slides, 1):
        slide = prs.slides.add_slide(blank)
        for ph in list(slide.placeholders):
            ph._element.getparent().remove(ph._element)
        build(s, slide, n)
        slide.notes_slide.notes_text_frame.text = s["notes"].replace("\n\n", "\n")
    out = f"{base}.pptx"
    prs.save(out)
    check = Presentation(out)
    assert len(check.slides) == len(slides) and all(sl.notes_slide.notes_text_frame.text for sl in check.slides)
    print(len(slides), "slides with notes ->", out)


if __name__ == "__main__":
    main()
