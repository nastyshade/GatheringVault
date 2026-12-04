import logging
import re
import time

import cv2
import numpy as np
import pytesseract
from fastapi import FastAPI, HTTPException, UploadFile
from pytesseract import Output

app = FastAPI(title="GatheringVault Scanner", version="1.7.0")
logger = logging.getLogger("uvicorn.error")


def clean_line(value: str) -> str:
    value = re.sub(r"[^\wÀ-ÿ'’,:\- ]", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip(" -,:')")


def locate_title_bar(card: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int] | None]:
    height, width = card.shape[:2]
    upper_limit = int(height * .30)
    upper = card[:upper_limit]
    hsv = cv2.cvtColor(upper, cv2.COLOR_BGR2HSV)

    # Chercher les rangées contenant une longue zone claire et peu saturée.
    # Cette projection résiste mieux aux cadres arrondis et inclinés qu’un contour fermé.
    mask = cv2.inRange(hsv, np.array([0, 0, 95]), np.array([179, 115, 255]))
    left, right = int(width * .055), int(width * .945)
    row_ratio = np.mean(mask[:, left:right] > 0, axis=1)
    active = row_ratio >= .42

    runs: list[tuple[float, int, int]] = []
    start = None
    for index, enabled in enumerate(active):
        if enabled and start is None:
            start = index
        if start is not None and (not enabled or index == len(active) - 1):
            end = index if not enabled else index + 1
            length = end - start
            if 12 <= length <= int(height * .12):
                quality = float(np.mean(row_ratio[start:end]))
                runs.append((quality * length - start * .003, start, end))
            start = None

    if runs:
        _, y1, y2 = max(runs)
        strip = mask[y1:y2]
        col_ratio = np.mean(strip > 0, axis=0)
        columns = np.flatnonzero(col_ratio >= .28)
        if columns.size:
            x1, x2 = int(columns[0]), int(columns[-1] + 1)
        else:
            x1, x2 = left, right
        pad_x = max(8, int((x2 - x1) * .025))
        pad_y = max(7, int((y2 - y1) * .35))
        x1, x2 = max(0, x1 - pad_x), min(width, x2 + pad_x)
        y1, y2 = max(0, y1 - pad_y), min(height, y2 + pad_y)
        return card[y1:y2, x1:x2], (x1, y1, x2, y2)

    # Repli autour de la position habituelle du bandeau, sans descendre dans l’art.
    return card[int(height * .05):int(height * .18), int(width * .045):int(width * .94)], None


