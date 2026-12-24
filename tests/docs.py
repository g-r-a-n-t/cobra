"""Compile Cobra snippets, check example results and follow local Markdown links."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from differential import ROOT, invoke

PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


def prose(page):
    return re.sub(r"```.*?```", "", page.read_text(), flags=re.S)


def headings(page):
    for title in re.findall(r"^#+ (.+)$", prose(page), re.M):
        yield re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")


def check_links():
    count = 0
    for page in PAGES:
        for url in re.findall(r'(?:\]\(|src(?:set)?=")([^")]+)', prose(page)):
            if url.startswith(("https://", "http://")):
                continue
            name, _, section = url.partition("#")
            dest = page.parent / name if name else page
            assert dest.is_file(), (page, url)
            assert not section or section in headings(dest), (page, url)
            count += 1
    return count


def snippets():
    for page in PAGES:
        text = page.read_text()
        for match in re.finditer(r"^```python\n(.*?)^```", text, re.M | re.S):
            line = text.count("\n", 0, match.start()) + 1
            expected = re.search(r"^# => (.+)$", match[1], re.M)
            yield f"{page.name}:{line}", match[1], expected[1] if expected else None


def main():
    examples = sorted((ROOT / "examples").glob("*.cobra"))
    index = (ROOT / "docs/examples.md").read_text()
    readme = (ROOT / "README.md").read_text()
    for name in ("vault_to_weth", "eth_drawdown"):
        sample = ROOT / "examples" / (name + ".cobra")
        assert sample.read_text() in readme, f"Update README and {sample} together"

    links = check_links()
    blocks = checked = 0
    with TemporaryDirectory() as tmp:
        for path in examples:
            assert f"../examples/{path.name})" in index, f"Missing from example index: {path}"
            invoke("compile", path, Path(tmp) / (path.stem + ".cob"))

        for where, source, expected in snippets():
            image = Path(tmp) / f"block-{blocks}.cob"
            try:
                invoke("compile", "-", image, stdin=source)
                blocks += 1
                if expected is not None:
                    for output in (invoke("-", stdin=source), invoke("run", image)):
                        assert output.stdout == expected + "\n", (expected, output.stdout)
                    checked += 1
            except AssertionError as err:
                raise AssertionError(f"{where}: {err}") from err

    print(f"Checked {links} local links, {len(examples)} example files and {blocks} Cobra blocks")
    print(f"{checked} documented results match native source and replay")


if __name__ == "__main__":
    main()
