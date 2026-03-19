# python
import argparse
import re
from pathlib import Path
import pandas as pd

# Паттерны
PART_RE = re.compile(r"^\s*ЧАСТЬ\s+(\d+)\s*$", re.IGNORECASE)
QSTART_RE = re.compile(r"^\s*([BCВС])\s*([0-9]{1,3})\b")
MD_IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
URL_RE = re.compile(r"(https?://\S+)", re.IGNORECASE)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Парсер Markdown в таблицу вопросов (XLSX)")
    ap.add_argument("input_md", type=Path, help="Входной Markdown")
    ap.add_argument("output_xlsx", type=Path, help="Путь к XLSX (например, questions.xlsx)")
    args = ap.parse_args()

    lines = args.input_md.read_text(encoding="utf-8", errors="ignore").splitlines()
    rows = []
    current_part = ""

    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        m_part = PART_RE.match(ln)
        if m_part:
            current_part = m_part.group(1)
            i += 1
            continue

        m_q = QSTART_RE.match(ln)
        if m_q:
            letter = m_q.group(1)
            num = m_q.group(2)
            q_id = f"{letter}{num}"

            block = [ln]
            i += 1
            while i < n and not PART_RE.match(lines[i]) and not QSTART_RE.match(lines[i]):
                block.append(lines[i])
                i += 1

            # Картинка: сначала markdown, потом любая http/https
            img_url = ""
            for s in block:
                mm = MD_IMG_RE.search(s)
                if mm:
                    img_url = mm.group(1).strip()
                    break
            if not img_url:
                for s in block:
                    mm = URL_RE.search(s)
                    if mm:
                        img_url = mm.group(1).strip().rstrip(").,;")
                        break

            # Текст вопроса без картинок и лишних переносов
            block_no_imgs = [MD_IMG_RE.sub("", s) for s in block]
            text = "\n".join(block_no_imgs)
            text = re.sub(r"-\s*\n\s*", "", text)              # "сло-\nво" -> "слово"
            text = re.sub(r"[ \t]+", " ", text)                # множественные пробелы
            text = "\n".join(ln.strip() for ln in text.splitlines()).strip()
            text = re.sub(r"^\s*[BCВС]\s*\d+\s*", "", text)    # убрать префикс "B1"/"C1" в начале

            rows.append({"Часть": current_part, "Номер вопроса": q_id, "Вопрос": text, "Рисунок": img_url})
            continue

        i += 1

    df = pd.DataFrame(rows, columns=["Часть", "Номер вопроса", "Вопрос", "Рисунок"])
    with pd.ExcelWriter(args.output_xlsx, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Вопросы")
        ws = writer.sheets["Вопросы"]
        ws.set_column(0, 0, 8)
        ws.set_column(1, 1, 12)
        ws.set_column(2, 2, 100)
        ws.set_column(3, 3, 80)
    print('Готово')