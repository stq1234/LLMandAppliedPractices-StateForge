"""Build the Chinese research report with native Word structure and equations.

Requires python-docx and lxml. Use the document-authoring runtime supplied by
the host environment. Rendering and page-by-page inspection are separate.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from lxml import etree

from word_math import equation

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
INLINE = re.compile(r"(\[@[^\]]+\]|\*\*.+?\*\*|`[^`]+`|\$[^$\n]+\$|\\\(.+?\\\)|\[[^\]]+\]\([^)]+\))")


def fonts(style, size, chinese="宋体"):
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    props = style.element.get_or_add_rPr()
    face = props.find(qn("w:rFonts"))
    if face is None:
        face = OxmlElement("w:rFonts")
        props.insert(0, face)
    for key in list(face.attrib):
        if key.endswith("Theme"):
            del face.attrib[key]
    for key, value in (("ascii", "Times New Roman"), ("hAnsi", "Times New Roman"), ("eastAsia", chinese), ("cs", "Times New Roman")):
        face.set(qn("w:" + key), value)


def add_link(paragraph, text, url, bold=False):
    rel = paragraph.part.relate_to(url, R + "/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1F4E79")
    properties.append(color)
    if bold:
        properties.append(OxmlElement("w:b"))
    run.append(properties)
    value = OxmlElement("w:t")
    value.text = text
    value.set(qn("xml:space"), "preserve")
    run.append(value)
    link.append(run)
    paragraph._p.append(link)


class Builder:
    def __init__(self, references):
        self.doc = Document()
        self.references = {record["cite_key"]:record for record in references["records"]}
        self.notes = []
        self.used = []
        self.source = None
        self.equations = 0
        self.tables = 0
        self.images = 0
        self.setup()

    def setup(self):
        section = self.doc.sections[0]
        section.page_width, section.page_height = Inches(8.5), Inches(11)
        section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
        section.header_distance = section.footer_distance = Inches(0.5)
        normal = self.doc.styles["Normal"]
        fonts(normal, 12)
        normal.paragraph_format.first_line_indent = Pt(0)
        normal.paragraph_format.line_spacing = 1.25
        normal.paragraph_format.space_after = Pt(12)
        normal.paragraph_format.widow_control = True
        for name, size in (("Title", 19), ("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12.5)):
            style = self.doc.styles[name]
            fonts(style, size, "黑体")
            style.font.color.rgb = RGBColor(0, 0, 0)
            style.paragraph_format.keep_with_next = True
            style.paragraph_format.space_before = Pt(18)
            style.paragraph_format.space_after = Pt(12)
            style.paragraph_format.first_line_indent = Pt(0)
        for name, size in (("Caption", 10.5), ("Footnote Text", 9), ("Footnote Reference", 9), ("Code", 10)):
            if name not in self.doc.styles:
                kind = WD_STYLE_TYPE.CHARACTER if name == "Footnote Reference" else WD_STYLE_TYPE.PARAGRAPH
                self.doc.styles.add_style(name, kind)
            fonts(self.doc.styles[name], size)
        self.doc.styles["Footnote Reference"].font.superscript = True
        note = self.doc.styles["Footnote Text"]
        note.paragraph_format.line_spacing = 1
        note.paragraph_format.space_after = Pt(3)
        self.doc.styles["Caption"].paragraph_format.keep_with_next = False
        self.doc.styles["Caption"].font.color.rgb = RGBColor(0, 0, 0)
        self.doc.styles["Caption"].font.italic = False
        self.doc.styles["Caption"].paragraph_format.space_before = Pt(6)
        self.doc.styles["Caption"].paragraph_format.space_after = Pt(12)
        self.doc.styles["Code"].paragraph_format.line_spacing = 1.05
        if "TOC Heading" not in self.doc.styles:
            self.doc.styles.add_style("TOC Heading", WD_STYLE_TYPE.PARAGRAPH)
        fonts(self.doc.styles["TOC Heading"], 16, "黑体")
        toc_outline = OxmlElement("w:outlineLvl")
        toc_outline.set(qn("w:val"), "9")
        self.doc.styles["TOC Heading"].element.get_or_add_pPr().append(toc_outline)
        for name in ("TOC 1", "TOC 2", "TOC 3"):
            if name not in self.doc.styles:
                self.doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            fonts(self.doc.styles[name], 11)
            self.doc.styles[name].font.color.rgb = RGBColor(0, 0, 0)
            self.doc.styles[name].paragraph_format.line_spacing = 1.1
            self.doc.styles[name].paragraph_format.space_before = Pt(0)
            self.doc.styles[name].paragraph_format.space_after = Pt(3)
        for border in self.doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
            border.set(qn("w:val"), "nil")
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), "PAGE")
        footer._p.append(field)
        settings = self.doc.settings.element
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)
        self.doc.core_properties.author = "StateForge"
        self.doc.core_properties.last_modified_by = "StateForge"
        self.doc.core_properties.created = datetime.now(timezone.utc)
        self.doc.core_properties.title = "StateForge：持续仓库编程中的需求状态管理"

    def cite(self, paragraph, keys):
        records = []
        for key in re.findall(r"@([A-Za-z0-9_-]+)", keys):
            if key not in self.references:
                raise ValueError(f"Unknown citation key: {key}")
            records.append(self.references[key])
            if key not in self.used:
                self.used.append(key)
        if not records:
            raise ValueError(f"Empty citation: {keys}")
        self.notes.append(records)
        run = paragraph.add_run()
        run.style = self.doc.styles["Footnote Reference"]
        mark = OxmlElement("w:footnoteReference")
        mark.set(qn("w:id"), str(len(self.notes)))
        run._r.append(mark)

    def inline(self, paragraph, text, bold=False):
        text = text.replace("\\\\(", "\\(").replace("\\\\)", "\\)")
        for token in INLINE.split(text):
            if not token:
                continue
            if token.startswith("[@"):
                self.cite(paragraph, token)
            elif token.startswith("**") and token.endswith("**"):
                self.inline(paragraph, token[2:-2], bold=True)
            elif token.startswith("$") and token.endswith("$"):
                paragraph._p.append(equation(token[1:-1]))
                self.equations += 1
            elif token.startswith("\\(") and token.endswith("\\)"):
                paragraph._p.append(equation(token[2:-2]))
                self.equations += 1
            elif token.startswith("`") and token.endswith("`"):
                run = paragraph.add_run(token[1:-1])
                run.font.name = "Consolas"
                run.font.size = Pt(10.5)
                run.bold = bold
            elif (match := re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", token)):
                add_link(paragraph, match[1], match[2], bold)
            else:
                run = paragraph.add_run(token)
                run.bold = bold

    def table(self, lines):
        rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines]
        rows = [row for row in rows if not all(re.fullmatch(r":?-+:?", cell.replace(" ", "")) for cell in row)]
        columns = len(rows[0])
        if any(len(row) != columns for row in rows):
            raise ValueError(f"Table column mismatch in {self.source}")
        table = self.doc.add_table(rows=0, cols=columns)
        table.autofit = False
        table.style = "Table Grid"
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            border = OxmlElement("w:" + edge)
            for key, value in (("val", "single"), ("sz", "4"), ("color", "D9D9D9")):
                border.set(qn("w:" + key), value)
            borders.append(border)
        table._tbl.tblPr.append(borders)
        widths = {2:[2.0,4.5],3:[1.3,2.5,2.7],4:[1.2,1.6,1.3,2.4],5:[1.2,1.35,1.35,1.3,1.3]}.get(columns, [6.5/columns]*columns)
        if rows[0][0] == "任务":
            widths = [1.65, 2.25, 2.6]
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
        for index, row in enumerate(rows):
            cells = table.add_row().cells
            no_split = OxmlElement("w:cantSplit")
            table.rows[-1]._tr.get_or_add_trPr().append(no_split)
            for cell, text, width in zip(cells, row, widths):
                cell.width = Inches(width)
                padding = OxmlElement("w:tcMar")
                for edge in ("top", "left", "bottom", "right"):
                    margin = OxmlElement("w:" + edge)
                    margin.set(qn("w:w"), "75")
                    margin.set(qn("w:type"), "dxa")
                    padding.append(margin)
                cell._tc.get_or_add_tcPr().append(padding)
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(6)
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.line_spacing = 1.1
                self.inline(p, text, bold=index == 0)
                for run in p.runs:
                    run.font.size = Pt(10.5)
                if index == 0:
                    shade = OxmlElement("w:shd")
                    shade.set(qn("w:fill"), "E8EDF2")
                    cell._tc.get_or_add_tcPr().append(shade)
            if index == 0:
                repeat = OxmlElement("w:tblHeader")
                table.rows[0]._tr.get_or_add_trPr().append(repeat)
                for cell in cells:
                    cell.paragraphs[0].paragraph_format.keep_with_next = True
        self.doc.add_paragraph().paragraph_format.space_after = Pt(0)
        self.tables += 1

    def add_markdown(self, path):
        self.source = path
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        index = 0
        while index < len(lines):
            line = lines[index].strip()
            index += 1
            if not line:
                continue
            if line == "$$":
                math = []
                while index < len(lines) and lines[index].strip() != "$$":
                    math.append(lines[index])
                    index += 1
                if index == len(lines):
                    raise ValueError(f"Unclosed display equation: {path}")
                index += 1
                paragraph = self.doc.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph._p.append(equation(" ".join(math), display=True))
                self.equations += 1
            elif line.startswith("```"):
                code = []
                while index < len(lines) and not lines[index].strip().startswith("```"):
                    code.append(lines[index])
                    index += 1
                index += 1
                paragraph = self.doc.add_paragraph("\n".join(code), style="Code")
                paragraph.paragraph_format.keep_together = len(code) <= 30
            elif line.startswith("|"):
                table_lines = [line]
                while index < len(lines) and lines[index].strip().startswith("|"):
                    table_lines.append(lines[index])
                    index += 1
                self.table(table_lines)
            elif match := re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line):
                picture_path = (path.parent / match[2]).resolve()
                paragraph = self.doc.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.paragraph_format.keep_with_next = True
                paragraph.add_run().add_picture(str(picture_path), width=Inches(6.3))
                if match[1]:
                    caption = self.doc.add_paragraph(style="Caption")
                    self.inline(caption, match[1])
                self.images += 1
            elif match := re.match(r"^(#{1,4})\s+(.+)$", line):
                depth = len(match[1])
                style = "Title" if depth == 1 else "Heading " + str(depth-1)
                if match[2] == "目录":
                    style = "TOC Heading"
                paragraph = self.doc.add_paragraph(style=style)
                self.inline(paragraph, match[2])
            elif line == "<!-- TOC -->":
                paragraph = self.doc.add_paragraph()
                field = OxmlElement("w:fldSimple")
                field.set(qn("w:instr"), 'TOC \\o "1-3" \\h \\z \\u')
                paragraph._p.append(field)
            elif line == "<!-- PAGEBREAK -->":
                self.doc.add_page_break()
            elif line == "---":
                continue
            else:
                style = None
                if re.match(r"^[-*]\s+", line):
                    line = re.sub(r"^[-*]\s+", "", line)
                    style = "List Bullet"
                elif re.match(r"^\d+\.\s+", line):
                    line = re.sub(r"^\d+\.\s+", "", line)
                    style = "List Number"
                elif re.match(r"^(?:\*\*)?[表图]\s*\d+(?:\.\d+)?(?:\s+|[：:])", line):
                    style = "Caption"
                paragraph = self.doc.add_paragraph(style=style)
                if style == "Caption" and re.match(r"^(\*\*)?表", line):
                    paragraph.paragraph_format.keep_with_next = True
                self.inline(paragraph, line)
                following = next((value.strip() for value in lines[index:] if value.strip()), "")
                if following == "$$":
                    paragraph.paragraph_format.keep_with_next = True

    def bibliography(self):
        self.doc.add_heading("参考文献", level=1)
        for key in self.used:
            record = self.references[key]
            p = self.doc.add_paragraph()
            self.inline(p, record["citation"])
            p.add_run(" ")
            add_link(p, record["primary_source_url"], record["primary_source_url"])

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(path)
        if not self.notes:
            return
        with ZipFile(path) as archive:
            files = {name:archive.read(name) for name in archive.namelist()}
        root = etree.Element(f"{{{W}}}footnotes", nsmap={"w":W, "r":R})
        relationships = etree.Element(f"{{{PKG}}}Relationships", nsmap={None:PKG})
        for identifier, kind, tag in ((-1,"separator","separator"),(0,"continuationSeparator","continuationSeparator")):
            note = etree.SubElement(root, f"{{{W}}}footnote", {f"{{{W}}}id":str(identifier), f"{{{W}}}type":kind})
            p = etree.SubElement(note, f"{{{W}}}p")
            run = etree.SubElement(p, f"{{{W}}}r")
            etree.SubElement(run, f"{{{W}}}{tag}")
        relation_index = 0
        for identifier, records in enumerate(self.notes, 1):
            note = etree.SubElement(root, f"{{{W}}}footnote", {f"{{{W}}}id":str(identifier)})
            p = etree.SubElement(note, f"{{{W}}}p")
            props = etree.SubElement(p, f"{{{W}}}pPr")
            etree.SubElement(props, f"{{{W}}}pStyle", {f"{{{W}}}val":"FootnoteText"})
            mark = etree.SubElement(p, f"{{{W}}}r")
            mark_props = etree.SubElement(mark, f"{{{W}}}rPr")
            etree.SubElement(mark_props, f"{{{W}}}vertAlign", {f"{{{W}}}val":"superscript"})
            etree.SubElement(mark, f"{{{W}}}footnoteRef")
            for record in records:
                title = record["title"]
                authors = record["authors"]
                author_text = authors[0] + " et al." if len(authors) > 3 else " and ".join(authors) if len(authors) == 2 else ", ".join(authors[:-1]) + ", and " + authors[-1] if len(authors) > 2 else authors[0]
                tail = record["citation"].partition(title)[2].strip(" .")
                before = author_text + ', “'
                after = ',” ' + (tail if tail else str(record["year"])) + "."
                for segment in (" " + before,):
                    run = etree.SubElement(p, f"{{{W}}}r")
                    etree.SubElement(run, f"{{{W}}}t", {qn("xml:space"):"preserve"}).text = segment
                relation_index += 1
                rel_id = f"sfNote{relation_index}"
                etree.SubElement(relationships, f"{{{PKG}}}Relationship", Id=rel_id, Type=R+"/hyperlink", Target=record["primary_source_url"], TargetMode="External")
                link = etree.SubElement(p, f"{{{W}}}hyperlink", {f"{{{R}}}id":rel_id})
                run = etree.SubElement(link, f"{{{W}}}r")
                etree.SubElement(run, f"{{{W}}}t").text = title
                run = etree.SubElement(p, f"{{{W}}}r")
                etree.SubElement(run, f"{{{W}}}t", {qn("xml:space"):"preserve"}).text = after
        serialize = lambda value: etree.tostring(value, encoding="UTF-8", xml_declaration=True, standalone=True)
        files["word/footnotes.xml"] = serialize(root)
        files["word/_rels/footnotes.xml.rels"] = serialize(relationships)
        rels = etree.fromstring(files["word/_rels/document.xml.rels"])
        etree.SubElement(rels, f"{{{PKG}}}Relationship", Id="sfFootnotes", Type=R+"/footnotes", Target="footnotes.xml")
        files["word/_rels/document.xml.rels"] = serialize(rels)
        types = etree.fromstring(files["[Content_Types].xml"])
        etree.SubElement(types, f"{{{CT}}}Override", PartName="/word/footnotes.xml", ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml")
        files["[Content_Types].xml"] = serialize(types)
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--sections", type=Path, default=root/"manuscript"/"sections")
    parser.add_argument("--output", type=Path, default=root/"manuscript"/"StateForge_report.docx")
    parser.add_argument("--references", type=Path, default=root/"references"/"literature.json")
    parser.add_argument("--no-bibliography", action="store_true")
    args = parser.parse_args()
    builder = Builder(json.loads(args.references.read_text(encoding="utf-8-sig")))
    paths = sorted(args.sections.glob("*.md"))
    if not paths:
        raise SystemExit("No manuscript sections found")
    for path in paths:
        builder.add_markdown(path)
    if not args.no_bibliography:
        builder.bibliography()
    builder.save(args.output)
    print(json.dumps({"path":str(args.output), "sections":len(paths), "equations":builder.equations,
                      "tables":builder.tables, "images":builder.images, "footnotes":len(builder.notes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
