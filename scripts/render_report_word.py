"""Render a generated DOCX through an isolated, invisible Word automation instance.

No mouse, keyboard, foreground window, or user's open document is operated.
Requires Windows, Microsoft Word, and pywin32. The report builder itself uses
python-docx and does not require Word.
"""
import argparse
import json
from pathlib import Path
import os
from xml.etree import ElementTree
from zipfile import ZipFile


def normalize_metadata(path):
    """Keep Word's local user identity out of the generated research artifact.

    Only core properties change; all document, image, equation and note parts
    retain their exact bytes from the reviewed Word render.
    """
    cp = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
    dc = "http://purl.org/dc/elements/1.1/"
    for prefix, uri in {
        "cp": cp,
        "dc": dc,
        "dcterms": "http://purl.org/dc/terms/",
        "dcmitype": "http://purl.org/dc/dcmitype/",
        "xsi": "http://www.w3.org/2001/XMLSchema-instance",
    }.items():
        ElementTree.register_namespace(prefix, uri)
    temporary = path.with_suffix(".metadata.tmp")
    try:
        with ZipFile(path) as original, ZipFile(temporary, "w") as cleaned:
            for entry in original.infolist():
                data = original.read(entry.filename)
                if entry.filename == "docProps/core.xml":
                    root = ElementTree.fromstring(data)
                    for tag in [f"{{{dc}}}creator", f"{{{cp}}}lastModifiedBy"]:
                        element = root.find(tag)
                        if element is None:
                            element = ElementTree.SubElement(root, tag)
                        element.text = "StateForge"
                    data = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
                cleaned.writestr(entry, data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("docx", type=Path)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--update-fields", action="store_true", help="Save refreshed TOC/page fields back to the generated document")
    args = parser.parse_args()
    source = args.docx.resolve(strict=True)
    destination = args.pdf.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    application = document = None
    try:
        application = win32com.client.DispatchEx("Word.Application")
        if application.Documents.Count:
            raise RuntimeError("Expected a new Word automation instance without open documents")
        application.Visible = False
        application.DisplayAlerts = 0
        document = application.Documents.Open(str(source), ConfirmConversions=False,
                                              ReadOnly=not args.update_fields, AddToRecentFiles=False,
                                              Visible=False, OpenAndRepair=False, NoEncodingDialog=True)
        document.Fields.Update()
        for index in range(1, document.TablesOfContents.Count + 1):
            document.TablesOfContents(index).Update()
        document.Repaginate()
        for index in range(1, document.TablesOfContents.Count + 1):
            document.TablesOfContents(index).UpdatePageNumbers()
        document.Repaginate()
        pages = document.ComputeStatistics(2)
        if args.update_fields:
            document.Save()
        document.ExportAsFixedFormat(str(destination), 17, OpenAfterExport=False,
                                     OptimizeFor=0, Range=0, Item=0, IncludeDocProps=False,
                                     KeepIRM=False, CreateBookmarks=1, DocStructureTags=True,
                                     BitmapMissingFonts=True, UseISO19005_1=False)
        if not destination.is_file() or not destination.stat().st_size:
            raise RuntimeError("Word did not create a nonempty PDF")
        print(json.dumps({"docx":str(source), "pdf":str(destination), "pages":pages,
                          "renderer":"Microsoft Word COM, isolated invisible instance",
                          "word_version":str(application.Version)}, ensure_ascii=False))
    finally:
        if document is not None:
            document.Close(SaveChanges=0)
        if application is not None:
            application.Quit(SaveChanges=0)
        pythoncom.CoUninitialize()
    if args.update_fields:
        normalize_metadata(source)


if __name__ == "__main__":
    main()
