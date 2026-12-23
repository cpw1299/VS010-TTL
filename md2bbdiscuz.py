# -*- coding: utf-8 -*-
"""把恩山论坛发布 Markdown 转成 Discuz X3.5 BBCode。
输出：标题文件 + 正文 BBCode 文件，供发帖框手动粘贴。
"""
import re, os, io

SRC = r"D:\DevelopWorkspace\DoubaoWork\VS010-TTL\VS010-恩山论坛发布帖.md"
OUT_DIR = r"D:\DevelopWorkspace\DoubaoWork\VS010-TTL"

def inline(text: str) -> str:
    # 链接 [文字](url)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"[url=\2]\1[/url]", text)
    # 粗体
    text = re.sub(r"\*\*([^*]+)\*\*", r"[b]\1[/b]", text)
    # 行内代码：去反引号，保留文字
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text

def split_table_row(line: str):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]

def main():
    with io.open(SRC, encoding="utf-8") as f:
        raw = f.read().splitlines()

    title = ""
    body = []

    def sep():
        if body and body[-1] != "":
            body.append("")

    i = 0
    n = len(raw)
    while i < n:
        line = raw[i]
        stripped = line.strip()

        # 标题（第一行 #）
        if stripped.startswith("# ") and not title:
            title = stripped[2:].strip()
            i += 1
            continue

        # 代码块围栏
        if stripped.startswith("```"):
            i += 1
            code = []
            while i < n and not raw[i].strip().startswith("```"):
                code.append(raw[i])
                i += 1
            i += 1
            sep()
            body.append("[code]")
            body.extend(code)
            body.append("[/code]")
            continue

        # 引用块（连续 > 行合并）
        if stripped.startswith(">"):
            quotes = []
            while i < n and raw[i].strip().startswith(">"):
                q = raw[i].strip()[1:].strip()
                if q:
                    quotes.append(inline(q))
                i += 1
            sep()
            body.append("[quote]")
            body.extend(quotes)
            body.append("[/quote]")
            continue

        # 表格
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|?$", raw[i+1].strip()):
            rows = [split_table_row(line)]
            i += 2
            while i < n and raw[i].strip().startswith("|"):
                rows.append(split_table_row(raw[i]))
                i += 1
            sep()
            body.append("[table]")
            for r in rows:
                cells = "".join(f"[td]{inline(c)}[/td]" for c in r)
                body.append(f"[tr]{cells}[/tr]")
            body.append("[/table]")
            continue

        # 无序列表
        if re.match(r"^[-*] ", stripped):
            sep()
            body.append("[list]")
            while i < n and re.match(r"^[-*] ", raw[i].strip()):
                item = re.sub(r"^[-*] ", "", raw[i].strip())
                body.append(f"[*]{inline(item)}")
                i += 1
            body.append("[/list]")
            continue

        # 有序列表
        if re.match(r"^\d+\. ", stripped):
            sep()
            body.append("[list=1]")
            while i < n and re.match(r"^\d+\. ", raw[i].strip()):
                item = re.sub(r"^\d+\. ", "", raw[i].strip())
                body.append(f"[*]{inline(item)}")
                i += 1
            body.append("[/list]")
            continue

        # 二级 / 三级标题
        m = re.match(r"^(#{2,3})\s+(.*)$", stripped)
        if m:
            sep()
            body.append(f"[size=4][b]{inline(m.group(2).strip())}[/b][/size]")
            i += 1
            continue

        # 分隔线
        if stripped == "---":
            i += 1
            continue

        # 普通段落（空行跳过）
        if stripped == "":
            i += 1
            continue

        sep()
        body.append(inline(stripped))
        i += 1

    out_title = os.path.join(OUT_DIR, "VS010-恩山发帖-标题.txt")
    out_body = os.path.join(OUT_DIR, "VS010-恩山发帖-正文BBCode.txt")
    io.open(out_title, "w", encoding="utf-8").write(title)
    io.open(out_body, "w", encoding="utf-8").write("\n".join(body).strip() + "\n")

    print("TITLE:", title)
    print("BODY LINES:", len(body))
    print("OUT:", out_title)
    print("OUT:", out_body)

if __name__ == "__main__":
    main()
