"""Fail the sync before committing incomplete or inconsistent study data."""
import json
from pathlib import Path

from bs4 import BeautifulSoup
from gen_topics import DOMAINS, TOPIC_TAGS, is_topic_heading, random_eligible


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def validate(root=Path("subnote")):
    data = json.loads((root / "topics.json").read_text(encoding="utf-8"))
    expected = {key for key, _, _ in DOMAINS}
    require(set(data) == expected, "도메인 목록 불일치")
    titles = set()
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
            titles.add((key, row["name"]))
        require(count, f"{key}: 출제 가능한 토픽 없음")
        total += len(rows)
        eligible += count
    cards = json.loads((root / "mnemonics.json").read_text(encoding="utf-8"))
    require(cards, "두음 데이터 누락")
    for item in cards:
        require(item["mnemonic"].strip() and (item["fname"], item["topic"]) in titles,
                f"두음 연결 오류: {item['fname']} / {item['topic']}")
    print(f"검증 완료: {len(data)}개 도메인, {total}개 토픽, 랜덤 {eligible}개, 두음 {len(cards)}개")


if __name__ == "__main__":
    validate()
