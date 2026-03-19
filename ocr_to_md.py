import argparse
import subprocess
import sys
import os
from pathlib import Path

import requests

OCR_API_URL = "https://api.ocr.space/parse/image"


def main(argv):
    ap = argparse.ArgumentParser(description="OCR скан-PDF -> Markdown с локальными изображениями")
    ap.add_argument("input_pdf", type=Path, help="Входной PDF (скан)")
    ap.add_argument("output_md", type=Path, help="Выходной Markdown")
    ap.add_argument("--lang", default="rus", help="Язык OCR (например: rus, eng, rus+eng)")
    ap.add_argument(
        "--ocr-api-key",
        default=os.getenv("OCR_API_KEY", "helloworld"),
        help="API ключ OCR.Space (по умолчанию OCR_API_KEY из окружения или тестовый 'helloworld')",
    )
    ap.add_argument("--images-dir", type=Path, default=Path("images"), help="Каталог для PNG")
    args = ap.parse_args(argv)

    pdf_path = args.input_pdf.resolve()
    out_md_path = args.output_md.resolve()
    images_dir = args.images_dir.resolve()
    images_dir.mkdir(parents=True, exist_ok=True)
    out_md_path.parent.mkdir(parents=True, exist_ok=True)

    prefix = pdf_path.stem
    subprocess.run(["pdftoppm", "-png", str(pdf_path), str(images_dir / prefix)], check=True)

    images = sorted(images_dir.glob(f"{prefix}-*.png"), key=lambda p: int(p.stem.split("-")[-1]))

    page_texts = []
    for img in images:
        with img.open("rb") as f:
            resp = requests.post(
                OCR_API_URL,
                files={"file": ("page.png", f.read())},
                data={
                    "language": args.lang,
                    "apikey": args.ocr_api_key,
                    "isOverlayRequired": False,
                    "scale": True,
                    "isTable": False,
                    "OCREngine": 2,
                },
                timeout=120,
            )
        resp.raise_for_status()
        payload = resp.json()
        results = payload.get("ParsedResults") or []
        text = "\n".join(((r.get("ParsedText") or "").replace("\r\n", "\n").rstrip()) for r in results).strip()
        page_texts.append(text)

    chunks = []
    for i, (txt, img) in enumerate(zip(page_texts, images), start=1):
        if txt:
            chunks.append(txt.strip())
        rel = os.path.relpath(str(img), start=str(out_md_path.parent))
        chunks.append(f"\n![]({Path(rel).as_posix()})\n")

    out_md_path.write_text(("\n\n".join(chunks)).strip() + "\n", encoding="utf-8")
    print(f"Готово: {out_md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
