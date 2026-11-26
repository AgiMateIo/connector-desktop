"""Build the app and skills blocks sent with /app/registration/link."""

import re
from dataclasses import dataclass
from pathlib import Path

from .constants import APP_CODE, APP_NAME, APP_VERSION
from .paths import get_resources_dir

# The link payload carries a map of skills, not one skill: the server keeps a
# per-user copy for every key and refreshes the copies the user has not edited.
DEFAULT_SKILL_KEY = "default"

# Contract limits, checked here so a bad declaration fails locally instead of
# rejecting the whole link (triggers and tools included) with a 400.
SKILL_KEY_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_LANGUAGES = {"EN", "RU"}
MAX_SKILLS = 32
MAX_KEY_LENGTH = 64
MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 2000
MAX_BODY_LENGTH = 32768
MAX_STARTERS = 5
MAX_STARTER_LENGTH = 150

DEFAULT_BODY_FILENAME = "app-desktop.md"


@dataclass(frozen=True)
class SkillDeclaration:
    """One entry of the skills map.

    The title is optional: without it the server falls back to the app title
    (`default`) or the key. The language describes the body; the user's copy
    is language-neutral.
    """

    key: str
    body_filename: str
    description: str
    title: str | None = None
    starters: tuple[str, ...] = ()
    language: str | None = None


# `default` is the legacy skill every earlier client declared, and it stays
# the general map of what the connector can do. The other keys are focused
# skills for the areas that have a workflow of their own. Keys are stable:
# renaming one freezes the user's copy and leaves a duplicate behind.
SKILL_DECLARATIONS: tuple[SkillDeclaration, ...] = (
    SkillDeclaration(
        key=DEFAULT_SKILL_KEY,
        body_filename=DEFAULT_BODY_FILENAME,
        title=APP_NAME,
        description=(
            "Screenshots, windows, notifications, speech, files and system "
            "information on this computer"
        ),
        starters=(
            "Take a screenshot",
            "List open windows",
            "Show a notification",
            "Read this text aloud",
            "Show system information",
        ),
        language="EN",
    ),
    SkillDeclaration(
        key="screenshots",
        body_filename="screenshots.md",
        title="Screenshots",
        description=(
            "Capture the screen, a window or a region on this computer and "
            "return the picture as a file"
        ),
        starters=(
            "Capture the screen",
            "Screenshot the active window",
            "Capture a region of the screen",
        ),
        language="EN",
    ),
    SkillDeclaration(
        key="system-info",
        body_filename="system-info.md",
        title="System information",
        description=(
            "Inspect this computer: OS, CPU, memory, disks, network, screens "
            "and running applications"
        ),
        starters=(
            "How is this computer doing?",
            "What are the screen resolutions?",
            "Which applications are running?",
        ),
        language="EN",
    ),
)


class SkillLoadError(Exception):
    """The bundled skill declaration is missing or invalid."""


def get_skill_body_path(filename: str = DEFAULT_BODY_FILENAME) -> Path:
    return get_resources_dir() / "skills" / filename


def build_app_block() -> dict:
    return {"code": APP_CODE, "title": APP_NAME, "version": APP_VERSION}


def build_skills_block() -> dict[str, dict]:
    """Build the skills map for the link payload.

    The map fully replaces the app's declared catalog, so every key is sent on
    every start. `default` is mandatory while migrating from the single skill
    block: without it the old `app-<code>` copy freezes and the user sees a
    duplicate next to the new skills.
    """
    if len(SKILL_DECLARATIONS) > MAX_SKILLS:
        raise SkillLoadError(f"at most {MAX_SKILLS} skills may be declared")

    skills: dict[str, dict] = {}
    for declaration in SKILL_DECLARATIONS:
        if declaration.key in skills:
            raise SkillLoadError(f"duplicate skill key: {declaration.key}")
        skills[declaration.key] = _build_skill(declaration)

    if DEFAULT_SKILL_KEY not in skills:
        raise SkillLoadError(
            f"the '{DEFAULT_SKILL_KEY}' skill must be declared while migrating "
            "from the single skill block"
        )
    return skills


def _build_skill(declaration: SkillDeclaration) -> dict:
    _validate_key(declaration.key)
    body = _load_body(get_skill_body_path(declaration.body_filename))
    _validate_skill(declaration, body)

    block: dict = {
        "description": declaration.description,
        "body": body,
        "starters": list(declaration.starters),
    }
    if declaration.title is not None:
        block["title"] = declaration.title
    if declaration.language is not None:
        block["language"] = declaration.language
    return block


def _load_body(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SkillLoadError(f"Cannot read skill body at {path}: {exc}") from exc


def _validate_key(key: str) -> None:
    if not (1 <= len(key) <= MAX_KEY_LENGTH) or not SKILL_KEY_PATTERN.fullmatch(key):
        raise SkillLoadError(
            f"skill key {key!r} must be kebab-case (a-z, 0-9, single dashes) "
            f"and 1..{MAX_KEY_LENGTH} characters"
        )


def _validate_skill(declaration: SkillDeclaration, body: str) -> None:
    where = f"skill '{declaration.key}': "
    title = declaration.title
    if title is not None and not (1 <= len(title) <= MAX_TITLE_LENGTH):
        raise SkillLoadError(
            f"{where}title must be 1..{MAX_TITLE_LENGTH} characters"
        )
    if not (1 <= len(declaration.description) <= MAX_DESCRIPTION_LENGTH):
        raise SkillLoadError(
            f"{where}description must be 1..{MAX_DESCRIPTION_LENGTH} characters"
        )
    if not body.strip():
        raise SkillLoadError(f"{where}body is empty")
    if len(body) > MAX_BODY_LENGTH:
        raise SkillLoadError(
            f"{where}body is {len(body)} characters; max is {MAX_BODY_LENGTH}"
        )
    if len(declaration.starters) > MAX_STARTERS:
        raise SkillLoadError(
            f"{where}starters must be at most {MAX_STARTERS}"
        )
    if len(set(declaration.starters)) != len(declaration.starters):
        raise SkillLoadError(f"{where}starters must not contain duplicates")
    for starter in declaration.starters:
        if not (1 <= len(starter) <= MAX_STARTER_LENGTH):
            raise SkillLoadError(
                f"{where}each starter must be 1..{MAX_STARTER_LENGTH} characters"
            )
        if "\n" in starter or "\r" in starter:
            raise SkillLoadError(f"{where}starters must be single-line")
    if declaration.language is not None and declaration.language not in SKILL_LANGUAGES:
        raise SkillLoadError(f"{where}language must be EN or RU")
