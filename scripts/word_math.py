"""Small explicit LaTeX-to-OMML path for the report's notation.

Unsupported commands fail loudly. This is a report notation converter, not a
general TeX engine. Fractions, roots, accents and scripts stay editable in Word.
"""
import re
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


SYMBOLS = {
    "theta":"θ", "Delta":"Δ", "delta":"δ", "alpha":"α", "beta":"β",
    "gamma":"γ", "pi":"π", "lambda":"λ", "epsilon":"ε", "sigma":"σ",
    "tau":"τ", "phi":"φ", "mu":"μ", "rho":"ρ", "eta":"η", "nu":"ν",
    "in":"∈", "notin":"∉", "subseteq":"⊆", "le":"≤", "leq":"≤",
    "ge":"≥", "geq":"≥", "ne":"≠", "neq":"≠", "approx":"≈",
    "times":"×", "cdot":"·", "cap":"∩", "cup":"∪", "land":"∧",
    "lor":"∨", "bigwedge":"⋀", "sum":"∑", "prod":"∏", "forall":"∀",
    "exists":"∃", "ldots":"…", "cdots":"⋯", "Rightarrow":"⇒",
    "rightarrow":"→", "to":"→", "setminus":"∖", "varnothing":"∅",
    "emptyset":"∅", "mid":"|", "top":"⊤", "infty":"∞", "iff":"⇔",
    "quad":"  ", "qquad":"    ", "log":"log", "max":"max", "min":"min",
}


def node(name, children=()):
    element = OxmlElement("m:" + name)
    for child in children:
        element.append(child)
    return element


def run(text, upright=False):
    element = node("r")
    properties = node("rPr")
    if upright:
        style = node("sty")
        style.set(qn("m:val"), "p")
        properties.append(style)
    element.append(properties)
    fonts = OxmlElement("w:rPr")
    face = OxmlElement("w:rFonts")
    face.set(qn("w:ascii"), "Cambria Math")
    face.set(qn("w:hAnsi"), "Cambria Math")
    fonts.append(face)
    element.append(fonts)
    value = node("t")
    value.set(qn("xml:space"), "preserve")
    value.text = text
    element.append(value)
    return element


class Parser:
    def __init__(self, text):
        self.text = text.strip()
        self.index = 0

    def group(self):
        while self.index < len(self.text) and self.text[self.index].isspace():
            self.index += 1
        if self.index < len(self.text) and self.text[self.index] == "{":
            self.index += 1
            content = self.sequence("}")
            if self.index >= len(self.text) or self.text[self.index] != "}":
                raise ValueError("Unclosed equation group")
            self.index += 1
            return content
        return self.atom()

    def atom(self):
        if self.index >= len(self.text):
            raise ValueError("Expected equation atom")
        character = self.text[self.index]
        if character == "{":
            return self.group()
        self.index += 1
        if character != "\\":
            return [run(character)]
        match = re.match(r"[A-Za-z]+", self.text[self.index:])
        if not match:
            escaped = self.text[self.index]
            self.index += 1
            return [run(" " if escaped in ",;: " else "" if escaped == "!" else escaped)]
        command = match.group()
        self.index += len(command)
        if command in {"left", "right"}:
            return self.atom()
        if command == "frac":
            numerator, denominator = self.group(), self.group()
            return [node("f", [node("num", numerator), node("den", denominator)])]
        if command == "sqrt":
            properties = node("radPr")
            hidden = node("degHide")
            hidden.set(qn("m:val"), "1")
            properties.append(hidden)
            return [node("rad", [properties, node("deg"), node("e", self.group())])]
        if command in {"bar", "hat", "widehat"}:
            properties = node("accPr")
            char = node("chr")
            char.set(qn("m:val"), "̅" if command == "bar" else "̂")
            properties.append(char)
            return [node("acc", [properties, node("e", self.group())])]
        if command in {"mathrm", "text", "texttt", "operatorname", "mathbf", "mathcal", "mathbb"}:
            content = self.group()
            for part in content:
                for element in part.iter(qn("m:rPr")):
                    style = node("sty")
                    style.set(qn("m:val"), "b" if command == "mathbf" else "p")
                    element.append(style)
                    if command in {"mathcal", "mathbb"}:
                        script = node("scr")
                        script.set(qn("m:val"), "script" if command == "mathcal" else "double-struck")
                        element.append(script)
            return content
        if command in SYMBOLS:
            return [run(SYMBOLS[command], upright=command in {"log", "max", "min"})]
        raise ValueError(f"Unsupported equation command: \\{command}")

    def sequence(self, stop=None):
        content = []
        while self.index < len(self.text) and self.text[self.index] != stop:
            if self.text[self.index].isspace():
                self.index += 1
                continue
            base = self.atom()
            scripts = {}
            while self.index < len(self.text) and self.text[self.index] in "_^":
                marker = self.text[self.index]
                self.index += 1
                scripts[marker] = self.group()
            if scripts:
                name = "sSubSup" if len(scripts) == 2 else "sSub" if "_" in scripts else "sSup"
                parts = [node("e", base)]
                if "_" in scripts:
                    parts.append(node("sub", scripts["_"]))
                if "^" in scripts:
                    parts.append(node("sup", scripts["^"]))
                content.append(node(name, parts))
            else:
                content.extend(base)
        return content


def equation(text, display=False):
    parser = Parser(text)
    result = node("oMath", parser.sequence())
    if parser.index != len(parser.text):
        raise ValueError("Incomplete equation parse")
    if display:
        return node("oMathPara", [result])
    return result