def prepare_variants(title: np.ndarray) -> list[np.ndarray]:
    if title.size == 0:
        return []
    scale = max(1.0, min(2.5, 115 / title.shape[0]))
    title = cv2.resize(title, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(title, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 5, 30, 30)
    enhanced = cv2.createCLAHE(clipLimit=1.7, tileGridSize=(6, 4)).apply(gray)
    binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    center = binary[
        int(binary.shape[0] * .18):int(binary.shape[0] * .82),
        int(binary.shape[1] * .06):int(binary.shape[1] * .94),
    ]
    if center.size and float(np.mean(center)) < 127:
        binary = cv2.bitwise_not(binary)

    # Repérer l’intérieur blanc du bandeau dans la découpe, puis retirer
    # complètement le cadre noir et l’illustration avant l’appel à Tesseract.
    row_ratio = np.mean(binary > 0, axis=1)
    active = row_ratio >= .55
    runs: list[tuple[int, int]] = []
    start = None
    for index, enabled in enumerate(active):
        if enabled and start is None:
            start = index
        if start is not None and (not enabled or index == len(active) - 1):
            end = index if not enabled else index + 1
            if end - start >= 12:
                runs.append((start, end))
            start = None

    if runs:
        y1, y2 = max(runs, key=lambda run: run[1] - run[0])
        y1 = min(y2 - 1, y1 + 2)
        y2 = max(y1 + 1, y2 - 2)
        x2 = int(binary.shape[1] * .90)
        binary = binary[y1:y2, :x2]
        enhanced = enhanced[y1:y2, :x2]

    binary = cv2.copyMakeBorder(binary, 14, 14, 18, 18, cv2.BORDER_CONSTANT, value=255)
    enhanced = cv2.copyMakeBorder(enhanced, 14, 14, 18, 18, cv2.BORDER_CONSTANT, value=255)
    cv2.imwrite("/tmp/gv-last-title.jpg", binary)
    return [binary, enhanced]


def read_variant(image: np.ndarray) -> tuple[str, float]:
    started = time.monotonic()
    try:
        data = pytesseract.image_to_data(
            image,
            config="--oem 3 --psm 7",
            output_type=Output.DICT,
            lang="fra+eng",
            timeout=6,
        )
    except (RuntimeError, pytesseract.TesseractError) as error:
        logger.warning("Tesseract error after %.2fs: %s", time.monotonic() - started, error)
        return "", 0

    words, scores = [], []
    for raw, confidence in zip(data["text"], data["conf"]):
        word = clean_line(raw)
        try:
            score = float(confidence)
        except (TypeError, ValueError):
            score = -1
        if word and score >= 0:
            words.append(word)
            scores.append(max(score, 0))
    text = clean_line(" ".join(words))
    confidence = sum(scores) / len(scores) if scores else 0
    logger.info("Tesseract pass %.2fs text=%r confidence=%.1f", time.monotonic() - started, text, confidence)
    return text, confidence


def read_footer(card: np.ndarray) -> tuple[str | None, str | None, str | None]:
    height, width = card.shape[:2]
    footer = card[int(height * .77):int(height * .925), int(width * .015):int(width * .48)]
    if footer.size == 0:
        return None, None, None

    footer = cv2.resize(footer, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(footer, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 4)).apply(gray)
    binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if float(np.mean(binary)) < 127:
        binary = cv2.bitwise_not(binary)
    binary = cv2.copyMakeBorder(binary, 12, 12, 15, 15, cv2.BORDER_CONSTANT, value=255)
    cv2.imwrite("/tmp/gv-last-footer.jpg", binary)

    try:
        raw_text = pytesseract.image_to_string(
            binary,
            config="--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/",
            lang="eng",
            timeout=6,
        )
    except (RuntimeError, pytesseract.TesseractError) as error:
        logger.warning("Footer OCR error: %s", error)
        return None, None, None

    text = re.sub(r"\s+", " ", raw_text.upper()).strip()
    collector_match = re.search(r"\b(\d{1,4}[A-Z]?)\s*/\s*\d{1,4}\b", text)
    collector_number = collector_match.group(1) if collector_match else None
    ignored = {"FR", "EN", "DE", "ES", "IT", "PT", "JA", "KO", "RU", "CS", "CT", "L"}
    tokens = re.findall(r"\b[A-Z][A-Z0-9]{2,5}\b", text)
    set_code = next((token for token in tokens if token not in ignored and not token.isdigit()), None)
    language = next((token.lower() for token in tokens if token in ignored and len(token) == 2), None)
    logger.info("Footer OCR text=%r set=%r collector=%r lang=%r", text, set_code, collector_number, language)
    return set_code, collector_number, language


def rank(item: tuple[str, float]) -> float:
    text, confidence = item
    letters = sum(char.isalpha() for char in text)
    return confidence + min(letters, 24) * 1.5 - max(0, len(text) - 40) * 2


@app.get("/health")
def health():
    return {"status": "ok", "engine": "opencv+tesseract", "version": "1.4.0"}


@app.post("/recognize")
async def recognize(image: UploadFile):
    raw = await image.read()
    card = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if card is None:
        raise HTTPException(400, "Image illisible")

    cv2.imwrite("/tmp/gv-last-card.jpg", card)
    title, title_box = locate_title_bar(card)
    cv2.imwrite("/tmp/gv-last-title-source.jpg", title)
    variants = prepare_variants(title)
    logger.info("Title bar box=%r source=%sx%s", title_box, title.shape[1], title.shape[0])

    attempts: list[tuple[str, float]] = []
    if variants:
        attempts.append(read_variant(variants[0]))
        if attempts[0][1] < 45 or sum(char.isalpha() for char in attempts[0][0]) < 2:
            attempts.append(read_variant(variants[1]))

    query, confidence = max(attempts, key=rank, default=("", 0))
    logger.info(
        "OCR card=%sx%s attempts=%r selected=%r confidence=%.1f",
        card.shape[1], card.shape[0], attempts, query, confidence,
    )
    if len(query) < 2 or sum(char.isalpha() for char in query) < 2:
        return {
            "status": "uncertain",
            "query": "",
            "confidence": 0,
            "message": "Le bandeau du titre a été trouvé, mais son texte n’a pas pu être lu.",
        }

    set_code, collector_number, language = read_footer(card)
    confidence = round(confidence, 1)
    return {
        "status": "recognized" if confidence >= 45 else "uncertain",
        "query": query,
        "confidence": confidence,
        "set_code": set_code,
        "collector_number": collector_number,
        "lang": language,
    }




