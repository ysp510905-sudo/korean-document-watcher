# Windows 문서 번역 및 요약

폴더에 외국어 PDF나 Word 문서를 넣으면 **같은 형식의 한국어 번역본**을 만듭니다. 번역본 맨 앞에 한국어 요약을 넣고, 이어지는 본문에는 원래 구조를 살려 번역문을 배치합니다. 번역과 요약은 Ollama 로컬 모델로 처리합니다.

## 기존 프로그램을 업데이트하는 경우

1. `start.cmd`에서 `Ctrl+C`를 눌러 감시를 멈춥니다.
2. 다운로드 페이지에서 `app.py`, `documents.py`, `translation.py`, `requirements.txt`, `README.md`를 새로 받아 기존 프로그램 폴더에 교체합니다. 새 파일 `pdf_layout.py`, `word_layout.py`도 같은 폴더에 넣습니다. 직접 지정한 폴더 경로는 기존 `settings.json`을 사용하면 됩니다.
3. `setup.cmd`로 추가 패키지를 설치한 뒤 `start.cmd`를 다시 실행합니다. 기존 PDF·DOCX가 감시 폴더에 있으면 새 형식의 결과를 생성합니다.

## 처음 설치하는 경우

1. 다운로드 페이지에서 파일 11개를 각각 받아 Windows PC의 같은 폴더에 저장합니다.
2. **Python 3.10 이상**을 설치합니다. 설치 화면에서 `Add python.exe to PATH` 옵션이 보이면 선택합니다. [Windows용 Python](https://www.python.org/downloads/windows/)
3. **Ollama**를 설치하고 시작 메뉴에서 실행합니다. [Windows용 Ollama](https://ollama.com/download/windows)
4. `setup.cmd`를 실행합니다. 필요한 패키지와 모델을 받으므로 인터넷 연결과 수 GB의 여유 공간이 필요합니다. `Setup complete`가 표시되면 설치가 끝난 것입니다.

## 사용 방법

1. `start.cmd`를 실행하면 기본으로 `inbox`와 `results` 폴더가 생성됩니다.
2. 번역할 파일을 `inbox`에 넣습니다. 첫 실행 전에 넣어 둔 파일도 처리합니다.
3. 콘솔에 `저장 완료`가 표시되면 `results` 폴더를 여세요.

| 감시 폴더에 넣은 파일 | 결과 폴더에 저장되는 파일 |
| --- | --- |
| `논문.pdf` | `논문_한국어.pdf` |
| `보고서.docx` | `보고서_한국어.docx` |
| `메모.txt` | `메모.txt.한국어.txt` |

감시 창을 열어 둔 동안 자동으로 처리합니다. 종료는 `Ctrl+C`를 누르면 됩니다. Windows 로그인 때 자동으로 실행하려면 `Win+R`에서 `shell:startup`을 열고 그 폴더에 `start.cmd`의 **바로가기**를 넣습니다. Ollama도 실행 중이어야 합니다.

## 기존 폴더를 감시하는 방법

`settings.json`을 메모장에서 열어 아래처럼 편집하고 감시를 다시 시작합니다. 상대 경로는 `settings.json`의 폴더를 기준으로 해석합니다.

```json
{
  "input_folder": "C:/Users/내계정/Documents/외국어문서",
  "output_folder": "C:/Users/내계정/Documents/한국어결과",
  "model": "qwen3:8b"
}
```

감시 폴더 바로 아래의 파일을 살핍니다. 복사가 끝나도록 파일 크기와 수정 시각이 잠시 안정될 때까지 기다립니다. 원본이 바뀌거나 완성된 결과를 지우면 결과를 다시 만듭니다.

## 문서 형식별 동작

- **Word(.docx)**는 문단 서식, 표, 그림을 유지하면서 편집 가능한 글자를 번역합니다. 번역문 길이와 요약 페이지 때문에 줄바꿈 및 페이지 번호가 달라질 수 있습니다. 그림 속 글자나 수식 등의 개체는 그대로 표시됩니다.
- **PDF**는 선택 가능한 텍스트를 번역하고 표 선과 그림에 손대지 않습니다. 번역문이 원래 공간에 들어가기 어려운 부분은 원본 페이지 표시와 함께 번역본 끝에 보충 페이지로 넣습니다. 세로쓰기 또는 OCR로 텍스트 층을 추가한 전면 스캔에도 보충 페이지를 사용합니다. 글자를 선택할 수 없는 스캔은 OCR부터 적용해야 합니다.
- 열기 비밀번호가 필요하거나 텍스트 추출이 제한된 PDF는 원본 제공자에게 처리 가능한 사본을 요청하세요.
- **TXT와 MD**는 UTF-8, BOM이 붙은 UTF-16, CP949를 읽고 요약과 번역을 UTF-8 텍스트로 저장합니다.

## 문제 해결

- Ollama 연결 오류가 나면 시작 메뉴에서 Ollama를 여세요. 감시 프로그램은 일시적인 연결 오류를 재시도합니다.
- 메모리가 부족하거나 번역 속도가 느리면 `settings.json`의 `model`을 `qwen3:4b`로 바꾸고 `setup.cmd`, `start.cmd`를 차례로 실행합니다.
- 프로그램 폴더를 옮긴 뒤 가상 환경 오류가 나면 기존 `.venv`의 이름을 바꾸고 `setup.cmd`를 다시 실행합니다.

PDF 재배치에는 PyMuPDF를 사용합니다. 프로그램을 재배포할 때는 적용되는 PyMuPDF 라이선스 조건을 확인하세요. [PyMuPDF 라이선스](https://pymupdf.readthedocs.io/en/latest/about.html#license)
