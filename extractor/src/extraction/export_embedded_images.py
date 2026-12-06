"""Preserve embedded PDF images separately from rendered page images."""
import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

import pypdfium2
from pypdf import PdfReader
from pypdf.errors import DependencyError


def store_asset(destination, data, suffix):
    digest = hashlib.sha256(data).hexdigest()
    path = destination / (digest + suffix)
    path.write_bytes(data)
    return path.relative_to(destination.parent).as_posix(), digest


def decode_single_jbig2(pdf, page_number, expected_size):
    """Decode an unambiguous page image object without rendering page content."""
    with pypdfium2.PdfDocument(pdf) as document:
        page = document[page_number - 1]
        try:
            image, = (obj for obj in page.get_objects() if isinstance(obj, pypdfium2.PdfImage))
            if image.get_px_size() != expected_size:
                raise ValueError(f"Page {page_number}: image object dimensions do not match the XObject")
            bitmap = image.get_bitmap()
            pixels = bitmap.to_pil()
            if pixels.size != expected_size:
                raise ValueError(f"Page {page_number}: decoded image dimensions differ")
            output = BytesIO()
            pixels.save(output, format="PNG")
            return output.getvalue()
        finally:
            page.close()


def image_placement(document, page_number, width, height):
    page = document[page_number - 1]
    try:
        images = [obj for obj in page.get_objects() if isinstance(obj, pypdfium2.PdfImage)]
        if len(images) != 1 or page.get_rotation() or images[0].get_px_size() != (width, height):
            return None
        matrix = images[0].get_matrix()
        a, b, c, d, e, f = matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f
        return [a / width, -c / height, c + e,
                -b / width, d / height, page.get_height() - d - f]
    finally:
        page.close()


def export(folder, pdf):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8-sig"))
    with pdf.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["document"]["sha256"]:
            raise ValueError("PDF does not match the extraction snapshot")
    destination = folder / "embedded_images"
    destination.mkdir(exist_ok=True)
    records = []
    for page, source in enumerate(PdfReader(pdf).pages, 1):
        for ordinal, key in enumerate(source.images.keys(), 1):
            record = {"pdf_page": page, "ordinal": ordinal, "source_name": key}
            
            if isinstance(key, str) and key.startswith("/"):
                resource = source["/Resources"]["/XObject"][key]
                raw_path, raw_digest = store_asset(destination, resource._data, ".pdfstream")
                filters = resource.get("/Filter", [])
                if isinstance(filters, str):
                    filters = [filters]
                record.update(raw_stream_path=raw_path, raw_stream_sha256=raw_digest,
                              pdf_filters=list(filters), width_px=int(resource["/Width"]),
                              height_px=int(resource["/Height"]))
                parameters = resource.get("/DecodeParms")
                if "/JBIG2Decode" in filters and parameters:
                    raise ValueError(f"Page {page}: JBIG2 decode parameters require separate preservation")
            if record.get("pdf_filters") == ["/JBIG2Decode"] and len(source.images.keys()) == 1:
                size = record["width_px"], record["height_px"]
                data = decode_single_jbig2(pdf, page, size)
                path, digest = store_asset(destination, data, ".png")
                records.append({**record, "status": "extracted", "image_path": path, "sha256": digest,
                                "decode_method": "pdfium_image_bitmap"})
                continue
            try:
                item = source.images[key]
            except DependencyError as error:
                records.append({**record, "status": "encoded_stream_only" if "raw_stream_path" in record
                                else "rendered_page_only", "decode_error": str(error)})
                continue
            path, digest = store_asset(destination, item.data, Path(item.name).suffix)
            width, height = item.image.size
            records.append({
                **record, "source_name": item.name,
                "status": "extracted",
                "image_path": path, "sha256": digest,
                "width_px": width, "height_px": height,
            })
    with (folder / "embedded_images.jsonl").open("w", encoding="utf-8", newline="\n") as output:
        with pypdfium2.PdfDocument(pdf) as document:
            for record in records:
                if "width_px" in record:
                    placement = image_placement(document, record["pdf_page"], record["width_px"], record["height_px"])
                    if placement is not None:
                        record["pixel_to_page_affine"] = placement
                output.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    export(args.folder, args.pdf)
