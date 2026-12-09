# Windows 문서 번역 및 요약

Windows에서 폴더를 감시하다가 외국어 문서가 들어오면 **한국어 요약과 전체 한국어 번역**을 한 개의 텍스트 파일로 저장합니다. Ollama의 로컬 모델을 사용하므로 설치를 마치면 인터넷 연결 없이 문서를 처리할 수 있습니다.

## 처음 한 번만 설치

1. 다운로드 페이지에서 파일 9개를 각각 받아 한 폴더에 저장합니다. 예를 들어 문서 폴더 아래에 `korean-document-watcher` 폴더를 만듭니다. 다운로드한 파일 이름을 그대로 사용합니다.
2. **Python 3.10 이상**을 설치합니다. 설치 화면에서 `Add python.exe to PATH` 옵션이 보이면 선택합니다. [Windows용 Python](https://www.python.org/downloads/windows/)
3. **Ollama**를 설치하고 시작 메뉴에서 실행합니다. [Windows용 Ollama](https://ollama.com/download/windows)
4. 다운로드한 파일을 모아 둔 폴더에서 `setup.cmd`를 더블클릭합니다. 이 단계에서 Python 패키지와 모델을 내려받으므로 인터넷 연결과 수 GB의 저장 공간이 필요합니다. `Setup complete`가 표시되면 설치가 끝난 것입니다.

## 문서 넣기

1. `start.cmd`를 더블클릭합니다. 처음 실행하면 `inbox`와 `results` 폴더가 만들어집니다.
2. 번역할 파일을 `inbox`에 넣습니다. 이미 들어 있던 지원 형식의 문서도 처리합니다.
3. 콘솔에 `저장 완료`가 표시되면 `results`에서 결과를 엽니다. 예를 들어 `report.pdf`의 결과는 `report.pdf.한국어.txt`입니다.

감시 창을 열어 둔 동안 자동으로 처리합니다. 감시를 끝내려면 창에서 `Ctrl+C`를 누릅니다. Windows 로그인 때 자동으로 실행하려면 `Win+R`에서 `shell:startup`을 열고 그 폴더에 `start.cmd`의 **바로가기**를 넣습니다. Ollama도 실행 중이어야 합니다.

## 기존 폴더를 감시하는 방법

`settings.json`을 메모장에서 열고 `input_folder`와 `output_folder`를 바꾼 다음 감시 프로그램을 다시 시작합니다. JSON에서 Windows 경로에 슬래시(`/`)를 쓰면 백슬래시를 두 번 입력할 필요가 없습니다. 상대 경로는 `settings.json`이 들어 있는 폴더를 기준으로 해석합니다.

```json
{
  "input_folder": "C:/Users/내계정/Documents/외국어문서",
  "output_folder": "C:/Users/내계정/Documents/한국어결과",
  "model": "qwen3:8b"
}
```

감시 폴더 바로 아래의 파일을 살핍니다. 복사가 끝나도록 파일 크기와 수정 시각이 잠시 안정될 때까지 기다립니다. 원본이 바뀌면 같은 이름의 결과를 다시 저장합니다. 완성된 기존 결과의 처리 기록은 `results/.watcher-state.json`에 저장합니다. 결과 파일을 지우면 감시 중에 다시 생성합니다.

## 지원 형식과 문제 해결

- **TXT, MD**는 UTF-8, UTF-16(BOM 포함), CP949를 읽습니다. 인코딩 오류가 나면 메모장에서 UTF-8로 다시 저장합니다.
- **DOCX**는 본문과 표의 텍스트를 읽습니다. **PDF**는 선택 가능한 텍스트를 읽습니다. 스캔한 PDF는 OCR로 텍스트를 추가한 뒤 넣습니다. 암호가 걸린 파일은 잠금이 해제된 사본을 사용합니다.
- 결과는 UTF-8 텍스트입니다. 원본 서식, 이미지 속 글자, DOCX 머리글과 바닥글은 결과에 포함되지 않습니다. 두 단 이상의 PDF나 복잡한 표는 추출 순서가 달라질 수 있습니다.
- 메모리가 부족하거나 번역이 너무 느리면 `settings.json`의 `model`을 `qwen3:4b`로 바꾼 뒤 `setup.cmd`와 `start.cmd`를 차례로 실행합니다.
- Ollama 접속 오류가 나면 시작 메뉴에서 Ollama를 엽니다. 감시 프로그램은 일시적인 연결 오류를 자동으로 재시도합니다.
- `setup.cmd`는 다운로드한 파일을 모아 둔 폴더에서 실행합니다. 프로그램 폴더를 옮긴 뒤 가상 환경 오류가 나면 기존 `.venv` 폴더 이름을 바꾸고 `setup.cmd`를 다시 실행합니다.
