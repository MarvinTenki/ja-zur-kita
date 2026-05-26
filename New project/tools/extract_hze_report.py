#!/usr/bin/env python3

from __future__ import annotations

import json
import re
import sys
import zlib
from collections import defaultdict
from pathlib import Path


OBJ_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj(.*?)endobj", re.S)
NUMERIC_TOKEN_RE = re.compile(r"^-?(?:\d+|\d*\.\d+)$")


def extract_stream(body: bytes) -> bytes | None:
    match = re.search(rb"stream\r?\n(.*)\r?\nendstream", body, re.S)
    if not match:
        return None

    payload = match.group(1)
    if b"/FlateDecode" in body:
        try:
            payload = zlib.decompress(payload)
        except zlib.error:
            return None
    return payload


def load_objects(pdf_bytes: bytes) -> dict[int, bytes]:
    direct_objects = {
        int(match.group(1)): match.group(3) for match in OBJ_RE.finditer(pdf_bytes)
    }
    objects = dict(direct_objects)

    for _, body in direct_objects.items():
        if b"/Type/ObjStm" not in body:
            continue

        stream = extract_stream(body)
        if stream is None:
            continue

        first = int(re.search(rb"/First\s+(\d+)", body).group(1))
        header = stream[:first].decode("latin1").strip().split()
        pairs = [(int(header[index]), int(header[index + 1])) for index in range(0, len(header), 2)]
        content = stream[first:]

        for index, (obj_num, offset) in enumerate(pairs):
            end = pairs[index + 1][1] if index + 1 < len(pairs) else len(content)
            objects[obj_num] = content[offset:end]

    return objects


def parse_cmaps(objects: dict[int, bytes]) -> dict[int, dict[int, str]]:
    cmaps: dict[int, dict[int, str]] = {}

    for obj_num, body in objects.items():
        stream = extract_stream(body)
        if not stream or b"begincmap" not in stream:
            continue

        cmap_text = stream.decode("latin1", errors="ignore")
        mapping: dict[int, str] = {}

        for src_hex, dst_hex in re.findall(r"<([0-9A-F]+)>\s+<([0-9A-F]+)>", cmap_text):
            try:
                mapping[int(src_hex, 16)] = bytes.fromhex(dst_hex).decode("utf-16-be")
            except Exception:
                continue

        if mapping:
            cmaps[obj_num] = mapping

    return cmaps


def parse_font_maps(objects: dict[int, bytes], cmaps: dict[int, dict[int, str]]) -> dict[int, dict[int, str]]:
    font_maps: dict[int, dict[int, str]] = {}

    for obj_num, body in objects.items():
        match = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", body)
        if not match:
            continue

        cmap_ref = int(match.group(1))
        if cmap_ref in cmaps:
            font_maps[obj_num] = cmaps[cmap_ref]

    return font_maps


def parse_literal_string(text: str) -> bytes:
    payload = text[1:-1]
    output = bytearray()
    index = 0

    while index < len(payload):
        char = payload[index]
        if char != "\\":
            output.append(ord(char))
            index += 1
            continue

        index += 1
        if index >= len(payload):
            break

        escaped = payload[index]
        escapes = {
            "n": "\n",
            "r": "\r",
            "t": "\t",
            "b": "\b",
            "f": "\f",
            "(": "(",
            ")": ")",
            "\\": "\\",
        }

        if escaped in escapes:
            output.extend(escapes[escaped].encode("latin1"))
            index += 1
            continue

        if escaped in "01234567":
            octal = escaped
            index += 1
            for _ in range(2):
                if index < len(payload) and payload[index] in "01234567":
                    octal += payload[index]
                    index += 1
                else:
                    break
            output.append(int(octal, 8))
            continue

        if escaped in "\r\n":
            while index < len(payload) and payload[index] in "\r\n":
                index += 1
            continue

        output.append(ord(escaped))
        index += 1

    return bytes(output)


def parse_hex_string(text: str) -> bytes:
    hex_payload = re.sub(r"\s+", "", text[1:-1])
    if len(hex_payload) % 2:
        hex_payload += "0"
    return bytes.fromhex(hex_payload)


def parse_pdf_string(token: str) -> bytes:
    if token.startswith("("):
        return parse_literal_string(token)
    if token.startswith("<") and not token.startswith("<<"):
        return parse_hex_string(token)
    raise ValueError(f"Unsupported PDF string token: {token[:16]}")


