#!/usr/bin/env python3

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
EXTRACTED_REPORT = REPO_ROOT / "data" / "hze_report_extracted.json"
OUTPUT_BUNDLE = REPO_ROOT / "data" / "hze_dashboard_bundle.js"


def sanitize_text(text: str) -> str:
    replacements = {
        "￿": "",
        "❑": "•",
        "–": "–",
        "“": '"',
        "”": '"',
        "’": "'",
        "• ": "• ",
        "•": "• ",
        "\u00ad": "",
    }

    cleaned = text
    for source, target in replacements.items():
        cleaned = cleaned.replace(source, target)

    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = cleaned.replace(" - ", " – ")
    return cleaned.strip()


def sanitize_lines(lines: list[str]) -> list[str]:
    return [line for line in (sanitize_text(line) for line in lines) if line]


def extract_catalog(report_pages: list[dict], kind: str) -> list[dict]:
    pattern = re.compile(rf"^{kind}\s+(\d+)\s*:\s*(.+)$", re.I)
    seen_titles = set()
    catalog = []

    for index, page in enumerate(report_pages, start=1):
        if index >= 125:
            continue

        for line in sanitize_lines(page["lines"]):
            match = pattern.match(line)
            if not match:
                continue

            title = f"{kind} {match.group(1)}: {match.group(2)}"
            normalized = re.sub(r"\s+", " ", title.lower())
            if normalized in seen_titles:
                continue

            seen_titles.add(normalized)
            catalog.append(
                {
                    "id": f"{kind.lower()}-{match.group(1)}",
                    "kind": kind,
                    "number": int(match.group(1)),
                    "title": title,
                    "page": index,
                }
            )

    return catalog


def extract_questions(report_pages: list[dict], start_page: int, end_page: int, limit: int = 6) -> list[str]:
    questions = []

    for page in report_pages[start_page - 1 : end_page]:
        for raw_line in page["lines"]:
            line = sanitize_text(raw_line)
            if not line.startswith("?"):
                continue

            question = line.lstrip("?").strip()
            if question:
                questions.append(question)

            if len(questions) >= limit:
                return questions

    return questions


def section(page: int, title: str, summary: str, children: list[dict] | None = None) -> dict:
    return {
        "page": page,
        "title": title,
        "summary": summary,
        "children": children or [],
    }


