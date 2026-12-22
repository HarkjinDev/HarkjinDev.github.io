"""Fail the sync before committing incomplete or inconsistent study data."""
import json
from collections import Counter
from gen_mem import mnemonics_in
from pathlib import Path

from bs4 import BeautifulSoup
from gen_topics import DOMAINS, TOPIC_TAGS, is_topic_heading, random_eligible


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def topic_mnemonics(body):
    """Independently read split pages, including text split across inline tags."""
    for el in body.select("pre, code, script, style, [data-tex], .math-inline, .math-block, .katex, math"):
        if el.parent:
            el.replace_with("\0")
    for el in body.select("li, p, td, th, br, div, hr, summary, blockquote, figcaption, h1, h2, h3, h4"):
        el.insert_before("\0")
        el.insert_after("\0")
    return {m for run in body.get_text().split("\0") for m in mnemonics_in(run)}


def check_cards(expected, cards):
    actual = Counter((c["fname"], c["domain"], c["topic"], c["mnemonic"]) for c in cards)
    missing = expected - actual.keys()
    extra = actual.keys() - expected
    duplicates = [key for key, count in actual.items() if count > 1]
    require(cards and not (missing or extra or duplicates),
            f"두음 검증 실패: 누락 {sorted(missing)}, 오등록 {sorted(extra)}, 중복 {duplicates}")


def validate(root=Path("subnote")):
    data = json.loads((root / "topics.json").read_text(encoding="utf-8"))
    expected = {key for key, _, _ in DOMAINS}
    require(set(data) == expected, "도메인 목록 불일치")
    expected_cards = set()
    total = eligible = 0
    for key, info in data.items():
        folder = root / "topics" / key
        rows = info["topics"]
        source = BeautifulSoup((root / f"{key}.html").read_text(encoding="utf-8"), "html.parser")
        names = [h.get_text(strip=True) for h in source.find_all(TOPIC_TAGS) if is_topic_heading(h)]
        require(rows and names == [t["name"] for t in rows], f"{key}: 원본 제목 불일치")
        require((folder / "style.css").stat().st_size, f"{key}: CSS 누락")
        ids = [t["id"] for t in rows]
        require(len(ids) == len(set(ids)) and set(ids) == {f.stem for f in folder.glob("*.html")},
                f"{key}: 토픽 파일 누락, 중복 또는 잔여 파일")
        count = 0
        for row in rows:
            path = folder / (row["id"] + ".html")
            body = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser").body
            heading = body and body.find(TOPIC_TAGS)
            require(heading and heading.get_text(strip=True) == row["name"], f"{path}: 제목 불일치")
            allowed = random_eligible(row["name"], str(body))
            require(row.get("random", True) is allowed, f"{path}: 랜덤 설정 불일치")
            count += allowed
            for mnemonic in topic_mnemonics(body):
                expected_cards.add((key, info["label"], row["name"], mnemonic))
        require(count, f"{key}: 출제 가능한 토픽 없음")
        total += len(rows)
        eligible += count
    cards = json.loads((root / "mnemonics.json").read_text(encoding="utf-8"))
    check_cards(expected_cards, cards)
    mem = BeautifulSoup((root / "mem.html").read_text(encoding="utf-8"), "html.parser")
    listed = [(row.select_one(".view-btn")["data-fname"], row.select_one(".col-topic").get_text(),
               row.select_one(".mnemonic").get_text()) for row in mem.select("tr:has(.view-btn)")]
    require(Counter(listed) == Counter((c["fname"], c["topic"], c["mnemonic"]) for c in cards),
            "두음 목록과 퀴즈 데이터 불일치")
    print(f"검증 완료: {len(data)}개 도메인, {total}개 토픽, 랜덤 {eligible}개, 두음 {len(cards)}개")


if __name__ == "__main__":
    validate()
