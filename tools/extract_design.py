"""Giải nén file design 'Cozy Detective Tabletop.html' (bản đóng gói) ra HTML đọc được.

Dùng:  python tools/extract_design.py "docs/Cozy Detective Tabletop.html" build/design
Kết quả: build/design/boardN.html (template từng board, đã bỏ @font-face), mỗi board là một trạng thái màn hình.
Board dùng <dc-import scenario=...> thì nội dung thật nằm ở board đầu tiên (có script mock state).
"""
import base64
import gzip
import json
import re
import sys
from pathlib import Path


def main(src: str, out: str) -> None:
    html = Path(src).read_text(encoding="utf-8")

    def block(text: str, kind: str) -> str:
        return re.search(rf'<script type="__bundler/{kind}">(.*?)</script>', text, re.S).group(1)

    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, entry in enumerate(json.loads(block(html, "manifest")).values()):
        raw = base64.b64decode(entry["data"])
        page = (gzip.decompress(raw) if entry.get("compressed") else raw).decode("utf-8")
        tpl = json.loads(block(page, "template"))
        tpl = re.sub(r"data:[^\"')\s]{200,}", "DATA", tpl)
        tpl = re.sub(r"/\* [a-z\-]+ \*/\s*@font-face \{.*?\}\s*", "", tpl, flags=re.S)
        (out_dir / f"board{i}.html").write_text(tpl, encoding="utf-8")
        print(f"board{i}.html  {len(tpl)} ký tự")


if __name__ == "__main__":
    main(*sys.argv[1:3])