def build_bundle(report: dict) -> dict:
    pages = report["pages"]

    sanitized_pages = []
    for index, page in enumerate(pages, start=1):
        clean_lines = sanitize_lines(page["lines"])
        title = clean_lines[0] if clean_lines else f"Seite {index}"
        sanitized_pages.append(
            {
                "page": index,
                "title": title,
                "text": "\n".join(clean_lines),
                "lines": clean_lines[:80],
            }
        )

    figures = extract_catalog(pages, "Abbildung")
    tables = extract_catalog(pages, "Tabelle")

    return {
        "meta": {
            "title": "HzE Bericht 2025 – Dashboard",
            "subtitle": "Interaktive Berichtsplattform auf Basis des HzE-Berichts 2025 mit Datenbasis 2023",
            "sourceTitle": "Entwicklungen bei der Inanspruchnahme und den Ausgaben erzieherischer Hilfen in Nordrhein-Westfalen",
            "sourceYear": 2025,
            "dataYear": 2023,
            "pageCount": report["pageCount"],
            "authors": [
                "Agathe Tabel",
                "Julia Erdmann",
                "Sandra Fendrich",
                "Benjamin Froncek",
            ],
            "publisher": "Arbeitsstelle Kinder- und Jugendhilfestatistik / LWL-Landesjugendamt Westfalen / LVR-Landesjugendamt Rheinland",
            "sourcePath": report["source"],
            "methodologyNote": "Alle Prognosen in der Plattform sind modellbasierte Szenarien auf Grundlage berichteter Entwicklungen und dienen der Orientierung, nicht der amtlichen Fortschreibung.",
        },
        "overview": {
            "intro": "Die Plattform übersetzt den Bericht in ein navigierbares Analyseinstrument: mit Kennzahlen, Segmentvergleichen, Adressat:innen-Perspektiven, Schwerpunktkapiteln, kommunalen Strukturmustern und einem transparenten Prognose-Labor.",
            "kpis": [
                {
                    "label": "Hilfen gesamt",
                    "value": 258530,
                    "unit": "Hilfen",
                    "detail": "+14% gegenüber 2010",
                    "page": 18,
                },
                {
                    "label": "Erreichte junge Menschen",
                    "value": 302863,
                    "unit": "Personen",
                    "detail": "823 pro 10.000 unter 21-Jährige",
                    "page": 18,
                },
                {
                    "label": "HzE ohne Beratung",
                    "value": 136066,
                    "unit": "Hilfen",
                    "detail": "180.399 junge Menschen",
                    "page": 18,
                },
                {
                    "label": "Erziehungsberatung",
                    "value": 122464,
                    "unit": "Fälle",
                    "detail": "+6% gegenüber 2022",
                    "page": 41,
                },
                {
                    "label": "§35a-Hilfen",
                    "value": 39924,
                    "unit": "Hilfen",
                    "detail": "151 pro 10.000 (6 bis unter 21)",
                    "page": 46,
                },
                {
                    "label": "Ausgaben 2023",
                    "value": 4.02,
                    "unit": "Mrd. EUR",
                    "detail": "+470 Mio. EUR gegenüber 2022",
                    "page": 60,
                },
            ],
            "signals": [
                {
                    "title": "Ambulantisierung bleibt prägend",
                    "text": "Die ambulanten Hilfen wachsen seit 2010 stärker als die stationären Angebote und stellen 2023 zwei Drittel der jungen Menschen in den HzE ohne Beratung.",
                    "page": 18,
                },
                {
                    "title": "Jugendliche und junge Volljährige rücken stärker in den Fokus",
                    "text": "Die stärksten Zuwächse der Inanspruchnahme zeigen sich 2023 bei den 14- bis unter 18-Jährigen und den jungen Volljährigen.",
                    "page": 6,
                },
                {
                    "title": "Finanzdruck steigt überproportional",
                    "text": "Die öffentlichen Aufwendungen steigen 2023 um 13% und damit deutlich schneller als das Fallzahlenniveau.",
                    "page": 60,
                },
            ],
        },
        "sections": [
            section(12, "0. Einleitung", "Rahmen, Entstehungskontext und Lesehilfe des Berichts."),
            section(
                15,
                "1. Überblick zur Inanspruchnahme und Gewährung",
                "Gesamtentwicklung, Adressat:innenstruktur, Leistungssegmente und zentrale Zugänge.",
                [
                    section(16, "1.1 Leistungssegmente", "Hilfen insgesamt, ambulant, stationär und Erziehungsberatung."),
                    section(26, "1.2 Alter", "Altersspezifische Inanspruchnahme und Gewährungsmuster."),
                    section(33, "1.3 Geschlecht", "Geschlechterverteilung in den HzE."),
                    section(36, "1.4 Migrationshintergrund", "Herkunft der Eltern und Familiensprache."),
                    section(40, "1.5 Erziehungsberatung", "Fallzahlen, Alter und Geschlechterstruktur."),
                    section(45, "1.6 §35a SGB VIII", "Eingliederungshilfen bei seelischer Behinderung."),
                    section(50, "1.7 Transferleistungsbezug", "Ökonomische Lage der Familien."),
                    section(54, "1.8 Unplanmäßige Beendigungen", "Abweichungen vom Hilfeplan und sonstige Gründe."),
                    section(56, "1.9 Bezug zu §8a SGB VIII", "Hilfen nach vorangegangener Gefährdungseinschätzung."),
                ],
            ),
            section(58, "2. Öffentliche Ausgaben", "Ausgabenentwicklung der Hilfen und Einordnung in die Kinder- und Jugendhilfe."),
            section(
                66,
                "3. Schwerpunktkapitel",
                "Empirische Fundierung zu prekären Lebenslagen, Gefährdungseinschätzungen und SGB-IX-Leistungen.",
                [
                    section(66, "3.1 Prekäre Lebenslagen", "Transferleistungsbezug, Familienstatus und soziale Belastungslagen."),
                    section(80, "3.2 Gefährdungseinschätzungen", "Kinderschutzverfahren, Gefährdungsarten und neue Merkmale."),
                    section(98, "3.3 Eingliederungshilfen nach SGB IX", "Regionale Unterschiede und Verhältnis zu §35a."),
                ],
            ),
            section(113, "4. Jugendamtstypen", "Hilfen im Spektrum von Jugendamtstypen und Belastungsklassen."),
            section(122, "5. Literatur", "Quellenbasis und Referenzen."),
            section(
                125,
                "6. Anhang",
                "Abbildungs- und Tabellenverzeichnisse sowie Lesehilfen zum Bericht.",
                [
                    section(125, "6.1 Abbildungsverzeichnis", "Übersicht aller Abbildungen."),
                    section(127, "6.2 Tabellenverzeichnis", "Übersicht aller Tabellen."),
                    section(130, "6.4 Lesehilfen", "Erläuterung der Jugendamtstypen und Typologien."),
                ],
            ),
        ],
        "datasets": {
            "timeline": [
                {
                    "year": 2010,
                    "totalHelps": 225877,
                    "totalYoungPeople": 258720,
                    "withoutCounselingYoungPeople": 135724,
                    "counseling": 122996,
                    "ambulatoryYoungPeople": 88704,
                    "stationaryHelps": 47020,
                    "rateTotal": 700.6,
                    "rateWithoutCounseling": 367.5,
                    "rateCounseling": 333.1,
                },
                {
                    "year": 2023,
                    "totalHelps": 258530,
                    "totalYoungPeople": 302863,
                    "withoutCounselingYoungPeople": 180399,
                    "counseling": 122464,
                    "ambulatoryYoungPeople": 120339,
                    "stationaryHelps": 60060,
                    "rateTotal": 823.2,
                    "rateWithoutCounseling": 490.3,
                    "rateCounseling": 332.8,
                    "spendingBillion": 4.02,
                    "sgbIX": 82200,
                    "egh35a": 39924,
                },
            ],
            "segments2023": [
                {
                    "label": "Erziehungsberatung",
                    "value": 122464,
                    "share": 47.4,
                    "rate": 332.8,
                    "comparison2010": 122996,
                    "page": 18,
                },
                {
                    "label": "Ambulante Hilfen",
                    "value": 120339,
                    "share": 39.7,
                    "rate": 327.1,
                    "comparison2010": 88704,
                    "page": 18,
                },
                {
                    "label": "Stationäre Hilfen",
                    "value": 60060,
                    "share": 19.8,
                    "rate": 163.2,
                    "comparison2010": 47020,
                    "page": 18,
                },
            ],
            "ambulatoryTypes": [
                {"label": "SPFH (§31)", "count2023": 31222, "share2023": 50.9, "rate2023": 166.5, "count2010": 21083},
                {"label": "§27 Abs. 2", "count2023": 21119, "share2023": 29.4, "rate2023": 96.3, "count2010": 17233},
                {"label": "Erziehungsbeistandschaft (§30)", "count2023": 13351, "share2023": 11.1, "rate2023": 36.3, "count2010": 6788},
                {"label": "Soziale Gruppenarbeit (§29)", "count2023": 3056, "share2023": 2.5, "rate2023": 8.3, "count2010": 2221},
                {"label": "Tagesgruppe (§32)", "count2023": 4190, "share2023": 3.5, "rate2023": 11.4, "count2010": 5403},
                {"label": "Intensive sozialpäd. Einzelbetreuung (§35)", "count2023": 2260, "share2023": 1.9, "rate2023": 6.1, "count2010": 2081},
                {"label": "Betreuungshelfer:in (§30)", "count2023": 808, "share2023": 0.7, "rate2023": 2.2, "count2010": 1052},
            ],
            "stationaryTypes": [
                {"label": "Vollzeitpflege (§33)", "count2023": 26359, "share2023": 43.9, "rate2023": 71.6, "count2010": 20960},
                {"label": "Heimerziehung (§34)", "count2023": 32063, "share2023": 53.4, "rate2023": 87.1, "count2010": 24733},
                {"label": "§27 Abs. 2 stationär", "count2023": 1638, "share2023": 2.7, "rate2023": 4.5, "count2010": 1327},
            ],
            "ageProfile2023": [
                {"group": "Unter 3", "total": 7347, "ambulatory": 5523, "stationary": 1824, "foster": 1704, "residential": 82},
                {"group": "3 bis unter 6", "total": 13224, "ambulatory": 9457, "stationary": 3767, "foster": 3233, "residential": 494},
                {"group": "6 bis unter 10", "total": 26260, "ambulatory": 18268, "stationary": 7992, "foster": 4879, "residential": 2746},
                {"group": "10 bis unter 14", "total": 27411, "ambulatory": 17546, "stationary": 9865, "foster": 5049, "residential": 4617},
                {"group": "14 bis unter 18", "total": 30919, "ambulatory": 16166, "stationary": 14753, "foster": 5263, "residential": 9339},
                {"group": "18 und älter", "total": 12935, "ambulatory": 6386, "stationary": 6549, "foster": 1775, "residential": 4544},
            ],
            "statusIndicators": [
                {"label": "Männliche Adressat:innen in HzE", "value": 55, "unit": "%", "page": 34},
                {"label": "Migrationshintergrund (mind. ein Elternteil im Ausland geboren)", "value": 46, "unit": "%", "page": 38},
                {"label": "Männliche Adressat:innen in §35a", "value": 73, "unit": "%", "page": 49},
                {"label": "Familien mit Transferleistungsbezug in HzE ohne Beratung", "value": 55, "unit": "%", "page": 51},
                {"label": "Unplanmäßig beendete HzE ohne Beratung", "value": 44, "unit": "%", "page": 55},
                {"label": "HzE nach vorheriger §8a-Gefährdungseinschätzung", "value": 12, "unit": "%", "page": 57},
                {"label": "Verhältnis SGB IX zu §35a", "value": 2.2, "unit": "zu 1", "page": 110},
            ],
            "transferSeries": [
                {"year": 2010, "ebTotal": 84422, "ebWithTransfer": 15506, "ebRate": 18.4, "eghTotal": 3989, "eghWithTransfer": 995, "eghRate": 24.9},
                {"year": 2011, "ebTotal": 82717, "ebWithTransfer": 14412, "ebRate": 17.4, "eghTotal": 4627, "eghWithTransfer": 1220, "eghRate": 26.4},
                {"year": 2012, "ebTotal": 81721, "ebWithTransfer": 14529, "ebRate": 17.8, "eghTotal": 4837, "eghWithTransfer": 1214, "eghRate": 25.1},
                {"year": 2013, "ebTotal": 81385, "ebWithTransfer": 14525, "ebRate": 17.8, "eghTotal": 6099, "eghWithTransfer": 1849, "eghRate": 30.3},
                {"year": 2014, "ebTotal": 82236, "ebWithTransfer": 14157, "ebRate": 17.2, "eghTotal": 6234, "eghWithTransfer": 1902, "eghRate": 30.5},
                {"year": 2015, "ebTotal": 80267, "ebWithTransfer": 13919, "ebRate": 17.3, "eghTotal": 6703, "eghWithTransfer": 2075, "eghRate": 31.0},
                {"year": 2016, "ebTotal": 79278, "ebWithTransfer": 14238, "ebRate": 18.0, "eghTotal": 8051, "eghWithTransfer": 2411, "eghRate": 29.9},
                {"year": 2017, "ebTotal": 80488, "ebWithTransfer": 14475, "ebRate": 18.0, "eghTotal": 8193, "eghWithTransfer": 2466, "eghRate": 30.1},
                {"year": 2018, "ebTotal": 79855, "ebWithTransfer": 14693, "ebRate": 18.4, "eghTotal": 9026, "eghWithTransfer": 2620, "eghRate": 29.0},
                {"year": 2019, "ebTotal": 81870, "ebWithTransfer": 14344, "ebRate": 17.5, "eghTotal": 9953, "eghWithTransfer": 2744, "eghRate": 27.6},
                {"year": 2020, "ebTotal": 69962, "ebWithTransfer": 11731, "ebRate": 16.8, "eghTotal": 9688, "eghWithTransfer": 2446, "eghRate": 25.2},
                {"year": 2021, "ebTotal": 70346, "ebWithTransfer": 11331, "ebRate": 16.1, "eghTotal": 11749, "eghWithTransfer": 3005, "eghRate": 25.6},
                {"year": 2022, "ebTotal": 79756, "ebWithTransfer": 11855, "ebRate": 14.9, "eghTotal": 12032, "eghWithTransfer": 2883, "eghRate": 24.0},
                {"year": 2023, "ebTotal": 84951, "ebWithTransfer": 12927, "ebRate": 15.2, "eghTotal": 12991, "eghWithTransfer": 3117, "eghRate": 24.0},
            ],
            "spending": {
                "totals": [
                    {"year": 2006, "totalYouthServices": 4.809, "unit": "Mrd. EUR"},
                    {"year": 2022, "totalYouthServices": 14.068, "unit": "Mrd. EUR"},
                    {"year": 2023, "totalYouthServices": 15.273, "unit": "Mrd. EUR"},
                ],
                "hze": [
                    {"year": 2022, "value": 3.55, "unit": "Mrd. EUR", "note": "aus dem Bericht abgeleitet über +470 Mio. / +13%"},
                    {"year": 2023, "value": 4.02, "unit": "Mrd. EUR", "note": "direkt berichtet"},
                ],
            },
            "sgbIxDistribution": [
                {"bucket": "Weniger als 170", "districts": 15, "share": 8, "median": 148, "mean": 144},
                {"bucket": "170 bis <250", "districts": 68, "share": 37, "median": 213, "mean": 212},
                {"bucket": "250 bis <330", "districts": 64, "share": 34, "median": 288, "mean": 290},
                {"bucket": "330 bis <410", "districts": 28, "share": 15, "median": 362, "mean": 367},
                {"bucket": "410 und mehr", "districts": 11, "share": 6, "median": 469, "mean": 472},
            ],
            "sgbIxGrowth": [
                {"bucket": "Rückgang", "districts": 37, "share": 20, "medianGrowth": -5, "meanGrowth": -7},
                {"bucket": "0 bis <33%", "districts": 63, "share": 34, "medianGrowth": 13, "meanGrowth": 14},
                {"bucket": "33 bis <66%", "districts": 45, "share": 24, "medianGrowth": 47, "meanGrowth": 48},
                {"bucket": "66 bis <100%", "districts": 21, "share": 11, "medianGrowth": 81, "meanGrowth": 80},
                {"bucket": "100% und mehr", "districts": 20, "share": 11, "medianGrowth": 155, "meanGrowth": 189},
            ],
            "sgbIxVs35a": [
                {"bucket": "< 1", "districts": 31, "share": 17, "median": 0.8, "mean": 0.8},
                {"bucket": "1 bis < 2", "districts": 72, "share": 39, "median": 1.4, "mean": 1.4},
                {"bucket": "2 bis < 3", "districts": 42, "share": 23, "median": 2.5, "mean": 2.5},
                {"bucket": "3 bis < 4", "districts": 15, "share": 8, "median": 3.3, "mean": 3.4},
                {"bucket": "4 und mehr", "districts": 23, "share": 13, "median": 4.7, "mean": 5.5},
            ],
            "youthOfficeTypes": [
                {"type": "KS-1", "total": 38732, "ambulatoryShare": 56.7, "stationaryShare": 43.3, "fosterShare": 40.3, "residentialShare": 59.7},
                {"type": "KS-2", "total": 22646, "ambulatoryShare": 58.0, "stationaryShare": 42.0, "fosterShare": 34.5, "residentialShare": 65.5},
                {"type": "LK-4", "total": 23401, "ambulatoryShare": 52.2, "stationaryShare": 47.8, "fosterShare": 50.6, "residentialShare": 49.4},
                {"type": "KGu50-2", "total": 5975, "ambulatoryShare": 55.5, "stationaryShare": 44.5, "fosterShare": 50.8, "residentialShare": 49.2},
                {"type": "KGu50-3", "total": 8035, "ambulatoryShare": 56.1, "stationaryShare": 43.9, "fosterShare": 52.1, "residentialShare": 47.9},
                {"type": "KGu50-4", "total": 7984, "ambulatoryShare": 55.8, "stationaryShare": 44.2, "fosterShare": 46.0, "residentialShare": 54.0},
                {"type": "KGü50-1", "total": 7485, "ambulatoryShare": 51.3, "stationaryShare": 48.7, "fosterShare": 51.8, "residentialShare": 48.2},
                {"type": "KGü50-2", "total": 11360, "ambulatoryShare": 55.8, "stationaryShare": 44.2, "fosterShare": 41.5, "residentialShare": 58.5},
                {"type": "KGü50-3", "total": 8611, "ambulatoryShare": 59.3, "stationaryShare": 40.7, "fosterShare": 44.1, "residentialShare": 55.9},
                {"type": "KGü50-4", "total": 1837, "ambulatoryShare": 61.1, "stationaryShare": 38.9, "fosterShare": 47.3, "residentialShare": 52.7},
                {"type": "NRW", "total": 136066, "ambulatoryShare": 55.9, "stationaryShare": 44.1, "fosterShare": 43.9, "residentialShare": 56.1},
            ],
            "youthOfficeAgeRates": [
                {"type": "KS-1", "under6": 266.3, "age6to10": 455.4, "age10to14": 485.5, "age14to18": 535.1, "age18plus": 298.6},
                {"type": "KS-2", "under6": 179.4, "age6to10": 355.2, "age10to14": 376.8, "age14to18": 420.5, "age18plus": 253.2},
                {"type": "LK-4", "under6": 142.4, "age6to10": 310.1, "age10to14": 344.8, "age14to18": 368.4, "age18plus": 185.1},
                {"type": "KGu50-2", "under6": 232.4, "age6to10": 416.0, "age10to14": 465.3, "age14to18": 533.4, "age18plus": 216.1},
                {"type": "KGu50-3", "under6": 174.2, "age6to10": 321.5, "age10to14": 383.4, "age14to18": 434.3, "age18plus": 195.1},
                {"type": "KGu50-4", "under6": 160.2, "age6to10": 274.4, "age10to14": 365.1, "age14to18": 403.8, "age18plus": 211.0},
                {"type": "KGü50-1", "under6": 230.1, "age6to10": 388.6, "age10to14": 440.2, "age14to18": 489.3, "age18plus": 240.5},
                {"type": "KGü50-2", "under6": 213.2, "age6to10": 366.8, "age10to14": 425.7, "age14to18": 474.6, "age18plus": 231.8},
                {"type": "KGü50-3", "under6": 187.5, "age6to10": 321.6, "age10to14": 399.8, "age14to18": 429.6, "age18plus": 219.9},
                {"type": "KGü50-4", "under6": 139.7, "age6to10": 294.6, "age10to14": 304.1, "age14to18": 410.1, "age18plus": 241.0},
                {"type": "NRW", "under6": 197.3, "age6to10": 362.8, "age10to14": 405.0, "age14to18": 447.4, "age18plus": 237.3},
            ],
            "forecastModel": {
                "horizon": [2024, 2025, 2026, 2027],
                "series": [
                    {
                        "id": "totalHelps",
                        "label": "Hilfen gesamt",
                        "baseYear": 2023,
                        "baseValue": 258530,
                        "defaultGrowth": 0.018,
                        "rationale": "Mischung aus Langfristtrend seit 2010 und jüngster Dynamik.",
                    },
                    {
                        "id": "ambulatoryYoungPeople",
                        "label": "Ambulante Hilfen (junge Menschen)",
                        "baseYear": 2023,
                        "baseValue": 120339,
                        "defaultGrowth": 0.024,
                        "rationale": "Ambulante Hilfen wachsen stärker als das Gesamtsystem.",
                    },
                    {
                        "id": "stationaryHelps",
                        "label": "Stationäre Hilfen",
                        "baseYear": 2023,
                        "baseValue": 60060,
                        "defaultGrowth": 0.015,
                        "rationale": "Moderater Anstieg nach Rückgangsphase seit 2017.",
                    },
                    {
                        "id": "spending",
                        "label": "Ausgaben HzE / §35a",
                        "baseYear": 2023,
                        "baseValue": 4.02,
                        "defaultGrowth": 0.07,
                        "format": "currency-bn",
                        "rationale": "Preis- und Kapazitätsdruck bleiben hoch, aber mit abgeflachter Dynamik gegenüber +13% in 2023.",
                    },
                    {
                        "id": "sgbIx",
                        "label": "Eingliederungshilfen SGB IX",
                        "baseYear": 2023,
                        "baseValue": 82200,
                        "defaultGrowth": 0.095,
                        "rationale": "Bericht zeigt zwischen 2020 und 2023 durchschnittlich +45% auf Bezirksebene, aber heterogen verteilt.",
                    },
                ],
                "scenarios": [
                    {"id": "vorsichtig", "label": "Vorsichtig", "multiplier": 0.75, "description": "gedämpfte Fortschreibung"},
                    {"id": "basis", "label": "Basis", "multiplier": 1.0, "description": "berichtsnahes Szenario"},
                    {"id": "dynamisch", "label": "Dynamisch", "multiplier": 1.3, "description": "verstärkte Nachfrage- und Kostendynamik"},
                ],
            },
        },
        "spotlights": [
            {
                "id": "families",
                "title": "Prekäre Lebenslagen",
                "summary": "Die soziale Lage der Familien bleibt ein Schlüsselfaktor: Transferleistungsbezug ist vor allem in den HzE ohne Beratung hoch, zugleich verschiebt sich die Adressat:innenschaft in Teilen hin zu Familien ohne Transferbezug.",
                "pages": [66, 80],
                "questions": extract_questions(pages, 66, 80),
            },
            {
                "id": "child-protection",
                "title": "Gefährdungseinschätzungen",
                "summary": "Die 8a-Verfahren zeigen hohe Dynamik, wachsende Bedeutung psychischer Misshandlung und einen deutlichen Bedarf an lokaler Einordnung neuer Merkmale.",
                "pages": [81, 98],
                "questions": extract_questions(pages, 81, 98),
            },
            {
                "id": "sgbix",
                "title": "SGB IX und Inklusionsperspektive",
                "summary": "Die Leistungen nach SGB IX sind in NRW regional stark unterschiedlich verteilt. Westfalen-Lippe und Rheinland zeigen unterschiedliche Muster nach Leistungsarten und Verhältnis zu §35a.",
                "pages": [99, 112],
                "questions": extract_questions(pages, 99, 112),
            },
            {
                "id": "youth-offices",
                "title": "Jugendamtstypen",
                "summary": "Zwischen Jugendamtstypen zeigen sich klare Unterschiede in Altersprofilen, Leistungssegmenten und stationären Schwerpunktsetzungen.",
                "pages": [113, 121],
                "questions": extract_questions(pages, 113, 121),
            },
        ],
        "catalog": {
            "figures": figures,
            "tables": tables,
        },
        "pages": sanitized_pages,
    }


def main() -> int:
    input_path = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else EXTRACTED_REPORT
    output_path = Path(sys.argv[2]).expanduser() if len(sys.argv) > 2 else OUTPUT_BUNDLE

    report = json.loads(input_path.read_text(encoding="utf-8"))
    bundle = build_bundle(report)

    js_payload = "window.HZE_DASHBOARD = " + json.dumps(bundle, ensure_ascii=False, indent=2) + ";\n"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(js_payload, encoding="utf-8")
    print(f"Wrote dashboard bundle to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
