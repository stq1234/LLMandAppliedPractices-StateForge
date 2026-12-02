"""Assemble the complete readable Markdown companion to the Word report."""
import argparse
import json
from pathlib import Path
import re


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=root / "manuscript" / "StateForge_report.md")
    args = parser.parse_args()
    destination = args.output.resolve()
    references = {item["cite_key"]:item for item in json.loads((root/"references"/"literature.json").read_text(encoding="utf-8-sig"))["records"]}
    parts = []
    for path in sorted((root / "manuscript" / "sections").glob("*.md")):
        text = path.read_text(encoding="utf-8-sig").strip()

        def relocate(match):
            target = (path.parent / match[2]).resolve()
            import os
            relative = os.path.relpath(target, destination.parent).replace("\\", "/")
            return f"![{match[1]}]({relative})"

        text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", relocate, text)
        text = text.replace("\\\\(", "\\(").replace("\\\\)", "\\)")
        text = re.sub(r"\\\((.+?)\\\)", lambda match: "$" + match[1] + "$", text)
        parts.append(text)
    body = "\n\n".join(parts)
    notes, used = [], []

    def citation(match):
        sources = []
        for key in re.findall(r"@([A-Za-z0-9_-]+)", match[0]):
            record = references[key]
            if key not in used:
                used.append(key)
            authors = record["authors"]
            author = authors[0]+" et al." if len(authors)>3 else " and ".join(authors) if len(authors)==2 else ", ".join(authors)
            tail = record["citation"].partition(record["title"])[2].strip(" .")
            sources.append(f'{author}, “[{record["title"]}]({record["primary_source_url"]}),” {tail or record["year"]}.')
        notes.append(" ".join(sources))
        return f"[^{len(notes)}]"

    body = re.sub(r"\[@[^\]]+\]", citation, body)
    toc = []
    for match in re.finditer(r"^(#{2,4})\s+(.+)$", body, re.MULTILINE):
        label = match[2]
        if label == "目录":
            continue
        anchor = re.sub(r"[^\w\- ]", "", label.lower()).replace(" ", "-")
        toc.append("  "*(len(match[1])-2)+f"- [{label}](#{anchor})")
    toc.append("- [参考文献](#参考文献)")
    body = body.replace("<!-- TOC -->", "\n".join(toc)).replace("<!-- PAGEBREAK -->", "")
    bibliography = ["## 参考文献", ""]
    for key in used:
        item = references[key]
        bibliography.append(item["citation"].replace(item["title"], f'[{item["title"]}]({item["primary_source_url"]})', 1))
        bibliography.append("")
    footnotes = [f"[^{index}]: {note}" for index, note in enumerate(notes, 1)]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(body.rstrip()+"\n\n"+"\n".join(bibliography)+"\n"+"\n\n".join(footnotes)+"\n", encoding="utf-8")
    print(json.dumps({"path":str(destination), "sections":len(parts), "citations":len(notes), "references":len(used)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
