"""
Build doc/xrr_manual.pdf from doc/xrr_manual.tex without a LaTeX installation.

    python doc/build_manual.py            # writes doc/xrr_manual.pdf (--html: also the HTML)

The .tex file is the source: it compiles with pdflatex where LaTeX is available
(figures/*.pdf). This script converts the subset of LaTeX the manual uses (sections,
lists, description, lstlisting, tabular with booktabs, figures, quote, \\texttt and
friends, simple inline math, \\label/\\ref) to HTML (figures/*.svg) and prints it to PDF
with weasyprint. Keep the manual within that subset.
"""

import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "xrr_manual.tex")

MATH = [
    (r"\pm", "±"), (r"\times", "×"), (r"\approx", "≈"), (r"\leq", "≤"), (r"\geq", "≥"),
    (r"\to", "→"), (r"\theta", "θ"), (r"\psi", "ψ"), (r"\delta", "δ"), (r"\Delta", "Δ"),
    (r"\mu", "µ"), (r"\cdot", "·"), (r"\sin", "sin "), (r"\tan", "tan "), (r"^\circ", "°"),
    (r"\,", "&#8201;"),
]


def find_group(s, i):
    """s[i] == '{': return (content, index after the closing brace)."""
    assert s[i] == "{", s[i:i + 30]
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{" and s[j - 1] != "\\":
            depth += 1
        elif s[j] == "}" and s[j - 1] != "\\":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    raise ValueError("unbalanced braces near " + s[i:i + 40])


def replace_command(s, name, fn):
    """Replace \\name{arg} by fn(arg), arguments with nested braces."""
    out, i = [], 0
    token = "\\" + name + "{"
    while True:
        k = s.find(token, i)
        if k < 0:
            out.append(s[i:])
            return "".join(out)
        out.append(s[i:k])
        arg, end = find_group(s, k + len(token) - 1)
        out.append(fn(arg))
        i = end


def math(m):
    t = m.group(1)
    t = re.sub(r"\\mathrm\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\\text\{([^}]*)\}", r"\1", t)
    for a, b in MATH:
        t = t.replace(a, b)
    t = re.sub(r"_\{([^}]*)\}", r"<sub>\1</sub>", t)
    t = re.sub(r"_(\w)", r"<sub>\1</sub>", t)
    t = re.sub(r"\^\{([^}]*)\}", r"<sup>\1</sup>", t)
    return "<i>" + t + "</i>" if re.fullmatch(r"[A-Za-z]", t) else t


class Converter:
    def __init__(self, labels):
        self.labels = labels

    def inline(self, s):
        s = s.replace("<", "&lt;").replace(">", "&gt;")
        s = re.sub(r"(?<!\\)%.*", "", s)  # comments
        s = re.sub(r"\$([^$]+)\$", math, s)
        for name, tag in (("texttt", "code"), ("textbf", "b"), ("emph", "em"), ("textit", "em")):
            s = replace_command(s, name, lambda a, tag=tag: f"<{tag}>{a}</{tag}>")
        s = replace_command(s, "url", lambda a: f'<a href="{a}">{a}</a>')
        s = replace_command(s, "ref", lambda a: f'<a href="#{a}">{self.labels.get(a, "??")}</a>')
        s = re.sub(r"\\label\{[^}]*\}", "", s)
        s = s.replace("\\ldots{}", "…").replace("\\ldots", "…")
        s = s.replace("``", "“").replace("''", "”").replace("---", "—").replace("--", "–")
        s = s.replace("~", "&nbsp;").replace("\\\\", "<br>")
        for a, b in (("\\_", "_"), ("\\&", "&amp;"), ("\\%", "%"), ("\\#", "#"),
                     ("\\{", "{"), ("\\}", "}"), ("\\ ", " ")):
            s = s.replace(a, b)
        return s

    def table(self, body):
        body = re.sub(r"\\(toprule|bottomrule)", "", body)
        rows = [r for r in re.split(r"\\\\", body)]
        out, header = ["<table>"], True
        for r in rows:
            if "\\midrule" in r:
                header = False
                r = r.replace("\\midrule", "")
            if not r.strip():
                continue
            cells = [self.inline(c.strip()) for c in r.split("&")]
            tag = "th" if header else "td"
            out.append("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>")
        out.append("</table>")
        return "\n".join(out)


def collect_labels(body):
    """Numbers of sections, figures and tables, in document order."""
    labels, sec, sub, fig, tab, appendix = {}, 0, 0, 0, 0, False
    current = None
    for m in re.finditer(r"\\(section|subsection|appendix|begin\{figure\}|begin\{table\}|label)(?![a-z])(\{[^}]*\})?", body):
        kind = m.group(1)
        if kind == "appendix":
            appendix, sec = True, 0
        elif kind == "section":
            sec += 1; sub = 0
            current = chr(64 + sec) if appendix else str(sec)
        elif kind == "subsection":
            sub += 1
            current = f"{chr(64 + sec) if appendix else sec}.{sub}"
        elif kind == "begin{figure}":
            fig += 1; current = str(fig)
        elif kind == "begin{table}":
            tab += 1; current = str(tab)
        elif kind == "label":
            labels[m.group(2)[1:-1]] = current
    return labels


def convert(tex):
    title = re.search(r"\\title\{(.*?)\}\s*\n\\author", tex, re.S).group(1)
    title = re.sub(r"\\\\\[[^]]*\]", "<br>", title).replace("\\large ", "")
    author = re.search(r"\\author\{([^}]*)\}", tex).group(1)
    date = re.search(r"\\date\{([^}]*)\}", tex).group(1)
    body = tex.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    body = re.sub(r"(?m)^%.*\n", "", body)
    labels = collect_labels(body)
    c = Converter(labels)
    blocks = {}

    def keep(htmltext):
        key = f"@@BLOCK{len(blocks)}@@"
        blocks[key] = htmltext
        return "\n\n" + key + "\n\n"

    body = re.sub(r"\\begin\{lstlisting\}\n?(.*?)\\end\{lstlisting\}",
                  lambda m: keep("<pre>" + html.escape(m.group(1).rstrip()) + "</pre>"), body, flags=re.S)

    fig_no = [0]
    def figure(m):
        fig_no[0] += 1
        inner = m.group(1)
        width = re.search(r"width=([0-9.]*)\\textwidth", inner)
        pct = float(width.group(1) or 1) * 100 if width else 100
        src = re.search(r"\\includegraphics(?:\[[^]]*\])?\{([^}]*)\}", inner).group(1)
        cap, _ = find_group(inner, inner.index("\\caption{") + 8)
        label = re.search(r"\\label\{([^}]*)\}", inner)
        anchor = f' id="{label.group(1)}"' if label else ""
        return keep(f'<figure{anchor}><img src="{src}.svg" style="width:{pct:.0f}%">'
                    f"<figcaption><b>Figure {fig_no[0]}.</b> {c.inline(cap)}</figcaption></figure>")
    body = re.sub(r"\\begin\{figure\}(?:\[[^]]*\])?(.*?)\\end\{figure\}", figure, body, flags=re.S)

    tab_no = [0]
    def table(m):
        tab_no[0] += 1
        inner = m.group(1)
        cap, _ = find_group(inner, inner.index("\\caption{") + 8)
        label = re.search(r"\\label\{([^}]*)\}", inner)
        anchor = f' id="{label.group(1)}"' if label else ""
        tab = re.search(r"\\begin\{tabular\}\{.*?\}\n(.*?)\\end\{tabular\}", inner, re.S).group(1)
        return keep(f'<div class="table"{anchor}><div class="caption"><b>Table {tab_no[0]}.</b> '
                    f"{c.inline(cap)}</div>{c.table(tab)}</div>")
    body = re.sub(r"\\begin\{table\}(?:\[[^]]*\])?(.*?)\\end\{table\}", table, body, flags=re.S)

    body = body.replace("\\maketitle", keep(
        f'<div class="titlepage"><h1>{c.inline(title).replace("&lt;br&gt;", "<br>")}</h1><p class="author">{author}</p>'
        f'<p class="date">{date}</p></div>'))

    # sections
    toc = []
    state = {"appendix": False, "sec": 0, "sub": 0}
    def heading(m):
        kind, text = m.group(1), m.group(2)
        label = re.match(r"\s*\\label\{([^}]*)\}", body[m.end():])
        anchor = label.group(1) if label else f"h{len(toc)}"
        if kind == "section":
            state["sec"] += 1; state["sub"] = 0
            num = chr(64 + state["sec"]) if state["appendix"] else str(state["sec"])
            if state["appendix"]:
                num = "Appendix " + num
            toc.append((1, num, c.inline(text), anchor))
            return keep(f'<h2 id="{anchor}">{num}&ensp;{c.inline(text)}</h2>')
        if kind == "subsection":
            state["sub"] += 1
            s = chr(64 + state["sec"]) if state["appendix"] else str(state["sec"])
            num = f"{s}.{state['sub']}"
            toc.append((2, num, c.inline(text), anchor))
            return keep(f'<h3 id="{anchor}">{num}&ensp;{c.inline(text)}</h3>')
        return keep(f"<h4>{c.inline(text)}</h4>")

    def sections(text):
        out, i = [], 0
        pattern = re.compile(r"\\(section|subsection|subsubsection)\{|\\appendix")
        while True:
            m = pattern.search(text, i)
            if not m:
                out.append(text[i:]); break
            out.append(text[i:m.start()])
            if m.group(0) == "\\appendix":
                state["appendix"], state["sec"] = True, 0
                i = m.end(); continue
            arg, end = find_group(text, m.end() - 1)
            fake = type("M", (), {"group": lambda self, k: (m.group(1), arg)[k - 1], "end": lambda self: end})()
            out.append(heading(fake))
            i = end
        return "".join(out)
    global_body = body
    body = sections(body)

    # lists (innermost first)
    def lists(text):
        env = re.compile(r"\\begin\{(itemize|enumerate|description)\}((?:(?!\\begin\{(?:itemize|enumerate|description)\}).)*?)\\end\{\1\}", re.S)
        while True:
            m = env.search(text)
            if not m:
                return text
            kind, inner = m.group(1), m.group(2)
            items = re.split(r"\\item", inner)[1:]
            li = []
            for it in items:
                if kind == "description":
                    term, rest = "", it
                    if it.lstrip().startswith("["):
                        st = it.index("[")
                        depth, j = 0, st
                        for j in range(st, len(it)):
                            if it[j] == "[": depth += 1
                            elif it[j] == "]":
                                depth -= 1
                                if depth == 0: break
                        term, rest = it[st + 1:j], it[j + 1:]
                    li.append(f"<dt>{c.inline(term)}</dt><dd>{paragraphs(rest)}</dd>")
                else:
                    li.append(f"<li>{paragraphs(it)}</li>")
            tag = {"itemize": "ul", "enumerate": "ol", "description": "dl"}[kind]
            text = text[:m.start()] + keep(f"<{tag}>" + "".join(li) + f"</{tag}>") + text[m.end():]

    def paragraphs(text):
        parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        out = []
        for p in parts:
            if re.fullmatch(r"@@BLOCK\d+@@", p):
                out.append(p)
            else:
                out.append("<p>" + c.inline(p) + "</p>" if len(parts) > 1 else c.inline(p))
        return "\n".join(out)

    body = lists(body)
    body = re.sub(r"\\begin\{quote\}(.*?)\\end\{quote\}",
                  lambda m: keep('<div class="note">' + paragraphs(m.group(1)) + "</div>"), body, flags=re.S)
    body = re.sub(r"\\begin\{center\}|\\end\{center\}|\\centering", "", body)

    toc_html = '<nav class="toc"><h2>Contents</h2><ul>' + "".join(
        f'<li class="l{lvl}"><a href="#{a}">{num}&ensp;{t}</a></li>' for lvl, num, t, a in toc) + "</ul></nav>"
    body = body.replace("\\tableofcontents", keep(toc_html))

    parts = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    out = []
    for p in parts:
        if re.fullmatch(r"@@BLOCK\d+@@", p):
            out.append(p)
        else:
            para = c.inline(p)
            if para.strip():  # a paragraph holding only a \label would break "keep with next"
                out.append("<p>" + para + "</p>")
    text = "\n".join(out)
    for _ in range(5):  # nested blocks
        for k, v in blocks.items():
            text = text.replace(k, v)
    if "@@BLOCK" in text or "\\" in re.sub(r"<pre>.*?</pre>", "", text, flags=re.S):
        leftovers = set(re.findall(r"\\[A-Za-z]+", re.sub(r"<pre>.*?</pre>", "", text, flags=re.S)))
        if leftovers or "@@BLOCK" in text:
            print("warning: unconverted LaTeX:", sorted(leftovers)[:20], file=sys.stderr)
    return title, text


CSS = """
@page { size: A4; margin: 2.2cm 2.2cm 2.4cm 2.2cm;
        @bottom-center { content: counter(page); font: 9pt 'DejaVu Sans'; color: #6b6b6b; } }
@page :first { @bottom-center { content: none; } }
body { font-family: 'DejaVu Serif', serif; font-size: 10pt; line-height: 1.42; color: #1f1f1f; }
h1 { font-family: 'DejaVu Sans'; font-size: 22pt; margin: 0 0 .2em 0; }
h2 { font-family: 'DejaVu Sans'; font-size: 14pt; margin: 1.4em 0 .4em; page-break-after: avoid;
     border-bottom: 1px solid #d0d0d0; padding-bottom: .15em; }
h3 { font-family: 'DejaVu Sans'; font-size: 11.5pt; margin: 1.1em 0 .3em; page-break-after: avoid; }
h4 { font-family: 'DejaVu Sans'; font-size: 10.5pt; margin: .9em 0 .2em; }
p { margin: .45em 0; text-align: justify; hyphens: auto; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.6pt; }
pre { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.2pt; background: #f6f6f6;
      border: 1px solid #e0e0e0; padding: .55em .7em; white-space: pre-wrap; page-break-inside: avoid;
      line-height: 1.3; }
.titlepage { margin: 3cm 0 1.5cm; }
.titlepage .author, .titlepage .date { font-family: 'DejaVu Sans'; color: #555; margin: .2em 0; }
.titlepage h1 br + * { display: block; }
nav.toc { page-break-after: always; }
nav.toc ul { list-style: none; padding: 0; }
nav.toc li.l1 { font-family: 'DejaVu Sans'; font-weight: bold; margin-top: .45em; }
nav.toc li.l2 { margin-left: 1.6em; }
nav.toc a { color: #1f1f1f; text-decoration: none; }
nav.toc a::after { content: leader('.') target-counter(attr(href), page); }
a { color: #1b4f91; text-decoration: none; }
figure { margin: 1em 0; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; }
figcaption { font-size: 9pt; text-align: left; margin-top: .3em; color: #333; }
.table { margin: 1em 0; page-break-inside: avoid; }
.table .caption { font-size: 9pt; margin-bottom: .3em; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; }
th { text-align: left; border-top: 1.2px solid #1f1f1f; border-bottom: .8px solid #1f1f1f; padding: .25em .4em; }
td { border-bottom: .5px solid #e3e3e3; padding: .25em .4em; vertical-align: top; }
tr:last-child td { border-bottom: 1.2px solid #1f1f1f; }
ul, ol { margin: .3em 0 .3em 0; padding-left: 1.5em; }
li { margin: .15em 0; }
dl { margin: .3em 0; }
dt { font-weight: bold; margin-top: .35em; }
dd { margin-left: 1.5em; }
.note { border-left: 3px solid #257de0; background: #f3f7fd; padding: .3em .8em; margin: .8em 0; }
"""


def main():
    with open(TEX, encoding="utf-8") as f:
        tex = f.read()
    title, body = convert(tex)
    page = (f"<!DOCTYPE html>\n<html><head><meta charset='utf-8'><title>XRR macros: user manual</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")
    if "--html" in sys.argv:
        with open(os.path.join(HERE, "xrr_manual.html"), "w", encoding="utf-8") as f:
            f.write(page)
    from weasyprint import HTML
    pdf_path = os.path.join(HERE, "xrr_manual.pdf")
    HTML(string=page, base_url=HERE).write_pdf(pdf_path)
    print("written", pdf_path)


if __name__ == "__main__":
    main()