def tokenize_content_stream(text: str) -> list[object]:
    tokens: list[object] = []
    index = 0
    length = len(text)

    while index < length:
        char = text[index]

        if char.isspace():
            index += 1
            continue

        if char == "%":
            while index < length and text[index] not in "\r\n":
                index += 1
            continue

        if char == "(":
            start = index
            depth = 1
            index += 1
            while index < length and depth > 0:
                if text[index] == "\\":
                    index += 2
                    continue
                if text[index] == "(":
                    depth += 1
                elif text[index] == ")":
                    depth -= 1
                index += 1
            tokens.append(text[start:index])
            continue

        if char == "<":
            if index + 1 < length and text[index + 1] == "<":
                tokens.append("<<")
                index += 2
                continue

            start = index
            index += 1
            while index < length and text[index] != ">":
                index += 1
            index += 1
            tokens.append(text[start:index])
            continue

        if char == ">":
            if index + 1 < length and text[index + 1] == ">":
                tokens.append(">>")
                index += 2
            else:
                tokens.append(">")
                index += 1
            continue

        if char == "[":
            depth = 1
            start = index
            index += 1
            while index < length and depth > 0:
                current = text[index]
                if current == "\\":
                    index += 2
                    continue
                if current == "(":
                    nested_start = index
                    nested_depth = 1
                    index += 1
                    while index < length and nested_depth > 0:
                        if text[index] == "\\":
                            index += 2
                            continue
                        if text[index] == "(":
                            nested_depth += 1
                        elif text[index] == ")":
                            nested_depth -= 1
                        index += 1
                    continue
                if current == "[":
                    depth += 1
                elif current == "]":
                    depth -= 1
                index += 1
            tokens.append(text[start:index])
            continue

        if char == "/":
            start = index
            index += 1
            while index < length and not text[index].isspace() and text[index] not in "[]<>()/":
                index += 1
            tokens.append(text[start:index])
            continue

        start = index
        while index < length and not text[index].isspace() and text[index] not in "[]<>()/":
            index += 1
        tokens.append(text[start:index])

    return tokens


def parse_array_strings(array_token: str) -> list[str]:
    assert array_token.startswith("[") and array_token.endswith("]")
    inner = array_token[1:-1]
    parsed: list[str] = []
    index = 0

    while index < len(inner):
        char = inner[index]
        if char.isspace():
            index += 1
            continue

        if char == "(":
            start = index
            depth = 1
            index += 1
            while index < len(inner) and depth > 0:
                if inner[index] == "\\":
                    index += 2
                    continue
                if inner[index] == "(":
                    depth += 1
                elif inner[index] == ")":
                    depth -= 1
                index += 1
            parsed.append(inner[start:index])
            continue

        if char == "<" and not (index + 1 < len(inner) and inner[index + 1] == "<"):
            start = index
            index += 1
            while index < len(inner) and inner[index] != ">":
                index += 1
            index += 1
            parsed.append(inner[start:index])
            continue

        index += 1

    return parsed


def decode_text(raw_bytes: bytes, font_map: dict[int, str] | None) -> str:
    if not font_map:
        return raw_bytes.decode("latin1", errors="ignore")

    decoded = []
    for value in raw_bytes:
        if value in font_map:
            decoded.append(font_map[value])
        elif 32 <= value < 127:
            decoded.append(chr(value))
    return "".join(decoded)


def resolve_page_fonts(page_num: int, objects: dict[int, bytes], cache: dict[int, dict[str, int]]) -> dict[str, int]:
    if page_num in cache:
        return cache[page_num]

    body = objects[page_num]
    page_fonts: dict[str, int] = {}
    font_match = re.search(rb"/Font\s*<<(.*?)>>", body, re.S)
    if font_match:
        page_fonts.update(
            {
                alias.decode(): int(obj_num)
                for alias, obj_num in re.findall(rb"/([A-Za-z0-9_]+)\s+(\d+)\s+0\s+R", font_match.group(1))
            }
        )

    parent_match = re.search(rb"/Parent\s+(\d+)\s+0\s+R", body)
    if parent_match:
        parent_fonts = resolve_page_fonts(int(parent_match.group(1)), objects, cache)
        combined = dict(parent_fonts)
        combined.update(page_fonts)
        page_fonts = combined

    cache[page_num] = page_fonts
    return page_fonts


