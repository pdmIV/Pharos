"""Visible text normalization, versioned as part of the experiment protocol."""
import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from app.schemas import Paragraph, PolicyDocument, PolicyMetadata, PolicySection, PolicyVersionMetadata

NORMALIZER_VERSION = "visible-paragraphs-v1"


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def blocks(raw: str) -> list[tuple[str, str]]:
    if re.search(r"<(?:html|body|main|article|p|h[1-6])\b", raw, re.I):
        soup = BeautifulSoup(raw, "html.parser")
        for node in soup.select("script,style,nav,header,footer,aside,noscript,form"):
            node.decompose()
        main = soup.select_one("main,article,[role=main]") or soup.body or soup
        result = []
        for node in main.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td"]):
            if node.find_parent(["p", "li", "td"]):
                continue
            text = clean(node.get_text(" ", strip=True))
            if text:
                result.append(("heading" if node.name.startswith("h") else "paragraph", text))
        return result or [("paragraph", clean(main.get_text(" ", strip=True)))]
    result = []
    markdown = raw.replace("\r\n", "\n")
    markdown = re.sub(r"(?m)^([^\n]+)\n(={3,}|-{3,})[ \t]*$", lambda m: ("# " if m[2][0] == "=" else "## ") + m[1], markdown)
    markdown = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__", lambda m: m[1] or m[2], markdown)
    # Lists often have no blank separators in OTA Markdown. Keep each item as
    # its own evidence clause rather than sending a whole list to the model.
    markdown = re.sub(r"(?m)^(?=[ \t]*(?:[*+-] |\d+[.)] ))", "\n", markdown)
    for block in re.split(r"\n\s*\n", markdown):
        # OTA extracted Markdown uses ATX headings; unwrap line-wrapped prose.
        for chunk in re.split(r"(?m)(?=^#{1,6} )", block):
            if not chunk.strip():
                continue
            lines = chunk.strip().splitlines()
            if re.match(r"^#{1,6} ", lines[0]):
                result.append(("heading", clean(re.sub(r"^#{1,6} ", "", lines[0]))))
                lines = lines[1:]
            text = clean(" ".join(lines))
            if text:
                result.append(("paragraph", text))
    return result


def normalize(raw: str, policy: PolicyMetadata, version: PolicyVersionMetadata) -> PolicyDocument:
    sections: list[PolicySection] = []
    counts: dict[str, int] = {}
    for kind, text in blocks(raw):
        if not text:
            continue
        if kind == "heading" or not sections:
            heading = text if kind == "heading" else None
            slug = re.sub(r"[^a-z0-9]+", "-", (heading or "preamble").lower()).strip("-")[:70] or "section"
            counts[slug] = counts.get(slug, 0) + 1
            sections.append(PolicySection(section_id=f"{slug}-{counts[slug]}", heading=heading, text="", position=len(sections), paragraphs=[]))
        if kind != "heading":
            section = sections[-1]
            section.paragraphs.append(Paragraph(clause_id=f"{section.section_id}-p{len(section.paragraphs)+1}", text=text, position=len(section.paragraphs)))
    for section in sections:
        section.text = "\n\n".join(p.text for p in section.paragraphs)
    normalized = "\n\n".join(x for s in sections for x in [s.heading, *[p.text for p in s.paragraphs]] if x)
    if not normalized:
        raise ValueError("Document contains no usable policy text.")
    return PolicyDocument(**(policy.model_dump() | version.model_dump()), original_content=raw, normalized_text=normalized, sections=sections, content_hash=hashlib.sha256(normalized.encode()).hexdigest(), raw_hash=hashlib.sha256(raw.encode()).hexdigest(), retrieved_at=datetime.now(timezone.utc))
