from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from pypdf import PdfReader


@dataclass
class ParsedSection:
    section_label: str
    chunk_index: int
    page_start: Optional[int]
    page_end: Optional[int]
    content: str


class PdfParsingService:
    SECTION_PATTERNS = [
        ("abstract", re.compile(r"^\s*abstract\s*$", flags=re.IGNORECASE)),
        ("introduction", re.compile(r"^\s*(?:\d+\.?\s+)?introduction\s*$", flags=re.IGNORECASE)),
        ("methods", re.compile(r"^\s*(?:\d+\.?\s+)?(?:experimental|materials and methods|methods)\s*$", flags=re.IGNORECASE)),
        ("results", re.compile(r"^\s*(?:\d+\.?\s+)?(?:results|results and discussion|discussion)\s*$", flags=re.IGNORECASE)),
        ("conclusion", re.compile(r"^\s*(?:\d+\.?\s+)?(?:conclusion|conclusions)\s*$", flags=re.IGNORECASE)),
    ]

    def parse_pdf(self, pdf_path: str) -> list[ParsedSection]:
        reader = PdfReader(pdf_path)
        page_blocks: list[tuple[int, str]] = []
        for index, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = self._clean_text(text)
            if text:
                page_blocks.append((index, text))
        return self.parse_page_blocks(page_blocks)

    def parse_page_blocks(self, page_blocks: list[tuple[int, str]]) -> list[ParsedSection]:
        merged_text = "\n\n".join(f"[page={page}]\n{text}" for page, text in page_blocks if text.strip())
        if not merged_text.strip():
            return []

        raw_sections = self._split_sections(merged_text)
        sections: list[ParsedSection] = []
        for index, raw_section in enumerate(raw_sections):
            content = raw_section["content"].strip()
            if not content:
                continue
            page_numbers = [int(page) for page in re.findall(r"\[page=(\d+)\]", content)]
            plain_content = re.sub(r"\[page=\d+\]\n?", "", content).strip()
            sections.append(
                ParsedSection(
                    section_label=raw_section["label"],
                    chunk_index=index,
                    page_start=page_numbers[0] if page_numbers else None,
                    page_end=page_numbers[-1] if page_numbers else None,
                    content=plain_content,
                )
            )
        return sections

    def save_upload(self, destination_dir: str, filename: str, payload: bytes) -> str:
        target_dir = Path(destination_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / filename
        target_path.write_bytes(payload)
        return str(target_path)

    def _split_sections(self, text: str) -> list[dict[str, str]]:
        lines = text.splitlines()
        sections: list[dict[str, str]] = []
        current_label = "body"
        current_lines: list[str] = []

        for line in lines:
            section_label = self._match_section_label(line)
            if section_label:
                if current_lines:
                    sections.append({"label": current_label, "content": "\n".join(current_lines)})
                current_label = section_label
                current_lines = []
                continue
            current_lines.append(line)

        if current_lines:
            sections.append({"label": current_label, "content": "\n".join(current_lines)})
        return sections

    def _match_section_label(self, line: str) -> Optional[str]:
        stripped = line.strip()
        for label, pattern in self.SECTION_PATTERNS:
            if pattern.match(stripped):
                return label
        return None

    @staticmethod
    def _clean_text(text: str) -> str:
        text = text.replace("\x00", " ")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
