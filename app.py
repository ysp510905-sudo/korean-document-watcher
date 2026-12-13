"""Watch a folder and write one Korean result per source document."""

import argparse
import json
import os
import shutil
import stat
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from documents import DocumentError, SUPPORTED_EXTENSIONS, extract_text
from translation import DEFAULT_MODEL, TranslationError, process_document


RESULT_SUFFIX = ".한국어.txt"
LAYOUT_EXTENSIONS = {".pdf", ".docx"}
POLL_SECONDS = 2
QUIET_SECONDS = 4
RETRY_SECONDS = 15


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def read_settings(config):
    data = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("설정 파일은 JSON 객체여야 합니다.")
    values = []
    for key, default in (("input_folder", "inbox"), ("output_folder", "results"), ("model", DEFAULT_MODEL)):
        value = data.get(key, default)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key}에 값을 입력하세요.")
        values.append(value.strip())
    input_name, output_name, model = values
    inbox = (config.parent / Path(input_name).expanduser()).resolve()
    results = (config.parent / Path(output_name).expanduser()).resolve()
    if inbox == results:
        raise ValueError("감시 폴더와 결과 폴더에는 서로 다른 경로를 입력하세요.")
    return inbox, results, model


@contextmanager
def watch_lock(results):
    # Operating system releases this lock even if the console is closed.
    with (results / ".watcher.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("이 결과 폴더를 사용하는 감시 프로그램이 이미 실행 중입니다.") from error
        yield


def atomic_write(path, content, encoding="utf-8"):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding=encoding, dir=path.parent, suffix=".tmp", delete=False
    ) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def read_state(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (ValueError, UnicodeError):
        log("처리 기록을 읽을 수 없어 문서를 다시 확인합니다.")
        return {}
    return data if isinstance(data, dict) else {}


def fingerprint(path):
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        return None
    return [info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino]


def result_name(path):
    if path.suffix.lower() in LAYOUT_EXTENSIONS:
        return f"{path.stem}_한국어{path.suffix}"
    return path.name + RESULT_SUFFIX


def translate_snapshot(snapshot, target, name, model):
    suffix = snapshot.suffix.lower()
    if suffix == ".pdf":
        from pdf_layout import translate_pdf

        translate_pdf(snapshot, target, model, log)
    elif suffix == ".docx":
        from word_layout import translate_docx

        translate_docx(snapshot, target, model, log)
    else:
        translation, summary = process_document(extract_text(snapshot), model, log)
        content = f"원본 파일  {name}\n\n한국어 요약\n==========\n{summary}\n\n전체 한국어 번역\n================\n{translation}\n"
        target.write_text(content, encoding="utf-8-sig")


def run_watcher(inbox, results, model):
    state_path = results / ".watcher-state.json"
    completed = read_state(state_path)
    observed = {}
    rejected = {}
    retry_at = 0
    log(f"감시 폴더  {inbox}")
    log(f"결과 폴더  {results}")
    log(f"모델  {model}  |  종료 Ctrl+C")
    while True:
        try:
            paths = sorted(inbox.iterdir())
        except OSError as error:
            log(f"감시 폴더를 읽을 수 없습니다. {error}")
            time.sleep(POLL_SECONDS)
            continue
        present = set()
        for path in paths:
            name = path.name
            if (path.suffix.lower() not in SUPPORTED_EXTENSIONS
                    or name.startswith((".", "~$")) or name.lower().endswith(RESULT_SUFFIX)):
                continue
            try:
                stamp = fingerprint(path)
                if stamp is None:
                    continue
                present.add(name)
                now = time.monotonic()
                previous, since = observed.get(name, (None, now))
                if previous != stamp:
                    observed[name] = stamp, now
                    continue
                target = results / result_name(path)
                record = [stamp, model, str(path)]
                if completed.get(name) == record and target.is_file():
                    continue
                if rejected.get(name) == stamp or now - since < QUIET_SECONDS or now < retry_at:
                    continue
                log(f"처리 시작  {name}")
                with tempfile.TemporaryDirectory(prefix=".korean-doc-", dir=results) as directory:
                    snapshot = Path(directory) / ("source" + path.suffix)
                    candidate = Path(directory) / ("translated" + target.suffix)
                    shutil.copyfile(path, snapshot)
                    if fingerprint(path) != stamp:
                        continue
                    try:
                        translate_snapshot(snapshot, candidate, name, model)
                    except DocumentError as error:
                        if fingerprint(path) == stamp:
                            rejected[name] = stamp
                            log(f"문서 확인 필요  {name}  |  {error}")
                        continue
                    if fingerprint(path) != stamp:
                        log(f"원본이 변경되어 다시 처리합니다. {name}")
                        continue
                    candidate.replace(target)
                updated = {**completed, name: record}
                atomic_write(state_path, json.dumps(updated, ensure_ascii=False, indent=2))
                completed = updated
                log(f"저장 완료  {target.name}")
            except TranslationError as error:
                retry_at = time.monotonic() + RETRY_SECONDS
                log(f"{name}  |  {error}  {RETRY_SECONDS}초 후 다시 시도합니다.")
            except FileNotFoundError:
                continue
            except OSError as error:
                # A document or result opened with an exclusive lock can be released later.
                observed.pop(name, None)
                log(f"파일을 처리할 수 없어 다시 시도합니다. {name}  |  {error}")
        observed = {name: value for name, value in observed.items() if name in present}
        rejected = {name: value for name, value in rejected.items() if name in present}
        time.sleep(POLL_SECONDS)


def main():
    parser = argparse.ArgumentParser(description="폴더의 외국어 문서를 한국어로 번역하고 요약합니다.")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("settings.json"))
    args = parser.parse_args()
    try:
        inbox, results, model = read_settings(args.config.resolve())
        inbox.mkdir(parents=True, exist_ok=True)
        results.mkdir(parents=True, exist_ok=True)
        with watch_lock(results):
            run_watcher(inbox, results, model)
    except KeyboardInterrupt:
        log("폴더 감시를 종료했습니다.")
    except ImportError as error:
        log(f"실행에 필요한 패키지가 없습니다. setup.cmd를 다시 실행해 주세요. {error}")
        return 1
    except (OSError, ValueError, UnicodeError) as error:
        log(f"실행 오류  {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
