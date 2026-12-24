"""Uploads that are small as files but huge once opened are refused, and big honest photos are handled cheaply."""
import io
import zipfile

import pytest
from PIL import Image

from web import fotos_chat, inbody_lectura


def _png(mode, size, color=0):
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, "PNG")
    return out.getvalue()


def test_chat_photo_over_the_pixel_budget_is_refused():
    side = int((fotos_chat.MAX_PIXELES + 2_000_000) ** 0.5) + 1
    assert side * side < 60_000_000   # the old limit let this through
    with pytest.raises(fotos_chat.FotoInvalida) as error:
        fotos_chat.recodificar(_png("1", (side, side)))
    assert error.value.args[0] == "foto_grande"


def test_chat_photo_keeps_orientation_alpha_and_palette_after_the_cheap_path():
    # EXIF orientation 6 (rotate): a 400x200 file shows as 200x400.
    exif = Image.Exif()
    exif[0x0112] = 6
    out = io.BytesIO()
    Image.new("RGB", (400, 200), (10, 200, 10)).save(out, "JPEG", exif=exif.tobytes())
    _, width, height = fotos_chat.recodificar(out.getvalue())
    assert (width, height) == (200, 400)
    # Bigger than LADO: reduced to fit, proportions kept.
    _, width, height = fotos_chat.recodificar(_png("RGB", (4000, 2000), (9, 9, 9)))
    assert (width, height) == (fotos_chat.LADO, fotos_chat.LADO // 2)
    # Transparent pixels (RGBA and palette) end up white, not black.
    for data in (_png("RGBA", (40, 20), (0, 0, 255, 0)), _palette_png_with_transparency()):
        jpeg, _, _ = fotos_chat.recodificar(data)
        assert min(Image.open(io.BytesIO(jpeg)).convert("RGB").getpixel((5, 5))) > 240


def _palette_png_with_transparency():
    im = Image.new("P", (40, 20), 0)
    im.putpalette([0, 0, 255] + [0] * 765)
    out = io.BytesIO()
    im.save(out, "PNG", transparency=0)
    return out.getvalue()


def _xlsx_with(member_bytes: int) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<workbook/>")
        z.writestr("xl/worksheets/sheet1.xml", b" " * member_bytes)
    return out.getvalue()


def test_spreadsheet_that_inflates_past_the_budget_is_not_accepted():
    bomb = _xlsx_with(inbody_lectura.MAX_XLSX_INFLADO + 1)
    assert len(bomb) < 200_000   # tiny as a file
    assert inbody_lectura.detectar_tipo(bomb) is None
    assert inbody_lectura.detectar_tipo(_xlsx_with(1000)) == "xlsx"


def test_spreadsheet_rows_are_read_up_to_a_cap():
    from openpyxl import Workbook
    book = Workbook(write_only=True)
    sheet = book.create_sheet()
    for i in range(inbody_lectura.MAX_FILAS_HOJA + 50):
        sheet.append([i, "x"])
    out = io.BytesIO()
    book.save(out)
    assert len(inbody_lectura.leer_excel(out.getvalue())) == inbody_lectura.MAX_FILAS_HOJA
    assert len(inbody_lectura._filas_excel_tabla(out.getvalue())) == inbody_lectura.MAX_FILAS_HOJA
