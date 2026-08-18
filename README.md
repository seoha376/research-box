# Research Box

개인용 AI Research Inbox / Knowledge Collector V1입니다.

목표는 멋진 에이전트 프레임워크가 아니라, URL과 조사 주제를 빠르게 Markdown 지식 저장소에 쌓는 작은 자동화입니다.

## 실행

Windows에서는 저장소 루트에서 다음처럼 실행합니다.

```bat
.\research-box.cmd save https://example.com/article
.\research-box.cmd research "AI agent evaluation 방법론"
```

Python이 PATH에 잡혀 있다면 직접 실행해도 됩니다.

```bash
python -m research_box save https://example.com/article
python -m research_box research "AI agent evaluation 방법론"
```

## 저장 위치

기본 저장소는 `knowledge/`입니다.

```text
knowledge/
  saved/
  research/
```

각 노트는 Markdown 파일이며, 검색과 정리를 위해 YAML front matter를 포함합니다.

## V1 범위

- `save <URL>`: URL 본문을 읽고 제목, 요약, 핵심 포인트, 키워드, 볼 가치, 원문 일부를 저장합니다.
- `research "<topic>"`: 무료 검색 페이지에서 결과를 찾고, 읽을 수 있는 상위 자료를 종합해 research note를 저장합니다.
- 비용: 기본 0원입니다.
- 제외: Vector DB, RAG, Multi-Agent, n8n 자동화, Web UI, Docker 배포.

## 개발 메모

현재 구현은 Python 표준 라이브러리만 사용합니다. 본문 추출과 요약은 V1용 휴리스틱이라 사이트에 따라 품질 차이가 있습니다.

나중에 실제 사용 중 가장 큰 불편이 확인되면 그때 다음 기능을 고릅니다.

- 자료가 많아 찾기 어렵다: full-text search 또는 embedding
- 검색 결과가 얕다: query expansion/search loop
- 나쁜 자료를 고른다: source quality scoring
- 매번 실행이 귀찮다: n8n 또는 scheduler
