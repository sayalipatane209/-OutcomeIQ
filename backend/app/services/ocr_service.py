import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
import pytesseract
from PIL import Image
from pypdf import PdfReader
from app.core.config import get_settings

settings = get_settings()

# Configure Tesseract executable path for Windows / Linux
_POSSIBLE_TESS_PATHS = [
    settings.TESSERACT_CMD,
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    "/usr/bin/tesseract",
    "/usr/local/bin/tesseract",
]
for _p in _POSSIBLE_TESS_PATHS:
    if _p and os.path.exists(_p):
        pytesseract.pytesseract.tesseract_cmd = _p
        break


def preprocess_image_for_ocr(image_bytes: bytes) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Preprocess image with OpenCV: grayscale, deskew, denoise, CLAHE contrast enhancement."""
    arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode uploaded image.")

    h, w = img.shape[:2]
    # Upscale small images for cleaner character recognition
    if w < 1200:
        scale = 1200.0 / max(1, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Skew estimation on inverted binary mask
    inv = cv2.bitwise_not(gray)
    _, thresh_skew = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(thresh_skew > 0))
    skew_angle = 0.0
    if len(coords) > 100:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = -(angle - 90)
        else:
            angle = -angle
        if 0.5 < abs(angle) < 15.0:
            skew_angle = float(round(angle, 2))
            (ch, cw) = gray.shape[:2]
            M = cv2.getRotationMatrix2D((cw // 2, ch // 2), skew_angle, 1.0)
            gray = cv2.warpAffine(gray, M, (cw, ch), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    # Noise removal + contrast enhancement
    denoised = cv2.GaussianBlur(gray, (3, 3), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    _, binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)

    meta = {"original_width": w, "original_height": h, "skew_corrected_deg": skew_angle}
    return binary, meta


def _ocr_image_bytes(image_bytes: bytes) -> Tuple[str, List[Dict[str, Any]], float, Dict[str, Any]]:
    processed, prep_meta = preprocess_image_for_ocr(image_bytes)
    pil_img = Image.fromarray(processed)

    config = "--psm 6"
    raw_text = pytesseract.image_to_string(pil_img, config=config)
    data = pytesseract.image_to_data(pil_img, config=config, output_type=pytesseract.Output.DICT)

    words: List[Dict[str, Any]] = []
    confs: List[float] = []
    n_items = len(data["text"])
    for i in range(n_items):
        txt = (data["text"][i] or "").strip()
        conf_raw = float(data["conf"][i]) if str(data["conf"][i]) not in ("-1", "") else -1.0
        if txt:
            if conf_raw >= 0:
                confs.append(conf_raw)
            words.append({
                "text": txt,
                "conf": conf_raw,
                "line_num": data["line_num"][i],
                "block_num": data["block_num"][i],
                "top": data["top"][i],
                "left": data["left"][i],
            })

    avg_conf = round(float(np.mean(confs)), 2) if confs else 0.0
    return raw_text, words, avg_conf, prep_meta


def parse_result_rows_from_text(
    raw_text: str,
    words: List[Dict[str, Any]],
    question_numbers: List[str],
    question_max_marks: Dict[str, float],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Parses student identifiers (PRN / Roll No) and marks per question from OCR output.
    Never invents unreadable marks: uncertain/missing marks are flagged for faculty review.
    """
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    warnings: List[str] = []
    rows: List[Dict[str, Any]] = []

    # Build line confidence lookup from Tesseract word data
    line_conf_map: Dict[str, List[float]] = {}
    for w in words:
        if w["conf"] >= 0:
            key = w["text"].lower()
            line_conf_map.setdefault(key, []).append(w["conf"])

    expected_q_count = len(question_numbers)
    prn_regex = re.compile(r"\b(\d{10,16}|PRN\d{4,12}|CSE\d{4,10}|STU\d{3,8})\b", re.IGNORECASE)
    absent_regex = re.compile(r"\b(AB|ABS|ABSENT)\b", re.IGNORECASE)

    for ln in lines:
        # Skip obvious header lines
        lower_ln = ln.lower()
        if any(hdr in lower_ln for hdr in ("prn", "roll", "student name", "course outcome", "subject", "ashokrao", "department", "max marks")):
            if not prn_regex.search(ln):
                continue

        prn_match = prn_regex.search(ln)
        if not prn_match:
            # Check if line starts with roll number + name + numbers
            tokens = re.split(r"[\s|,;]+", ln)
            if len(tokens) < 3 or not re.match(r"^\d{1,4}$", tokens[0]):
                continue
            roll_no = tokens[0]
            prn = ""
            search_start = 1
        else:
            prn = prn_match.group(1)
            tokens = re.split(r"[\s|,;]+", ln)
            roll_no = ""
            for t in tokens[:3]:
                if re.match(r"^\d{1,4}$", t) and t != prn:
                    roll_no = t
                    break
            search_start = 0

        # Extract candidate name and numeric marks from tail of the line
        is_absent_row = bool(absent_regex.search(ln))
        numeric_tokens = re.findall(r"(?<![A-Za-z0-9])(-?\d+(?:\.\d+)?|\bAB\b|\bNA\b|-)(?![A-Za-z0-9])", ln, re.IGNORECASE)
        # Filter out PRN and leading Roll No from numeric tokens
        mark_candidates: List[str] = []
        skipped_prn = False
        skipped_roll = False
        for tok in numeric_tokens:
            if not skipped_prn and prn and tok == prn:
                skipped_prn = True
                continue
            if not skipped_roll and roll_no and tok == roll_no:
                skipped_roll = True
                continue
            if len(tok) >= 8 and tok.isdigit():
                continue
            mark_candidates.append(tok)

        # Extract alphabetic name tokens between roll/PRN and numeric marks
        alpha_tokens = [t for t in tokens[search_start:] if re.match(r"^[A-Za-z.]{2,}$", t) and t.upper() not in ("AB", "ABS", "ABSENT", "NA")]
        student_name = " ".join(alpha_tokens[:4])

        # Compute line confidence
        tok_confs = []
        for t in tokens:
            tok_confs.extend(line_conf_map.get(t.lower(), []))
        row_conf = round(float(np.mean(tok_confs)), 2) if tok_confs else 65.0

        marks_dict: Dict[str, Optional[float]] = {}
        row_warnings: List[str] = []

        if expected_q_count > 0:
            # If line also contains a trailing total column, prefer first expected_q_count marks
            if len(mark_candidates) == expected_q_count + 1:
                mark_candidates = mark_candidates[:expected_q_count]

            for idx, q_no in enumerate(question_numbers):
                max_m = question_max_marks.get(q_no, 100.0)
                if is_absent_row:
                    marks_dict[q_no] = None
                    continue
                if idx < len(mark_candidates):
                    raw_val = mark_candidates[idx].upper()
                    if raw_val in ("AB", "ABS", "NA", "-"):
                        marks_dict[q_no] = None
                        row_warnings.append(f"{q_no} missing/absent")
                    else:
                        try:
                            val = float(raw_val)
                            if val < 0 or val > max_m:
                                marks_dict[q_no] = val
                                row_warnings.append(f"{q_no}={val} exceeds valid range 0..{max_m}")
                            else:
                                marks_dict[q_no] = val
                        except ValueError:
                            marks_dict[q_no] = None
                            row_warnings.append(f"{q_no} unreadable")
                else:
                    marks_dict[q_no] = None
                    row_warnings.append(f"{q_no} not detected")
        else:
            # No questions preconfigured; attach raw numeric values generically
            for idx, val_str in enumerate(mark_candidates[:10]):
                q_key = f"Q{idx + 1}"
                try:
                    marks_dict[q_key] = float(val_str)
                except ValueError:
                    marks_dict[q_key] = None

        if row_conf < 70:
            row_warnings.append(f"Low OCR confidence ({row_conf}%)")

        rows.append({
            "prn": prn,
            "roll_no": roll_no,
            "student_name": student_name,
            "is_absent": is_absent_row,
            "marks": marks_dict,
            "confidence": row_conf,
            "needs_review": bool(row_warnings) or row_conf < 75,
            "warnings": row_warnings,
        })

    if not rows:
        warnings.append("Structured table rows could not be automatically parsed; inspect extracted raw text and assign columns manually.")

    return rows, warnings