def extract_page_text(page_num: int, objects: dict[int, bytes], font_maps: dict[int, dict[int, str]], font_cache: dict[int, dict[str, int]]) -> dict[str, object]:
    body = objects[page_num]
    font_aliases = resolve_page_fonts(page_num, objects, font_cache)

    contents_match = re.search(rb"/Contents\s*\[(.*?)\]", body, re.S)
    if contents_match:
        content_refs = [int(value) for value in re.findall(rb"(\d+)\s+0\s+R", contents_match.group(1))]
    else:
        single_match = re.search(rb"/Contents\s+(\d+)\s+0\s+R", body)
        content_refs = [int(single_match.group(1))] if single_match else []

    snippets: list[dict[str, object]] = []
    current_font: str | None = None
    current_point = (0.0, 0.0)

    for ref in content_refs:
        stream = extract_stream(objects[ref])
        if not stream:
            continue

        tokens = tokenize_content_stream(stream.decode("latin1", errors="ignore"))
        stack: list[object] = []

        for token in tokens:
            if not isinstance(token, str):
                stack.append(token)
                continue

            if token in {"Tf", "Tm", "Td", "TD", "Tj", "TJ", "'", "\"", "T*"}:
                if token == "Tf" and len(stack) >= 2:
                    font_token = stack[-2]
                    if isinstance(font_token, str) and font_token.startswith("/"):
                        current_font = font_token[1:]
                elif token == "Tm" and len(stack) >= 6:
                    try:
                        current_point = (float(stack[-2]), float(stack[-1]))
                    except (TypeError, ValueError):
                        pass
                elif token in {"Td", "TD"} and len(stack) >= 2:
                    try:
                        tx = float(stack[-2])
                        ty = float(stack[-1])
                        current_point = (current_point[0] + tx, current_point[1] + ty)
                    except (TypeError, ValueError):
                        pass
                elif token == "T*" and snippets:
                    current_point = (current_point[0], current_point[1] - 14)
                elif token in {"Tj", "'", "\""}:
                    text_token = stack[-1] if stack else None
                    if isinstance(text_token, str) and text_token[:1] in {"(", "<"}:
                        raw = parse_pdf_string(text_token)
                        font_obj = font_aliases.get(current_font or "")
                        decoded = decode_text(raw, font_maps.get(font_obj))
                        if decoded.strip():
                            snippets.append(
                                {
                                    "x": round(current_point[0], 3),
                                    "y": round(current_point[1], 3),
                                    "text": decoded,
                                }
                            )
                elif token == "TJ":
                    array_token = stack[-1] if stack else None
                    if isinstance(array_token, str) and array_token.startswith("["):
                        raw_parts = [parse_pdf_string(part) for part in parse_array_strings(array_token)]
                        font_obj = font_aliases.get(current_font or "")
                        decoded = "".join(decode_text(part, font_maps.get(font_obj)) for part in raw_parts)
                        if decoded.strip():
                            snippets.append(
                                {
                                    "x": round(current_point[0], 3),
                                    "y": round(current_point[1], 3),
                                    "text": decoded,
                                }
                            )

                stack.clear()
                continue

            if token in {"BT", "ET", "q", "Q", "cm", "Do", "BDC", "EMC", "gs", "re", "m", "l", "c", "h", "f", "S", "n", "W", "BMC", "Tr", "TL", "Tc", "Tw", "Tz", "Ts", "rg", "k", "K", "g", "G", "cs", "CS", "sc", "SC", "SCN", "scn"}:
                stack.clear()
                continue

            if token in {"<<", ">>"}:
                stack.clear()
                continue

            stack.append(token)

    snippets.sort(key=lambda item: (-item["y"], item["x"]))

    grouped: defaultdict[int, list[dict[str, object]]] = defaultdict(list)
    for snippet in snippets:
        line_key = round(float(snippet["y"]) / 3)
        grouped[line_key].append(snippet)

    lines = []
    for _, line_snippets in sorted(grouped.items(), key=lambda item: -item[0]):
        line_snippets.sort(key=lambda item: item["x"])
        joined = " ".join(str(item["text"]).strip() for item in line_snippets).strip()
        joined = re.sub(r"\s+", " ", joined)
        if joined:
            lines.append(joined)

    return {
        "page": page_num,
        "lines": lines,
        "text": "\n".join(lines),
        "snippetCount": len(snippets),
    }


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: extract_hze_report.py <input.pdf> <output.json>", file=sys.stderr)
        return 1

    pdf_path = Path(sys.argv[1]).expanduser()
    output_path = Path(sys.argv[2]).expanduser()

    objects = load_objects(pdf_path.read_bytes())
    cmaps = parse_cmaps(objects)
    font_maps = parse_font_maps(objects, cmaps)

    pages = sorted(
        obj_num for obj_num, body in objects.items() if b"/Type/Page" in body
    )

    font_cache: dict[int, dict[str, int]] = {}
    extracted_pages = [
        extract_page_text(page_num, objects, font_maps, font_cache) for page_num in pages
    ]

    output = {
        "source": str(pdf_path),
        "pageCount": len(extracted_pages),
        "pages": extracted_pages,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(extracted_pages)} pages to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
