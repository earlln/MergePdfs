# MergePdfs

**MergePdfs ver1.0.0 by Earlln.com**

폴더를 선택하고 파일명 패턴(예: `*_table`)을 입력하면, 조건에 맞는 PDF 파일들을
한 개의 PDF로 합쳐 주는 윈도우용 프로그램입니다.

## 기능

- **폴더 선택** – 탐색기에서 PDF가 들어 있는 폴더를 고릅니다.
- **파일명 패턴** – `*_table` 처럼 입력합니다. 확장자 `.pdf` 는 생략해도 되고 붙여도 됩니다.
  - 와일드카드(`*`, `?`)가 있으면 그대로 패턴 검색 – `*_table` → `report_table.pdf`, `2024_table.pdf`
  - 와일드카드가 없으면 '포함' 검색 – `table` → `my_table_v2.pdf`
  - 비워 두면 폴더 안의 모든 PDF
  - 대소문자는 구분하지 않습니다.
- **하위 폴더까지 검색 (recursive)** – 체크하면 하위 폴더의 PDF까지 모두 찾습니다.
- **미리 보기** – 합쳐질 파일 목록과 순서를 목록에서 먼저 확인할 수 있습니다.
  (순서는 자연 정렬: `p1 < p2 < p10`)
- **합치기** – 목록의 순서대로 이어 붙여 하나의 PDF로 저장합니다.
  저장 파일은 기본적으로 선택한 폴더에 `<패턴>_merged.pdf` 로 만들어지며, 원하는 이름으로 바꿀 수 있습니다.
  결과 파일 자신은 검색 결과에서 자동으로 제외됩니다.
- 암호가 걸렸거나 손상되어 열 수 없는 PDF는 건너뛰고, 마지막에 어떤 파일이 빠졌는지 알려 줍니다.

## 실행 파일 (Windows)

[Releases](https://github.com/earlln/MergePdfs/releases) 페이지에서 `MergePdfs.exe` 를 내려받아
바로 실행하면 됩니다. 파이썬 설치가 필요 없는 단일 실행 파일입니다.

## 소스에서 실행하기

```bash
pip install -r requirements.txt
python MergePdfs.py
```

## 개발

```bash
pip install -r requirements-dev.txt
pytest                      # 검색/병합 로직 테스트
pyinstaller --onefile --windowed --name MergePdfs MergePdfs.py   # exe 빌드
```

- `mergepdfs/core.py` – 파일 검색·병합 로직 (GUI 없이 단독 사용 가능)
- `mergepdfs/app.py` – tkinter GUI
- `MergePdfs.py` – 실행 진입점

## 라이선스

MIT