def process_ocr_document(
    file_bytes: bytes,
    mime_type: str,
    question_numbers: List[str],
    question_max_marks: Dict[str, float],
) -> Dict[str, Any]:
    """Full OCR extraction pipeline supporting PNG/JPG/JPEG and embedded or scanned PDFs."""
    is_pdf = "pdf" in (mime_type or "").lower()
    raw_text_parts: List[str] = []
    all_words: List[Dict[str, Any]] = []
    confs: List[float] = []
    prep_meta: Dict[str, Any] = {}

    if is_pdf:
        reader = PdfReader(io.BytesIO(file_bytes))
        embedded_texts = [(page.extract_text() or "").strip() for page in reader.pages]
        joined_embedded = "\n".join(t for t in embedded_texts if t)

        if len(joined_embedded) >= 40:
            raw_text_parts.append(joined_embedded)
            confs.append(98.0)
            prep_meta = {"pdf_mode": "embedded_text", "pages": len(reader.pages)}
        else:
            # Scanned PDF: render pages via PyMuPDF and run OpenCV + Tesseract
            import fitz
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page_idx, page in enumerate(doc):
                pix = page.get_pixmap(dpi=250)
                img_bytes = pix.tobytes("png")
                txt, words, avg_c, meta = _ocr_image_bytes(img_bytes)
                raw_text_parts.append(txt)
                all_words.extend(words)
                if avg_c > 0:
                    confs.append(avg_c)
                prep_meta = {"pdf_mode": "scanned_ocr", "pages": len(doc), **meta}
    else:
        txt, words, avg_c, meta = _ocr_image_bytes(file_bytes)
        raw_text_parts.append(txt)
        all_words.extend(words)
        if avg_c > 0:
            confs.append(avg_c)
        prep_meta = meta

    raw_text = "\n".join(raw_text_parts).strip()
    avg_confidence = round(float(np.mean(confs)), 2) if confs else 0.0
    extracted_rows, warnings = parse_result_rows_from_text(
        raw_text=raw_text,
        words=all_words,
        question_numbers=question_numbers,
        question_max_marks=question_max_marks,
    )

    return {
        "raw_text": raw_text,
        "extracted_rows": extracted_rows,
        "average_confidence": avg_confidence,
        "warnings": warnings,
        "table_detected": len(extracted_rows) > 0,
        "preprocessing": prep_meta,
    }
