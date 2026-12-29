"""Fills the ODT template: {{NAME}} placeholders and one {{SECTIONS}} paragraph."""
import re
import zipfile
from xml.etree import ElementTree
from xml.sax.saxutils import escape

_PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
_SECTIONS = re.compile(r"<text:p[^>]*>\{\{SECTIONS\}\}</text:p>")


def _xml(text):
    return escape(str(text)).replace("\n", "<text:line-break/>")


def fill(content, values, sections):
    # One pass over the template only: text from the client's data is never read as a placeholder
    before, after = _SECTIONS.split(content)
    before, after = (_PLACEHOLDER.sub(lambda match: _xml(values[match.group(1)]), part) for part in (before, after))
    body = "".join(
        f'<text:p text:style-name="Heading">{number}. {_xml(title)}</text:p>'
        + "".join(f'<text:p text:style-name="Item">{_xml(line)}</text:p>' for line in lines)
        for number, (title, lines) in enumerate(sections, 1))
    filled = before + body + after
    ElementTree.fromstring(filled)  # a broken document is never written
    return filled


def write_letter(template, target, values, sections):
    with zipfile.ZipFile(template) as source:
        content = fill(source.read("content.xml").decode("utf-8"), values, sections)
        with zipfile.ZipFile(target, "x") as result:  # "x": an existing letter is never overwritten
            for entry in source.infolist():
                result.writestr(entry, content if entry.filename == "content.xml" else source.read(entry))
