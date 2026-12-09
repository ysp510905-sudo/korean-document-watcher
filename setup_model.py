"""Prepare the model selected in settings.json for the local Ollama service."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def configured_model() -> str:
    settings_file = Path(__file__).with_name("settings.json")
    settings = json.loads(settings_file.read_text(encoding="utf-8-sig"))
    if not isinstance(settings, dict):
        raise ValueError("settings.json 파일은 JSON 객체여야 합니다.")
    model = settings.get("model", "qwen3:8b")
    if not isinstance(model, str) or not model or model.startswith("-") or any(ch.isspace() for ch in model):
        raise ValueError("settings.json의 model에 올바른 Ollama 모델 이름을 입력하세요.")
    if model.lower().endswith((":cloud", "-cloud")):
        raise ValueError("이 프로그램에는 PC에서 실행되는 로컬 모델이 필요합니다.")
    return model


def prepare() -> int:
    model = configured_model()
    cli = shutil.which("ollama")
    if not cli and os.environ.get("LOCALAPPDATA"):
        default_exe = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / "ollama.exe"
        if default_exe.is_file():
            cli = str(default_exe)
    if not cli:
        print("Ollama를 설치하고 시작 메뉴에서 한 번 실행한 후 setup.cmd를 다시 여세요.")
        print("https://ollama.com/download/windows")
        return 1

    env = {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"}
    if subprocess.run([cli, "list"], env=env, stdout=subprocess.DEVNULL).returncode:
        print("시작 메뉴에서 Ollama를 실행한 후 setup.cmd를 다시 여세요.")
        return 1
    exists = subprocess.run(
        [cli, "show", model], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    if exists.returncode == 0:
        print(f"이미 설치한 모델을 사용합니다. {model}")
        return 0

    print(f"로컬 모델을 내려받습니다. {model}", flush=True)
    return subprocess.run([cli, "pull", model], env=env).returncode


if __name__ == "__main__":
    try:
        sys.exit(prepare())
    except (OSError, ValueError) as error:
        sys.exit(f"설정 오류 — {error}")
    except KeyboardInterrupt:
        sys.exit("설치를 중단했습니다.")
