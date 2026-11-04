"""Build the app and skill blocks sent with /app/registration/link."""

from pathlib import Path

from .constants import APP_CODE, APP_NAME, APP_VERSION
from .paths import get_resources_dir

SKILL_TITLE = APP_NAME
SKILL_DESCRIPTION = (
    "Screenshots, windows, notifications, speech, files and system "
    "information on this computer"
)
SKILL_STARTERS = [
    "Take a screenshot",
    "List open windows",
    "Show a notification",
    "Read this text aloud",
    "Show system information",
]
SKILL_LANGUAGE = "EN"

SKILL_BODY_FILENAME = "app-desktop.md"
MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000
MAX_BODY_LENGTH = 32768
MAX_STARTERS = 5
MAX_STARTER_LENGTH = 150


class SkillLoadError(Exception):
    """The bundled skill declaration is missing or invalid."""


def get_skill_body_path() -> Path:
    return get_resources_dir() / "skills" / SKILL_BODY_FILENAME


def build_app_block() -> dict:
    return {"code": APP_CODE, "title": APP_NAME, "version": APP_VERSION}


def build_skill_block() -> dict:
    body = _load_body(get_skill_body_path())
    _validate_skill(
        SKILL_TITLE, SKILL_DESCRIPTION, body, SKILL_STARTERS, SKILL_LANGUAGE
    )
    return {
        "title": SKILL_TITLE,
        "description": SKILL_DESCRIPTION,
        "body": body,
        "starters": list(SKILL_STARTERS),
        "language": SKILL_LANGUAGE,
    }


def _load_body(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SkillLoadError(f"Cannot read skill body at {path}: {exc}") from exc


def _validate_skill(title, description, body, starters, language) -> None:
    if not (1 <= len(title) <= MAX_TITLE_LENGTH):
        raise SkillLoadError(
            f"skill title must be 1..{MAX_TITLE_LENGTH} characters"
        )
    if not (1 <= len(description) <= MAX_DESCRIPTION_LENGTH):
        raise SkillLoadError(
            f"skill description must be 1..{MAX_DESCRIPTION_LENGTH} characters"
        )
    if not body.strip():
        raise SkillLoadError("skill body is empty")
    if len(body) > MAX_BODY_LENGTH:
        raise SkillLoadError(
            f"skill body is {len(body)} characters; max is {MAX_BODY_LENGTH}"
        )
    if len(starters) > MAX_STARTERS:
        raise SkillLoadError(f"skill starters must be at most {MAX_STARTERS}")
    if len(set(starters)) != len(starters):
        raise SkillLoadError("skill starters must not contain duplicates")
    for starter in starters:
        if not (1 <= len(starter) <= MAX_STARTER_LENGTH):
            raise SkillLoadError(
                f"each skill starter must be 1..{MAX_STARTER_LENGTH} characters"
            )
        if "\n" in starter or "\r" in starter:
            raise SkillLoadError("skill starters must be single-line")
    if language not in {"EN", "RU"}:
        raise SkillLoadError("skill language must be EN or RU")
