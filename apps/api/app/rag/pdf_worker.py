"""Short-lived parser. Read one bounded PDF on stdin and return JSON only."""

import json
import sys

import pymupdf


def extract(data: bytes, max_pages: int) -> dict:
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if not pdf.is_pdf or pdf.needs_pass or pdf.metadata.get("encryption"):
            return {"error": "Encrypted PDFs are unsupported"}
        if not pdf.page_count or pdf.is_repaired:
            return {"error": "Corrupt or empty PDF"}
        if pdf.page_count > max_pages:
            return {"error": "PDF exceeds page limit"}
        pages = []
        ocr = []
        total = 0
        for page in pdf:
            text = page.get_text("text", sort=True).replace("\x00", "")
            total += len(text)
            if total > 2_000_000:
                return {"error": "PDF exceeds the extracted text limit"}
            if not text.strip() and (page.get_images() or page.get_image_info()):
                ocr.append(page.number + 1)
            pages.append(text)
        details = {
            key: value[:512]
            for key, value in pdf.metadata.items()
            if isinstance(value, str) and value
        }
        return {"pages": pages, "details": details, "ocr_pages": ocr}


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    try:
        result = extract(sys.stdin.buffer.read(), int(sys.argv[1]))
    except Exception:
        result = {"error": "Invalid or corrupted PDF"}
    print(json.dumps(result))
