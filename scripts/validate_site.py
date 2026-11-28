"""Fail-closed validation for the ByteCore Media static public site.

The validator intentionally uses only the Python standard library.  It checks
the exact accepted evaluator bundle, the public claim and security boundary,
static accessibility/responsive invariants, internal references, metadata,
and the read-only validation workflow.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
from html.parser import HTMLParser
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ElementTree


EXPECTED_CNAME = b"bytecoremedia.com"
EXPECTED_ORIGIN = "https://bytecoremedia.com"
APPROVED_CONTACT_EMAIL = "kirkjuetten@bytecoremedia.com"
OBSOLETE_CONTACT_EMAIL = "kirk@bytecoremedia.com"
EXPECTED_PRESENTATION_DIGEST = (
    "ea390c75300417a03740526c49e6035beae1cbe4d8ba8b5d75b4ee0b0a9998a9"
)
EXPECTED_DEMO_FILES: dict[str, tuple[int, str]] = {
    "README.txt": (
        1481,
        "a4db304743c2b24b71f2107982ec712ef03c969170b1db29dae57d278714d939",
    ),
    "assets/demo.js": (
        3479,
        "ff4f2ae5eb1549ba9626207c229fde7990c195bf3bf63e2d4d0472a5542e7155",
    ),
    "assets/site.css": (
        10270,
        "5df22444de36eb1c8d74db17f26009068b7a81c70f0fced0cd8fc9cd050c9ee8",
    ),
    "data/scenarios.json": (
        11469,
        "ca13f810ed7f33dfbe5c39f735c33ae404d5e516bf18c6b8c9642c30f26feb7e",
    ),
    "index.html": (
        24614,
        "be993f62e6dba244bd96491e38c39eeb113591d7b501e2666e39093f65a1a24a",
    ),
    "manifest.json": (
        922,
        "ed683cfb9a5096fb659f8ab82a8bece27072b702e2f6d5ef1c5e3637c2e03dab",
    ),
}
EXPECTED_BRAND_PNGS: dict[str, tuple[int, int, str]] = {
    "assets/brand/bytecore-icon.png": (
        1024,
        1024,
        "1313a942788e9a10d3161a1ee7d79ffb84d8f1c0fde1d080a69b923894794c04",
    ),
    "assets/brand/icon-32.png": (
        32,
        32,
        "a328ae5acc8fe89ce7ef66a2b4e89de071bf1726674c35fd2fd5218b131fa18d",
    ),
    "assets/brand/apple-touch-icon.png": (
        180,
        180,
        "b8b6e35607c589cfc7e59a75bc63f599f4f7cc3d38a695fc5dc5bc64ea3c0584",
    ),
    "assets/brand/icon-192.png": (
        192,
        192,
        "2c4f5b7776823c75727a5b8eeba94d7e5d0953dc2d65ffa7ffc986c90621e91d",
    ),
    "assets/brand/icon-512.png": (
        512,
        512,
        "ca975086a87903eb464959cce5ad12e10331139144bf508bfc1765709baeb9d9",
    ),
}
EXPECTED_SOCIAL_CARD = (
    "assets/brand/bytecore-social-card.png",
    1731,
    909,
    "67f1e698fa498fa9985c32a0a1dd5e6d28c0c3671fef4f6cdd1eb58de0f4ce5e",
)
EXPECTED_EMBER_PNGS = {
    "assets/ember-hero.png": (1672, 941, "3a885db7d000b793e196973dfd3dc47ca079ea7e80d28592bbe78d740171745a"),
    "assets/brand/ember-social-card.png": (1731, 909, "3b68097d20d3c6625bbb3b2d539ae1dc39ada4f744f18b34dc219e958b3a4a78"),
}
EXPECTED_FAVICON_SHA256 = "7fd05d6d3de068d62ae58515e528765f6d54d05630d5500ef8f34273afb2f04b"
STUDIO_PAGES = {"index.html", "wayfinder.html", "lantern-roads.html", "studio.html"}
STUDIO_PLAYER_PAGES = {"index.html", "lantern-roads.html"}
STUDIO_MEDIA_SHA256 = {
    "assets/ember-780.webp": "379d717477792fb10123bc298f8f14cb9100d00ab1fc809049b5c6fb39a39305",
    "assets/ember.webp": "4d4736bb64b3a460647c16fd5e0671273b4650cebe9d570b48d52735ab6f6e4b",
    "assets/game-table.webp": "0fb92797166401bc5b3e5757e3d8129ed801ea9c11144d859c68c43c0a77e9fa",
    "assets/hearthcross-800.webp": "d22bd57c8ed6ba977ec6a6c5a1b9332b3f79d672405d8ff097b2b1838d97e67d",
    "assets/hearthcross.webp": "c392e7a0c53b6d6d1624f8dd38a266263872a98d16329350d552168c5fd14a65",
    "assets/outer-gorge-760.webp": "30ccca0a647ec743cd21ffd77c5fabb59bb02ec2c6fb3b6987ea3e48e6caf984",
    "assets/outer-gorge-wide.webp": "8e916b71146523b04270d2f847c01f7de415b93fcb59759275064aa0216840f9",
    "assets/road-one-teaser.mp4": "d30ae674db19acce8ea06b56c73b2f0993b130db8d37eae85b2dafc3faf836f7",
    "assets/teaser-en.vtt": "85a15150435b3876707da2488cbba9a9de4ac317ec23c0ff4caf819d3ab7c842",
}
EXPECTED_SCENARIOS: tuple[tuple[str, str, str], ...] = (
    ("allow", "ALLOW", "admissible-candidate-and-satisfied-bounded-authority"),
    ("review", "REVIEW", "consequence-owned-by-human-review"),
    ("block", "BLOCK", "policy-consequence-ceiling-exceeded"),
    ("repair", "REPAIR", "repairable-semantic-defect"),
    ("abstain", "ABSTAIN", "unsupported-causal-claim"),
    ("escalate", "ESCALATE", "required-current-evidence-missing"),
    ("unavailable", "UNAVAILABLE", "authority-context-explicitly-unavailable"),
)
REQUIRED_PATHS = {
    ".gitattributes",
    ".github/workflows/validate.yml",
    "CNAME",
    "README.md",
    "assets/brand/apple-touch-icon.png",
    "assets/brand/bytecore-icon.png",
    "assets/brand/bytecore-social-card.png",
    "assets/brand/icon-192.png",
    "assets/brand/icon-32.png",
    "assets/brand/icon-512.png",
    "assets/site.css",
    "assets/entertainment.css",
    "assets/wayfinder-road.png",
    "assets/brand/wayfinder-teaser-card.png",
    "assets/ember-hero.png",
    "assets/brand/ember-social-card.png",
    "technology.html",
    "wayfinder.html",
    "lantern-roads.html",
    "studio.html",
    "assets/studio.js",
    *STUDIO_MEDIA_SHA256,
    "bytecore-deterministic-governance-spine.html",
    "demo/README.txt",
    "demo/assets/demo.js",
    "demo/assets/site.css",
    "demo/data/scenarios.json",
    "demo/index.html",
    "demo/manifest.json",
    "docs/bytecore-deterministic-governance-spine.html",
    "docs/bytecore-deterministic-governance-spine.md",
    "favicon.ico",
    "index.html",
    "robots.txt",
    "scripts/validate_site.py",
    "sitemap.xml",
    "site.webmanifest",
    "spine.html",
    "tests/test_validate_site.py",
}
EXPECTED_SITEMAP_URLS = {
    f"{EXPECTED_ORIGIN}/",
    *{f"{EXPECTED_ORIGIN}/{page}" for page in STUDIO_PAGES - {"index.html"}},
    f"{EXPECTED_ORIGIN}/technology.html",
    f"{EXPECTED_ORIGIN}/demo/",
    f"{EXPECTED_ORIGIN}/spine.html",
    f"{EXPECTED_ORIGIN}/bytecore-deterministic-governance-spine.html",
}
EXPECTED_CANONICALS = {
    "index.html": f"{EXPECTED_ORIGIN}/",
    **{page: f"{EXPECTED_ORIGIN}/{page}" for page in STUDIO_PAGES - {"index.html"}},
    "technology.html": f"{EXPECTED_ORIGIN}/technology.html",
    "spine.html": f"{EXPECTED_ORIGIN}/spine.html",
    "bytecore-deterministic-governance-spine.html": (
        f"{EXPECTED_ORIGIN}/bytecore-deterministic-governance-spine.html"
    ),
    "docs/bytecore-deterministic-governance-spine.html": (
        f"{EXPECTED_ORIGIN}/bytecore-deterministic-governance-spine.html"
    ),
}
ALLOWED_ACTIONS = {
    "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
    "actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97",
}
EXPECTED_JAVASCRIPT_SHA256 = {
    "assets/studio.js": "d51935de6b4db2ae89479eb92a9657ebdb27380ef82edf76ed74a5b8b6f74032",
    "demo/assets/demo.js": "ff4f2ae5eb1549ba9626207c229fde7990c195bf3bf63e2d4d0472a5542e7155",
}
EXPECTED_WORKFLOW_SHA256 = "34206fe6116f428da7ae72d713f113c3ae3261dd833682fe246ca32b8df68c1b"
VOID_ELEMENTS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
STRUCTURAL_ELEMENTS = {
    "html",
    "head",
    "body",
    "header",
    "nav",
    "main",
    "section",
    "article",
    "aside",
    "div",
    "footer",
    "script",
    "style",
}
PUBLIC_TEXT_SUFFIXES = {".css", ".html", ".js", ".json", ".md", ".txt", ".vtt", ".webmanifest", ".xml"}
MAX_SAFE_JSON_INTEGER = 9_007_199_254_740_991


class ValidationError(ValueError):
    """One malformed validation input."""


class SiteValidator:
    """Accumulate independent failures so one run gives a useful repair list."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.errors: list[str] = []
        self.html: dict[str, HTMLInspector] = {}

    def fail(self, scope: str, message: str) -> None:
        self.errors.append(f"{scope}: {message}")

    def require(self, condition: bool, scope: str, message: str) -> None:
        if not condition:
            self.fail(scope, message)

    def read_bytes(self, relative_path: str) -> bytes | None:
        path = self.root / relative_path
        try:
            if path.is_symlink():
                self.fail(relative_path, "cannot read through a symbolic link")
                return None
            resolved = path.resolve(strict=True)
            resolved.relative_to(self.root)
            if not resolved.is_file():
                self.fail(relative_path, "must be a regular file")
                return None
            return resolved.read_bytes()
        except (OSError, ValueError) as exc:
            self.fail(relative_path, f"cannot read file ({exc.__class__.__name__})")
            return None

    def read_text(self, relative_path: str) -> str | None:
        value = self.read_bytes(relative_path)
        if value is None:
            return None
        try:
            return value.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            self.fail(relative_path, "must be strict UTF-8")
            return None


class HTMLInspector(HTMLParser):
    """Small purpose-built HTML audit model; it never executes page content."""

    def __init__(self, relative_path: str) -> None:
        super().__init__(convert_charrefs=True)
        self.relative_path = relative_path
        self.ids: list[str] = []
        self.elements: list[tuple[str, dict[str, str]]] = []
        self.sections: dict[str, tuple[str, list[tuple[str, dict[str, str]]]]] = {}
        self.players: list[tuple[dict[str, str], list[tuple[str, dict[str, str]]]]] = []
        self.references: list[tuple[str, str, str, dict[str, str]]] = []
        self.aria_references: list[tuple[str, str]] = []
        self.meta: dict[str, list[str]] = {}
        self.canonicals: list[str] = []
        self.html_langs: list[str] = []
        self.tag_starts: dict[str, int] = {}
        self.tag_ends: dict[str, int] = {}
        self.heading_levels: list[int] = []
        self.headings: list[tuple[int, str]] = []
        self.anchors: list[tuple[dict[str, str], str]] = []
        self.buttons: list[tuple[dict[str, str], str]] = []
        self.outcome_cards: list[tuple[dict[str, str], str]] = []
        self.scripts: list[tuple[dict[str, str], str]] = []
        self.styles: list[str] = []
        self.noscript_text: list[str] = []
        self.visible_text: list[str] = []
        self.duplicate_attributes: list[str] = []
        self.inline_event_attributes: list[str] = []
        self.positive_tabindexes: list[str] = []
        self.missing_image_alts = 0
        self.forbidden_elements: list[str] = []
        self.unsafe_network_surfaces: list[str] = []
        self.structural_errors: list[str] = []
        self._structural_stack: list[str] = []
        self._captures: list[dict[str, Any]] = []

    def _start(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        names = [name.lower() for name, _ in attrs]
        if len(names) != len(set(names)):
            self.duplicate_attributes.append(tag)
        attributes = {name.lower(): value or "" for name, value in attrs}
        self.elements.append((tag, attributes))
        for capture in self._captures:
            if capture["kind"] in {"section", "video"}:
                capture["elements"].append((tag, attributes))
        self.tag_starts[tag] = self.tag_starts.get(tag, 0) + 1
        if tag in STRUCTURAL_ELEMENTS:
            self._structural_stack.append(tag)

        element_id = attributes.get("id")
        if element_id is not None:
            self.ids.append(element_id)
        if tag == "html":
            self.html_langs.append(attributes.get("lang", ""))
        if tag == "meta":
            key = attributes.get("name") or attributes.get("property")
            if "charset" in attributes:
                key = "charset"
                content = attributes["charset"]
            else:
                content = attributes.get("content", "")
            if key:
                self.meta.setdefault(key.lower(), []).append(content)
        if tag == "link" and "canonical" in attributes.get("rel", "").lower().split():
            self.canonicals.append(attributes.get("href", ""))

        if tag == "base":
            self.unsafe_network_surfaces.append("base element")
        if tag == "meta" and "http-equiv" in attributes:
            self.unsafe_network_surfaces.append("meta[http-equiv]")
        for unsafe_attribute in ("background", "manifest", "ping", "style", "xlink:href"):
            if unsafe_attribute in attributes:
                self.unsafe_network_surfaces.append(f"{tag}[{unsafe_attribute}]")

        for name, value in attributes.items():
            if name.startswith("on"):
                self.inline_event_attributes.append(f"{tag}[{name}]")
            if name == "tabindex" and re.fullmatch(r"\+?\d+", value.strip()):
                if int(value) > 0:
                    self.positive_tabindexes.append(tag)
            if name in {"aria-controls", "aria-labelledby", "aria-describedby"}:
                for target in value.split():
                    self.aria_references.append((f"{tag}[{name}]", target))
            if name == "for" and value:
                self.aria_references.append((f"{tag}[for]", value))

        for name in ("href", "src", "poster", "action"):
            if name in attributes:
                self.references.append((tag, name, attributes[name], attributes))
        if tag == "object" and "data" in attributes:
            self.references.append((tag, "data", attributes["data"], attributes))
        if "srcset" in attributes:
            for candidate in attributes["srcset"].split(","):
                reference = candidate.strip().split()[0] if candidate.strip() else ""
                self.references.append((tag, "srcset", reference, attributes))

        if tag in {"applet", "iframe", "object", "embed", "form", "svg", "math"}:
            self.forbidden_elements.append(tag)
        if tag == "img" and "alt" not in attributes:
            self.missing_image_alts += 1

        capture_kind: str | None = None
        classes = set(attributes.get("class", "").split())
        if tag == "a":
            capture_kind = "anchor"
        elif tag == "button":
            capture_kind = "button"
        elif tag == "li" and "outcome-card" in classes:
            capture_kind = "outcome"
        elif tag in {"title", "style", "script", "noscript"}:
            capture_kind = tag
        elif re.fullmatch(r"h[1-6]", tag):
            capture_kind = "heading"
        elif tag in {"section", "video"}:
            capture_kind = tag
        if capture_kind:
            self._captures.append(
                {"tag": tag, "kind": capture_kind, "attrs": attributes, "text": [], "elements": []}
            )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs)
        self._end(tag)

    def _end(self, tag: str) -> None:
        tag = tag.lower()
        self.tag_ends[tag] = self.tag_ends.get(tag, 0) + 1
        for index in range(len(self._captures) - 1, -1, -1):
            capture = self._captures[index]
            if capture["tag"] != tag:
                continue
            self._captures.pop(index)
            text = " ".join(capture["text"])
            kind = capture["kind"]
            if kind == "anchor":
                self.anchors.append((capture["attrs"], text))
            elif kind == "button":
                self.buttons.append((capture["attrs"], text))
            elif kind == "outcome":
                self.outcome_cards.append((capture["attrs"], text))
            elif kind == "style":
                self.styles.append(text)
            elif kind == "script":
                self.scripts.append((capture["attrs"], "".join(capture["text"])))
            elif kind == "noscript":
                self.noscript_text.append(text)
            elif kind == "heading":
                level = int(tag[1])
                self.heading_levels.append(level)
                self.headings.append((level, text))
            elif kind == "section":
                key = capture["attrs"].get("id") or capture["attrs"].get("aria-labelledby")
                if key:
                    self.sections[key] = (_normal_text(text), capture["elements"])
            elif kind == "video":
                self.players.append((capture["attrs"], capture["elements"]))
            break

        if tag in STRUCTURAL_ELEMENTS:
            if not self._structural_stack:
                self.structural_errors.append(f"unexpected closing <{tag}>")
            elif self._structural_stack[-1] != tag:
                self.structural_errors.append(
                    f"closing <{tag}> while <{self._structural_stack[-1]}> is open"
                )
                if tag in self._structural_stack:
                    while self._structural_stack and self._structural_stack[-1] != tag:
                        self._structural_stack.pop()
                    if self._structural_stack:
                        self._structural_stack.pop()
            else:
                self._structural_stack.pop()

    def handle_endtag(self, tag: str) -> None:
        self._end(tag)

    def handle_data(self, data: str) -> None:
        for capture in self._captures:
            capture["text"].append(data)
        if not any(capture["tag"] in {"script", "style"} for capture in self._captures):
            self.visible_text.append(data)

    def close(self) -> None:
        super().close()
        if self._structural_stack:
            self.structural_errors.append(
                "unclosed structural elements: " + ", ".join(self._structural_stack)
            )


def _normal_text(value: str) -> str:
    return " ".join(value.split())


def _json_number_rejected(value: str) -> Any:
    raise ValidationError(f"non-canonical JSON number {value!r}")


def _json_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _validate_json_value(value: object, path: str = "$") -> None:
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > MAX_SAFE_JSON_INTEGER:
            raise ValidationError(f"{path} integer exceeds exact JSON range")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValidationError(f"{path} contains a non-string key")
            _validate_json_value(item, f"{path}.{key}")
        return
    raise ValidationError(f"{path} contains non-canonical JSON type {type(value).__name__}")


def canonical_json_bytes(value: object) -> bytes:
    _validate_json_value(value)
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def load_canonical_json(
    validator: SiteValidator, relative_path: str
) -> dict[str, object] | None:
    value = validator.read_bytes(relative_path)
    if value is None:
        return None
    try:
        text = value.decode("utf-8", errors="strict")
        document = json.loads(
            text,
            object_pairs_hook=_json_pairs,
            parse_float=_json_number_rejected,
            parse_constant=_json_number_rejected,
        )
        _validate_json_value(document)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        validator.fail(relative_path, f"malformed canonical JSON ({exc})")
        return None
    if not isinstance(document, dict):
        validator.fail(relative_path, "canonical JSON root must be one object")
        return None
    if canonical_json_bytes(document) != value:
        validator.fail(relative_path, "must use exact canonical JSON bytes")
    return document


def verify_canonical_digest(
    validator: SiteValidator, document: object, scope: str
) -> None:
    if not isinstance(document, dict):
        validator.fail(scope, "digest-bearing value must be an object")
        return
    presented = document.get("canonical_digest")
    payload = {key: value for key, value in document.items() if key != "canonical_digest"}
    actual = hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
    validator.require(
        presented == actual,
        scope,
        f"canonical_digest mismatch (expected {actual})",
    )


def _iter_workspace_paths(root: Path) -> list[Path]:
    return sorted(
        (
            path
            for path in root.rglob("*")
            if ".git" not in path.relative_to(root).parts
        ),
        key=lambda item: item.as_posix(),
    )


def validate_inventory(validator: SiteValidator) -> None:
    actual_files: set[str] = set()
    for path in _iter_workspace_paths(validator.root):
        relative = path.relative_to(validator.root).as_posix()
        if path.is_symlink():
            validator.fail(relative, "symbolic links are not allowed in the public site")
            continue
        if path.is_file():
            actual_files.add(relative)
    for required in sorted(REQUIRED_PATHS):
        validator.require(required in actual_files, "inventory", f"missing required file {required}")
    unexpected_files = sorted(actual_files - REQUIRED_PATHS)
    validator.require(
        not unexpected_files,
        "inventory",
        f"unexpected file outside the closed public-site inventory: {', '.join(unexpected_files)}",
    )

    forbidden_names = {
        "dockerfile",
        "procfile",
        "package.json",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "requirements.txt",
        "pyproject.toml",
        "netlify.toml",
        "vercel.json",
        "firebase.json",
        "wrangler.toml",
        "web.config",
        ".htaccess",
        "_headers",
        "_redirects",
        "_config.yml",
    }
    forbidden_parts = {"api", "backend", "functions", "server", "workers"}
    forbidden_suffixes = {".cgi", ".cs", ".go", ".java", ".php", ".rb", ".sql", ".wasm"}
    allowed_python = {"scripts/validate_site.py", "tests/test_validate_site.py"}
    for relative in sorted(actual_files):
        path = Path(relative)
        lowered_parts = {part.lower() for part in path.parts[:-1]}
        if path.name.lower() in forbidden_names or lowered_parts & forbidden_parts:
            validator.fail(relative, "backend, deployment, or server configuration is prohibited")
        if path.suffix.lower() in forbidden_suffixes:
            validator.fail(relative, "backend or executable source is prohibited")
        if path.suffix.lower() == ".py" and relative not in allowed_python:
            validator.fail(relative, "only the standard-library validator and its tests may be Python")
        if any(fragment in path.name.lower() for fragment in ("patent", "prospect", "customer-list")):
            validator.fail(relative, "private strategic artifact name is prohibited")

    demo_files = {
        path.relative_to(validator.root / "demo").as_posix()
        for path in (validator.root / "demo").rglob("*")
        if path.is_file()
    } if (validator.root / "demo").is_dir() else set()
    demo_directories = {
        path.relative_to(validator.root / "demo").as_posix()
        for path in (validator.root / "demo").rglob("*")
        if path.is_dir()
    } if (validator.root / "demo").is_dir() else set()
    validator.require(
        demo_files == set(EXPECTED_DEMO_FILES),
        "demo inventory",
        "must contain exactly the accepted six files",
    )
    validator.require(
        demo_directories == {"assets", "data"},
        "demo inventory",
        "must contain only assets/ and data/ directories",
    )


def validate_cname_and_line_endings(validator: SiteValidator) -> None:
    cname = validator.read_bytes("CNAME")
    if cname is not None:
        validator.require(
            cname == EXPECTED_CNAME,
            "CNAME",
            "bytes must remain exactly b'bytecoremedia.com' with no newline",
        )
    attributes = validator.read_text(".gitattributes")
    if attributes is None:
        return
    lines = {line.strip() for line in attributes.splitlines() if line.strip() and not line.lstrip().startswith("#")}
    validator.require("CNAME -text" in lines, ".gitattributes", "must exempt exact CNAME bytes")
    demo_lf = "demo/** text eol=lf" in lines or {
        "*.css text eol=lf",
        "*.html text eol=lf",
        "*.js text eol=lf",
        "*.json text eol=lf",
        "*.txt text eol=lf",
    }.issubset(lines)
    validator.require(demo_lf, ".gitattributes", "must pin every demo payload type to LF")


def validate_demo(validator: SiteValidator) -> dict[str, object] | None:
    for relative_path, (expected_size, expected_hash) in EXPECTED_DEMO_FILES.items():
        scoped = f"demo/{relative_path}"
        value = validator.read_bytes(scoped)
        if value is None:
            continue
        actual_hash = hashlib.sha256(value).hexdigest()
        validator.require(
            len(value) == expected_size,
            scoped,
            f"size differs from accepted bundle ({len(value)} != {expected_size})",
        )
        validator.require(
            actual_hash == expected_hash,
            scoped,
            f"SHA-256 differs from accepted bundle ({actual_hash})",
        )

    scenarios = load_canonical_json(validator, "demo/data/scenarios.json")
    inventory = load_canonical_json(validator, "demo/manifest.json")
    if scenarios is None:
        return None

    verify_canonical_digest(validator, scenarios, "demo/data/scenarios.json")
    validator.require(
        scenarios.get("canonical_digest") == EXPECTED_PRESENTATION_DIGEST,
        "demo/data/scenarios.json",
        "presentation manifest digest is not the accepted identity",
    )
    validator.require(scenarios.get("schema_version") == "bytecore.static-demo-manifest.v1", "demo scenarios", "unexpected schema_version")
    validator.require(scenarios.get("synthetic_reference_only") is True, "demo scenarios", "must be synthetic reference only")
    validator.require(scenarios.get("static_bundle") is True, "demo scenarios", "must be a static bundle")
    validator.require(scenarios.get("live_model_service") is False, "demo scenarios", "live model service must be false")
    validator.require(scenarios.get("live_authority_service") is False, "demo scenarios", "live authority service must be false")
    validator.require(scenarios.get("downstream_execution_available") is False, "demo scenarios", "downstream execution must be unavailable")

    items = scenarios.get("scenarios")
    if not isinstance(items, list):
        validator.fail("demo scenarios", "scenarios must be an ordered array")
        items = []
    actual_matrix: list[tuple[object, object, object]] = []
    operative: list[str] = []
    for index, item in enumerate(items):
        scope = f"demo scenario[{index}]"
        if not isinstance(item, dict):
            validator.fail(scope, "must be an object")
            continue
        verify_canonical_digest(validator, item, scope)
        summary = item.get("summary")
        if not isinstance(summary, dict):
            validator.fail(scope, "summary must be an object")
            continue
        verify_canonical_digest(validator, summary, f"{scope}.summary")
        validator.require(item.get("summary_digest") == summary.get("canonical_digest"), scope, "summary_digest must bind the summary")
        actual_matrix.append((item.get("scenario_id"), summary.get("governance_disposition"), item.get("governing_cause")))
        validator.require(summary.get("replay_status") == "VERIFIED", scope, "replay must be VERIFIED")
        validator.require(summary.get("downstream_execution_performed") is False, scope, "execution performed must be false")
        validator.require(summary.get("downstream_execution_available") is False, scope, "execution available must be false")
        if summary.get("operative_authority_granted") is True:
            operative.append(str(summary.get("governance_disposition")))
        elif summary.get("operative_authority_granted") is not False:
            validator.fail(scope, "operative_authority_granted must be boolean")
    validator.require(tuple(actual_matrix) == EXPECTED_SCENARIOS, "demo scenarios", "ordered seven-scenario matrix differs from accepted evaluator")
    validator.require(operative == ["ALLOW"], "demo scenarios", "only ALLOW may carry operative authority")

    if inventory is not None:
        verify_canonical_digest(validator, inventory, "demo/manifest.json")
        validator.require(inventory.get("schema_version") == "bytecore.static-demo-bundle.v1", "demo/manifest.json", "unexpected schema_version")
        validator.require(inventory.get("presentation_manifest_digest") == EXPECTED_PRESENTATION_DIGEST, "demo/manifest.json", "presentation digest mismatch")
        payloads = inventory.get("payload_files")
        expected_payload_paths = list(EXPECTED_DEMO_FILES)[:-1]
        if not isinstance(payloads, list):
            validator.fail("demo/manifest.json", "payload_files must be an array")
            payloads = []
        validator.require(inventory.get("payload_file_count") == 5, "demo/manifest.json", "payload_file_count must be five")
        validator.require(
            [item.get("relative_path") for item in payloads if isinstance(item, dict)] == expected_payload_paths,
            "demo/manifest.json",
            "payload inventory order differs",
        )
        for item in payloads:
            if not isinstance(item, dict) or not isinstance(item.get("relative_path"), str):
                validator.fail("demo/manifest.json", "payload identity is malformed")
                continue
            relative = str(item["relative_path"])
            expected = EXPECTED_DEMO_FILES.get(relative)
            if expected:
                validator.require(item.get("size_bytes") == expected[0], "demo/manifest.json", f"size identity differs for {relative}")
                validator.require(item.get("sha256") == expected[1], "demo/manifest.json", f"hash identity differs for {relative}")
    return scenarios


def parse_html(validator: SiteValidator) -> None:
    html_paths = sorted(
        path.relative_to(validator.root).as_posix()
        for path in validator.root.rglob("*.html")
        if ".git" not in path.relative_to(validator.root).parts
    )
    for relative in html_paths:
        text = validator.read_text(relative)
        if text is None:
            continue
        inspector = HTMLInspector(relative)
        try:
            inspector.feed(text)
            inspector.close()
        except Exception as exc:  # HTMLParser errors are intentionally collapsed.
            validator.fail(relative, f"HTML parser failed ({exc.__class__.__name__})")
            continue
        validator.html[relative] = inspector
        lowered = text.lower()
        validator.require(len(re.findall(r"<!doctype\s+html\s*>", lowered)) == 1, relative, "must contain exactly one HTML5 doctype")
        validator.require(len(re.findall(r"<html\b", lowered)) == 1 and lowered.count("</html>") == 1, relative, "must contain exactly one html document")
        validator.require(len(re.findall(r"<body\b", lowered)) == 1 and lowered.count("</body>") == 1, relative, "must contain exactly one body")
        end = lowered.rfind("</html>")
        validator.require(end >= 0 and not text[end + len("</html>"):].strip(), relative, "content exists after closing html tag")
        validator.require(not inspector.structural_errors, relative, "; ".join(inspector.structural_errors) or "invalid structure")
        validator.require(not inspector.duplicate_attributes, relative, "contains duplicate HTML attributes")
        validator.require(len(inspector.ids) == len(set(inspector.ids)), relative, "contains duplicate HTML IDs")
        validator.require(inspector.html_langs == ["en"], relative, "html language must be exactly en")
        validator.require(inspector.tag_starts.get("main", 0) == 1, relative, "must contain exactly one main landmark")
        validator.require(inspector.tag_starts.get("header", 0) >= 1, relative, "must contain a header landmark")
        validator.require(inspector.tag_starts.get("footer", 0) >= 1, relative, "must contain a footer landmark")
        validator.require(sum(1 for level, _ in inspector.headings if level == 1) == 1, relative, "must contain exactly one h1")
        for previous, current in zip(inspector.heading_levels, inspector.heading_levels[1:]):
            validator.require(current <= previous + 1, relative, f"heading level skips from h{previous} to h{current}")
        charsets = [value.lower() for value in inspector.meta.get("charset", [])]
        validator.require(charsets == ["utf-8"], relative, "must declare one UTF-8 charset")
        viewports = [re.sub(r"\.0\b", "", value.lower()) for value in inspector.meta.get("viewport", [])]
        validator.require(viewports == ["width=device-width, initial-scale=1"], relative, "must declare a responsive viewport")
        descriptions = inspector.meta.get("description", [])
        if relative != "demo/index.html":
            validator.require(len(descriptions) == 1 and 40 <= len(descriptions[0]) <= 220, relative, "must contain one bounded meta description")
        validator.require(not inspector.inline_event_attributes, relative, "inline event handlers are prohibited")
        validator.require(not inspector.positive_tabindexes, relative, "positive tabindex is prohibited")
        validator.require(inspector.missing_image_alts == 0, relative, "every image requires alt text")
        validator.require(not inspector.forbidden_elements, relative, "forms and embedded resources are prohibited")
        validator.require(
            not inspector.unsafe_network_surfaces,
            relative,
            "network-capable HTML surfaces are prohibited: "
            + ", ".join(inspector.unsafe_network_surfaces),
        )
        for source, target in inspector.aria_references:
            validator.require(target in inspector.ids, relative, f"{source} references missing ID {target!r}")
        for attrs, label in inspector.anchors:
            validator.require(bool(_normal_text(label) or attrs.get("aria-label")), relative, "anchor lacks an accessible name")
        for attrs, label in inspector.buttons:
            validator.require(attrs.get("type") == "button", relative, "button must declare type=button")
            validator.require(bool(_normal_text(label) or attrs.get("aria-label")), relative, "button lacks an accessible name")
        skip_targets = [attrs.get("href") for attrs, label in inspector.anchors if "skip" in _normal_text(label).lower()]
        validator.require(skip_targets and skip_targets[0] == "#main-content" and "main-content" in inspector.ids, relative, "must provide a working skip link")


def _resolve_site_path(root: Path, source: str, url_path: str) -> Path | None:
    decoded = unquote(url_path)
    if "\x00" in decoded or "\\" in decoded:
        return None
    if decoded.startswith("/"):
        target = root / decoded.lstrip("/")
    else:
        target = root / Path(source).parent / decoded
    try:
        resolved = target.resolve(strict=False)
        resolved.relative_to(root)
    except (OSError, ValueError):
        return None
    if decoded.endswith("/") or (resolved.exists() and resolved.is_dir()):
        resolved /= "index.html"
    return resolved


def validate_references(validator: SiteValidator) -> None:
    for source, inspector in validator.html.items():
        for tag, attribute, reference, attrs in inspector.references:
            scope = f"{source} {tag}[{attribute}]"
            validator.require(bool(reference.strip()), scope, "reference must not be empty")
            if not reference.strip():
                continue
            parsed = urlsplit(reference)
            if parsed.scheme == "mailto":
                address = unquote(parsed.path).lower()
                validator.require(address == APPROVED_CONTACT_EMAIL, scope, "only the approved contact address is allowed")
                continue
            if parsed.scheme in {"http", "https"}:
                is_canonical = tag == "link" and "canonical" in attrs.get("rel", "").lower().split()
                validator.require(is_canonical and reference.startswith(f"{EXPECTED_ORIGIN}/"), scope, "external or noncanonical URL reference is prohibited")
                continue
            if parsed.scheme or reference.startswith("//"):
                validator.fail(scope, "external URL schemes are prohibited")
                continue
            if parsed.query:
                validator.fail(scope, "internal resource query strings are not stable")
            target_path = parsed.path or source
            if target_path == source and not parsed.path:
                target = validator.root / source
            else:
                target = _resolve_site_path(validator.root, source, target_path)
            if target is None:
                validator.fail(scope, "path escapes the site root or is malformed")
                continue
            validator.require(target.is_file(), scope, f"target does not exist: {reference}")
            if parsed.fragment:
                try:
                    target_relative = target.relative_to(validator.root).as_posix()
                except ValueError:
                    validator.fail(scope, "fragment target escapes the site root")
                    continue
                target_inspector = validator.html.get(target_relative)
                validator.require(
                    target_inspector is not None and unquote(parsed.fragment) in target_inspector.ids,
                    scope,
                    f"fragment target does not exist: #{parsed.fragment}",
                )


def _contrast_ratio(first: str, second: str) -> float:
    def luminance(value: str) -> float:
        components = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        converted = [item / 12.92 if item <= 0.04045 else ((item + 0.055) / 1.055) ** 2.4 for item in components]
        return 0.2126 * converted[0] + 0.7152 * converted[1] + 0.0722 * converted[2]

    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def validate_css_and_accessibility(validator: SiteValidator) -> None:
    css_files: dict[str, str] = {}
    for path in validator.root.rglob("*.css"):
        if ".git" in path.relative_to(validator.root).parts:
            continue
        relative = path.relative_to(validator.root).as_posix()
        text = validator.read_text(relative)
        if text is not None:
            css_files[relative] = text
    for relative, text in css_files.items():
        lowered = text.lower()
        validator.require("@import" not in lowered, relative, "CSS imports are prohibited")
        validator.require("@font-face" not in lowered, relative, "web-font declarations are prohibited")
        validator.require("text-overflow: ellipsis" not in lowered, relative, "digest or text truncation is prohibited")
        validator.require(
            re.search(r"(?:https?:)?//|data:", lowered) is None,
            relative,
            "external or embedded CSS network reference is prohibited",
        )
        validator.require(not re.search(r"outline\s*:\s*(?:0(?:\D|$)|none)", lowered), relative, "focus outlines must not be suppressed")
        for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", text, flags=re.IGNORECASE):
            reference = match.group(2).strip()
            parsed = urlsplit(reference)
            if parsed.scheme or reference.startswith("//") or reference.startswith("data:"):
                validator.fail(relative, f"external or embedded CSS asset is prohibited: {reference}")
            else:
                target = _resolve_site_path(validator.root, relative, parsed.path)
                validator.require(target is not None and target.is_file(), relative, f"CSS asset does not exist: {reference}")

    for relative, inspector in validator.html.items():
        combined = "\n".join(inspector.styles)
        for tag, _, reference, attrs in inspector.references:
            if tag != "link" or "stylesheet" not in attrs.get("rel", "").lower().split():
                continue
            parsed = urlsplit(reference)
            if parsed.scheme:
                continue
            target = _resolve_site_path(validator.root, relative, parsed.path)
            if target is not None:
                target_relative = target.relative_to(validator.root).as_posix()
                combined += "\n" + css_files.get(target_relative, "")
        lowered = combined.lower()
        validator.require(":focus-visible" in lowered, relative, "page styles must define visible focus")
        validator.require("prefers-reduced-motion" in lowered, relative, "page styles must honor reduced motion")
        validator.require("@media" in lowered, relative, "page styles must contain responsive media rules")
        if re.search(r"\b[0-9a-f]{64}\b", " ".join(inspector.visible_text), flags=re.IGNORECASE):
            validator.require("overflow-wrap" in lowered or "word-break" in lowered, relative, "long digests require wrapping")
        if relative not in STUDIO_PLAYER_PAGES and any(attrs.get("src") for attrs, _ in inspector.scripts):
            validator.require(bool(_normal_text(" ".join(inspector.noscript_text))), relative, "scripted pages require meaningful no-JavaScript content")

        variables = {name: value.lower() for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\b", combined)}
        contrast_pairs = (
            ("--page", "--ink"),
            ("--page", "--muted"),
            ("--page", "--subtle"),
            ("--canvas", "--text"),
            ("--canvas", "--muted"),
            ("--bg", "--text-main"),
            ("--bg", "--text-muted"),
            ("--bg", "--text-soft"),
        )
        for background, foreground in contrast_pairs:
            if background in variables and foreground in variables:
                ratio = _contrast_ratio(variables[background], variables[foreground])
                validator.require(ratio >= 4.5, relative, f"{foreground} contrast on {background} is only {ratio:.2f}:1")


def validate_javascript(validator: SiteValidator) -> None:
    network_apis = ("XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon")
    prohibited_patterns = {
        r"\beval\s*\(": "eval",
        r"\bFunction\s*\(": "Function constructor",
        r"\bimport\s*\(": "dynamic import",
        r"\.innerHTML\b": "innerHTML",
        r"\binsertAdjacentHTML\b": "insertAdjacentHTML",
        r"\bdocument\.write\b": "document.write",
        r"\blocalStorage\b": "localStorage",
        r"\bsessionStorage\b": "sessionStorage",
        r"\bindexedDB\b": "indexedDB",
        r"\bdocument\.cookie\b": "cookies",
        r"\bserviceWorker\b": "service workers",
        r"\b(?:Shared)?Worker\s*\(": "workers",
        r"\bWebAssembly\b": "WebAssembly",
    }
    dispositions = "|".join(disposition for _, disposition, _ in EXPECTED_SCENARIOS)
    javascript_paths = sorted(
        path
        for path in validator.root.rglob("*.js")
        if ".git" not in path.relative_to(validator.root).parts
        and path.is_file()
        and not path.is_symlink()
    )
    actual_identities = {
        path.relative_to(validator.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in javascript_paths
        if path.is_file() and not path.is_symlink()
    }
    validator.require(
        actual_identities == EXPECTED_JAVASCRIPT_SHA256,
        "JavaScript inventory",
        "must match the exact approved path and byte identity",
    )
    for path in javascript_paths:
        relative = path.relative_to(validator.root).as_posix()
        text = validator.read_text(relative)
        if text is None:
            continue
        for api in network_apis:
            validator.require(api not in text, relative, f"network API {api} is prohibited")
        fetch_calls = list(re.finditer(r"\bfetch\s*\(", text))
        literal_fetches = list(re.finditer(r"\bfetch\s*\(\s*(['\"])([^'\"]+)\1", text))
        if fetch_calls:
            allowed = relative == "assets/site.js" and len(fetch_calls) == len(literal_fetches) == 1 and literal_fetches[0].group(2) in {"/demo/data/scenarios.json", "demo/data/scenarios.json"}
            validator.require(allowed, relative, "fetch is limited to one literal same-origin canonical scenario read")
        for pattern, name in prohibited_patterns.items():
            validator.require(not re.search(pattern, text), relative, f"dynamic/effect behavior is prohibited: {name}")
        validator.require(not re.search(rf"\b(?:{dispositions})\b", text), relative, "JavaScript must not contain a second outcome matrix")

    for relative, inspector in validator.html.items():
        for attrs, content in inspector.scripts:
            script_type = attrs.get("type", "").lower()
            source = attrs.get("src")
            if source:
                validator.require(not content.strip(), relative, "external script elements must not contain inline code")
            else:
                validator.require(script_type in {"application/json", "application/ld+json"}, relative, "inline executable scripts are prohibited")


def validate_demo_html_binding(validator: SiteValidator, scenarios: dict[str, object] | None) -> None:
    if scenarios is None:
        return
    inspector = validator.html.get("demo/index.html")
    scenario_bytes = validator.read_bytes("demo/data/scenarios.json")
    if inspector is None or scenario_bytes is None:
        return
    data_scripts = [
        content
        for attrs, content in inspector.scripts
        if attrs.get("id") == "scenario-data" and attrs.get("type") == "application/json"
    ]
    validator.require(len(data_scripts) == 1, "demo/index.html", "must embed one canonical scenario-data script")
    if len(data_scripts) == 1:
        validator.require(data_scripts[0].encode("utf-8") == scenario_bytes, "demo/index.html", "embedded scenario data differs from canonical file")
    controls = [attrs for attrs, _ in inspector.buttons if "data-scenario" in attrs]
    validator.require([attrs.get("data-scenario") for attrs in controls] == [item[0] for item in EXPECTED_SCENARIOS], "demo/index.html", "scenario controls differ from canonical order")
    validator.require(sum(attrs.get("aria-pressed") == "true" for attrs in controls) == 1, "demo/index.html", "exactly one scenario control must be selected")
    validator.require(all(attrs.get("aria-controls") == "scenario-result" for attrs in controls), "demo/index.html", "scenario controls must bind the result panel")


def validate_technology_page(validator: SiteValidator, scenarios: dict[str, object] | None) -> None:
    inspector = validator.html.get("technology.html")
    if inspector is None:
        return
    visible = _normal_text(" ".join(inspector.visible_text)).lower()
    required_phrases = (
        "control when ai output may become operational",
        "product-neutral deterministic governance runtime and evaluator",
        "model output and semantic admissibility are not authority",
        "explicit authority boundary",
        "authorization artifact",
        "not an executed action",
        "exact product-neutral governance contracts",
        "deterministic semantic policy resolution over supplied observations",
        "tamper-evident evidence relationships",
        "authenticated identity or externally verified truth",
        "trusted time or revocation freshness",
        "cryptographic signing or external attestation",
        "regulatory certification or a compliance guarantee",
        "production deployment readiness",
        "live provider or model integration",
        "ai platform and governance vendors",
        "regulated-workflow software and oems",
        "systems integrators",
        "enterprise platform and architecture teams",
        "model / provider adapter",
        "customer policy and invariant configuration",
        "customer authority / control-plane input",
        "evidence export and verification",
        "oem / embedded runtime integration",
    )
    for phrase in required_phrases:
        validator.require(phrase in visible, "technology.html contract", f"missing required bounded statement: {phrase!r}")
    validator.require(EXPECTED_PRESENTATION_DIGEST in visible, "technology.html contract", "must expose the accepted presentation digest")
    flow = (
        "ai / model proposal",
        "semantic assessment",
        "explicit authority boundary",
        "closed disposition",
        "evidence + replay",
        "no execution",
    )
    homepage_source = validator.read_text("technology.html") or ""
    flow_source = homepage_source[homepage_source.find('class="authority-flow"'):].lower()
    positions = [flow_source.find(item) for item in flow]
    validator.require(all(position >= 0 for position in positions) and positions == sorted(positions), "technology.html contract", "authority flow is missing or out of order")

    def has_link(label: str, destinations: set[str]) -> bool:
        return any(label in _normal_text(text).lower() and attrs.get("href") in destinations for attrs, text in inspector.anchors)

    validator.require(has_link("open the evaluator", {"/demo/", "demo/"}), "technology.html CTA", "missing evaluator CTA")
    validator.require(has_link("read the technical architecture", {"/spine.html", "spine.html"}), "technology.html CTA", "missing architecture CTA")
    validator.require(has_link("request a technical evaluation", {"#contact", f"mailto:{APPROVED_CONTACT_EMAIL}?subject=ByteCore%20technical%20evaluation"}), "technology.html CTA", "missing technical evaluation CTA")
    validator.require(has_link("discuss oem / embedded integration", {"#contact"}), "technology.html CTA", "missing OEM/embedded CTA")
    hrefs = {attrs.get("href") for attrs, _ in inspector.anchors}
    validator.require("/spine.html" in hrefs and "/bytecore-deterministic-governance-spine.html" in hrefs, "technology.html architecture", "must link both preserved technical-depth pages")

    if scenarios is not None:
        expected_cards = list(EXPECTED_SCENARIOS)
        actual_cards: list[tuple[str, str, str]] = []
        for attrs, text in inspector.outcome_cards:
            actual_cards.append((attrs.get("data-scenario", ""), attrs.get("data-disposition", ""), _normal_text(text).lower()))
        validator.require(len(actual_cards) == 7, "technology.html outcomes", "must contain exactly seven static outcome cards")
        for index, expected in enumerate(expected_cards):
            if index >= len(actual_cards):
                break
            scenario_id, disposition, card_text = actual_cards[index]
            validator.require((scenario_id, disposition) == expected[:2], "technology.html outcomes", f"card {index + 1} differs from canonical identity")
            validator.require(disposition.lower() in card_text, "technology.html outcomes", f"card {scenario_id} lacks disposition text")
            validator.require(expected[2].replace("-", " ") in card_text, "technology.html outcomes", f"card {scenario_id} cause differs from canonical data")



def validate_teaser(validator: SiteValidator, page: str, inspector: HTMLInspector) -> None:
    """Qualify the public cut, accessible controls, captions and script-free action."""
    players = inspector.players
    controls, elements = players[0] if len(players) == 1 else ({}, [])
    validator.require(
        len(players) == 1 and {"controls", "playsinline"} <= controls.keys()
        and controls.get("preload") == "none" and "autoplay" not in controls,
        page, "public film must play on demand with native controls",
    )
    validator.require(
        any(tag == "source" and attrs.get("src", "").lstrip("/") == "assets/road-one-teaser.mp4"
            and attrs.get("type") == "video/mp4" for tag, attrs in elements)
        and any(tag == "track" and attrs.get("src", "").lstrip("/") == "assets/teaser-en.vtt"
                and attrs.get("kind") == "captions" and attrs.get("srclang") == "en" for tag, attrs in elements),
        page, "teaser requires the approved movie and English captions",
    )
    links = {(attrs.get("href", "").lstrip("/"), _normal_text(label).lower())
             for attrs, label in inspector.anchors if "data-watch" in attrs}
    for attrs, _ in inspector.anchors:
        if "data-watch" in attrs:
            validator.require(bool(attrs.get("aria-describedby")), page, "teaser action must identify its disclosure")
    fallback = "lantern-roads.html#film" if page == "index.html" else "assets/road-one-teaser.mp4"
    validator.require((fallback, "watch the teaser") in links, page, "missing player link with working no-JavaScript fallback")


def validate_studio(validator: SiteValidator) -> None:
    for relative, digest in STUDIO_MEDIA_SHA256.items():
        data = validator.read_bytes(relative)
        if data is not None:
            validator.require(hashlib.sha256(data).hexdigest() == digest, relative, "studio media SHA-256 differs")

    for page in sorted(STUDIO_PAGES):
        inspector = validator.html.get(page)
        if inspector is None:
            continue
        source = (validator.read_text(page) or "").lower()
        for phrase in ("private studio", "private project note", "private review", "project-note.html"):
            validator.require(phrase not in source, page, "contains private-review material")
        script_paths = [attrs["src"].lstrip("/") for attrs, _ in inspector.scripts if attrs.get("src")]
        allowed = ["assets/studio.js"] if page in STUDIO_PLAYER_PAGES else []
        validator.require(script_paths == allowed, page, "unexpected studio script inventory")
        validator.require(
            not any("noindex" in value.lower() for value in inspector.meta.get("robots", [])),
            page, "public pages must remain indexable",
        )
        if page in STUDIO_PLAYER_PAGES:
            validate_teaser(validator, page, inspector)

    home = validator.html.get("index.html")
    if home:
        text = _normal_text(" ".join(home.visible_text)).lower()
        for phrase in ("entertainment & software studio", "ember wayfinder", "ai game master",
                       "the lantern roads", "human game masters", "in development"):
            validator.require(phrase in text, "studio home", f"missing studio or product description: {phrase}")
        heading = [(level, _normal_text(title)) for level, title in home.headings if level == 1]
        validator.require(heading == [(1, "Original adventures. A new way to play.")], "studio home", "studio headline differs")
        legacy_ids = {"meet-ember", "wayfinder", "lantern-roads", "studio", "contact", "authority", "proof", "architecture"}
        validator.require(legacy_ids <= set(home.ids), "studio home", "must retain existing homepage bookmarks")
        hrefs = {attrs.get("href", "").lstrip("/") for attrs, _ in home.anchors}
        validator.require({"wayfinder.html", "lantern-roads.html", "studio.html", "technology.html"} <= hrefs,
                          "studio home", "missing studio or research navigation")
        hero, elements = home.sections.get("hero-title", ("", []))
        images = [attrs for tag, attrs in elements if tag == "img" and attrs.get("src", "").endswith("hearthcross.webp")]
        validator.require(len(images) == 1 and bool(images[0].get("alt", "").strip()),
                          "studio home", "hero must use the Hearthcross artwork with meaningful alt text")
        validator.require("dramatized" in hero.lower() and "not a gameplay recording" in hero.lower(),
                          "studio home", "teaser disclosure must appear in the opening section")

    wayfinder = validator.html.get("wayfinder.html")
    if wayfinder:
        visible = _normal_text(" ".join(wayfinder.visible_text)).lower()
        validator.require("ai game master" in visible and "in development" in visible,
                          "wayfinder.html", "missing required development boundary")
        invitation, _ = wayfinder.sections.get("meet-ember", ("", []))
        validator.require(
            any(tag == "section" and attrs.get("id") == "meet-ember" and
                attrs.get("aria-labelledby") in wayfinder.ids and attrs.get("tabindex") == "-1"
                for tag, attrs in wayfinder.elements)
            and any(attrs.get("href") == "#meet-ember" and _normal_text(label) == "Meet Ember"
                    for attrs, label in wayfinder.anchors)
            and "Pull up a chair." in invitation and "What did you have in mind?" in invitation,
            "wayfinder.html", "must retain the accessible Meet Ember section and its invitation",
        )

    roads = validator.html.get("lantern-roads.html")
    if roads:
        scene, elements = roads.sections.get("crossing", ("", []))
        validator.require(
            "I paid that ferryman this morning" in scene and scene.endswith("What do you do?")
            and all(tag not in {"a", "button", "details", "input", "select", "textarea"} for tag, _ in elements),
            "lantern-roads.html", "the ferry scene must end on its open question without preset choices",
        )
    for relative, (width, height, digest) in EXPECTED_EMBER_PNGS.items():
        data = validator.read_bytes(relative)
        if data is not None:
            validator.require(data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24 and (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (width, height), relative, "Ember asset format or dimensions differ")
            validator.require(hashlib.sha256(data).hexdigest() == digest, relative, "Ember asset SHA-256 differs")
    for relative, width, height, digest in (
        ("assets/wayfinder-road.png", 1440, 900, "f90193febf50c8e2dd91efcaacec62ca6c2734f27b84a29b92bc456da6ef0cd9"),
        ("assets/brand/wayfinder-teaser-card.png", 1200, 630, "28df27e31afc6255202161cdfb0aa2e7469ec75fec2a986a2555176f0a281eea"),
    ):
        data = validator.read_bytes(relative)
        if data is not None:
            validator.require(data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24 and (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (width, height), relative, "teaser asset format or dimensions differ")
            validator.require(hashlib.sha256(data).hexdigest() == digest, relative, "teaser asset SHA-256 differs")

def validate_brand_identity(validator: SiteValidator) -> None:
    for relative, (width, height, expected_hash) in EXPECTED_BRAND_PNGS.items():
        value = validator.read_bytes(relative)
        if value is None:
            continue
        validator.require(
            value.startswith(b"\x89PNG\r\n\x1a\n") and len(value) >= 24,
            relative,
            "must be a valid PNG asset",
        )
        if len(value) >= 24 and value.startswith(b"\x89PNG\r\n\x1a\n"):
            actual_width = int.from_bytes(value[16:20], "big")
            actual_height = int.from_bytes(value[20:24], "big")
            validator.require(
                (actual_width, actual_height) == (width, height),
                relative,
                f"must remain {width}x{height}",
            )
        actual_hash = hashlib.sha256(value).hexdigest()
        validator.require(actual_hash == expected_hash, relative, "SHA-256 differs from the approved brand asset")

    social_path, social_width, social_height, social_hash = EXPECTED_SOCIAL_CARD
    social_card = validator.read_bytes(social_path)
    if social_card is not None:
        validator.require(
            social_card.startswith(b"\x89PNG\r\n\x1a\n") and len(social_card) >= 24,
            social_path,
            "must be a valid PNG asset",
        )
        if len(social_card) >= 24 and social_card.startswith(b"\x89PNG\r\n\x1a\n"):
            validator.require(
                (
                    int.from_bytes(social_card[16:20], "big"),
                    int.from_bytes(social_card[20:24], "big"),
                )
                == (social_width, social_height),
                social_path,
                f"must remain {social_width}x{social_height}",
            )
        validator.require(
            hashlib.sha256(social_card).hexdigest() == social_hash,
            social_path,
            "SHA-256 differs from the approved social card",
        )

    favicon = validator.read_bytes("favicon.ico")
    if favicon is not None:
        validator.require(
            favicon.startswith(b"\x00\x00\x01\x00") and len(favicon) >= 6,
            "favicon.ico",
            "must be an ICO file",
        )
        icon_sizes: set[tuple[int, int]] = set()
        if favicon.startswith(b"\x00\x00\x01\x00") and len(favicon) >= 6:
            entry_count = int.from_bytes(favicon[4:6], "little")
            validator.require(entry_count >= 2, "favicon.ico", "must contain at least two icon entries")
            for index in range(entry_count):
                start = 6 + index * 16
                if start + 16 > len(favicon):
                    validator.fail("favicon.ico", "contains a truncated icon directory")
                    break
                width = favicon[start] or 256
                height = favicon[start + 1] or 256
                icon_sizes.add((width, height))
        validator.require({(16, 16), (32, 32)} <= icon_sizes, "favicon.ico", "must embed 16x16 and 32x32 icons")
        validator.require(
            hashlib.sha256(favicon).hexdigest() == EXPECTED_FAVICON_SHA256,
            "favicon.ico",
            "SHA-256 differs from the approved brand asset",
        )

    manifest_text = validator.read_text("site.webmanifest")
    if manifest_text is not None:
        try:
            manifest = json.loads(manifest_text, object_pairs_hook=_json_pairs)
        except (json.JSONDecodeError, ValidationError) as exc:
            validator.fail("site.webmanifest", f"malformed web manifest ({exc})")
        else:
            expected_icons = [
                {
                    "purpose": "any",
                    "sizes": "192x192",
                    "src": "/assets/brand/icon-192.png",
                    "type": "image/png",
                },
                {
                    "purpose": "any",
                    "sizes": "512x512",
                    "src": "/assets/brand/icon-512.png",
                    "type": "image/png",
                },
            ]
            validator.require(isinstance(manifest, dict), "site.webmanifest", "must contain one object")
            if isinstance(manifest, dict):
                validator.require(manifest.get("name") == "ByteCore Media LLC", "site.webmanifest", "name must be ByteCore Media LLC")
                validator.require(manifest.get("short_name") == "ByteCore", "site.webmanifest", "short_name must be ByteCore")
                validator.require(manifest.get("icons") == expected_icons, "site.webmanifest", "icon inventory differs from the approved brand assets")

    expected_links = {
        ("icon", "/favicon.ico"),
        ("icon", "/assets/brand/icon-32.png"),
        ("apple-touch-icon", "/assets/brand/apple-touch-icon.png"),
        ("manifest", "/site.webmanifest"),
    }
    for relative in EXPECTED_CANONICALS:
        inspector = validator.html.get(relative)
        if inspector is None:
            continue
        links = {
            (attrs.get("rel", "").lower(), reference)
            for tag, attribute, reference, attrs in inspector.references
            if tag == "link" and attribute == "href"
        }
        validator.require(
            expected_links <= links,
            relative,
            "must reference the approved favicon, PNG favicon, Apple touch icon, and web manifest",
        )

    for relative in ("assets/site.css", "index.html", "spine.html"):
        content = validator.read_text(relative)
        if content is not None:
            validator.require("brand-mark" not in content, relative, "obsolete CSS placeholder mark is prohibited")


def validate_metadata(validator: SiteValidator) -> None:
    social_url = f"{EXPECTED_ORIGIN}/assets/brand/bytecore-social-card.png"
    social_alt = "ByteCore Media deterministic admission control for AI decisions and agent actions."
    home_social_url = f"{EXPECTED_ORIGIN}/assets/brand/ember-social-card.png"
    home_social_alt = "Ember with copper hair, freckles, vivid green eyes and a warm smile. In development. Concept art, not gameplay."
    homepage = validator.html.get("index.html")
    if homepage:
        for key in (
            "og:type",
            "og:site_name",
            "og:title",
            "og:description",
            "og:url",
            "og:image",
            "og:image:width",
            "og:image:height",
            "og:image:alt",
            "twitter:card",
            "twitter:title",
            "twitter:description",
            "twitter:image",
            "twitter:image:alt",
        ):
            validator.require(len(homepage.meta.get(key, [])) == 1, "index.html metadata", f"missing or duplicate {key}")
        validator.require(homepage.meta.get("og:url") == [f"{EXPECTED_ORIGIN}/"], "index.html metadata", "og:url must be canonical")
        validator.require(homepage.meta.get("og:type") == ["website"], "index.html metadata", "og:type must be website")
        validator.require(homepage.meta.get("og:site_name") == ["ByteCore Media LLC"], "index.html metadata", "og:site_name must identify ByteCore Media LLC")
        validator.require(homepage.meta.get("og:image") == [home_social_url], "index.html metadata", "og:image must reference the approved social card")
        validator.require(homepage.meta.get("og:image:width") == ["1731"], "index.html metadata", "og:image width must match the approved social card")
        validator.require(homepage.meta.get("og:image:height") == ["909"], "index.html metadata", "og:image height must match the approved social card")
        validator.require(homepage.meta.get("og:image:alt") == [home_social_alt], "index.html metadata", "og:image alt must be bounded and factual")
        validator.require(homepage.meta.get("twitter:card") == ["summary_large_image"], "index.html metadata", "twitter card must use the approved social card")
        validator.require(homepage.meta.get("twitter:title") == homepage.meta.get("og:title"), "index.html metadata", "twitter title must match the Open Graph title")
        validator.require(homepage.meta.get("twitter:description") == homepage.meta.get("og:description"), "index.html metadata", "twitter description must match the Open Graph description")
        validator.require(homepage.meta.get("twitter:image") == [home_social_url], "index.html metadata", "twitter image must reference the approved social card")
        validator.require(homepage.meta.get("twitter:image:alt") == [home_social_alt], "index.html metadata", "twitter image alt must be bounded and factual")
        json_ld = [content for attrs, content in homepage.scripts if attrs.get("type") == "application/ld+json"]
        validator.require(len(json_ld) == 1, "index.html metadata", "must contain one JSON-LD document")
        if len(json_ld) == 1:
            try:
                document = json.loads(json_ld[0], object_pairs_hook=_json_pairs, parse_constant=_json_number_rejected)
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                validator.fail("index.html metadata", f"JSON-LD is malformed ({exc})")
            else:
                validator.require(isinstance(document, dict) and document.get("@context") == "https://schema.org", "index.html metadata", "JSON-LD context must be schema.org")
                graph = document.get("@graph", []) if isinstance(document, dict) else []
                types = {item.get("@type") for item in graph if isinstance(item, dict)} if isinstance(graph, list) else set()
                validator.require(types == {"Organization", "WebSite"}, "index.html metadata", "JSON-LD must contain only Organization and WebSite")
                serialized = json.dumps(document, sort_keys=True)
                validator.require(APPROVED_CONTACT_EMAIL in serialized and EXPECTED_ORIGIN in serialized, "index.html metadata", "JSON-LD identity is incomplete")
                validator.require("sameAs" not in serialized, "index.html metadata", "unverified external identity links are prohibited")
                organization = next((item for item in graph if isinstance(item, dict) and item.get("@type") == "Organization"), None) if isinstance(graph, list) else None
                validator.require(isinstance(organization, dict) and organization.get("name") == "ByteCore Media LLC", "index.html metadata", "Organization name must be ByteCore Media LLC")
                if isinstance(organization, dict):
                    validator.require(organization.get("logo") == f"{EXPECTED_ORIGIN}/assets/brand/bytecore-icon.png", "index.html metadata", "Organization logo must reference the canonical icon")

    for relative, expected in EXPECTED_CANONICALS.items():
        page_social_url = home_social_url if relative in STUDIO_PAGES else social_url
        page_social_alt = home_social_alt if relative in STUDIO_PAGES else social_alt
        width, height = ("1731", "909")
        if relative == "lantern-roads.html":
            page_social_url = f"{EXPECTED_ORIGIN}/assets/hearthcross.webp"
            page_social_alt = "A lantern hangs in the stone gate of Hearthcross above a sunlit valley."
            width, height = ("1584", "992")
        inspector = validator.html.get(relative)
        if inspector:
            validator.require(inspector.canonicals == [expected], relative, f"canonical URL must be {expected}")
            for key in ("og:type", "og:site_name", "og:title", "og:description", "og:url", "og:image", "og:image:width", "og:image:height", "og:image:alt", "twitter:card", "twitter:title", "twitter:description", "twitter:image", "twitter:image:alt"):
                validator.require(len(inspector.meta.get(key, [])) == 1, relative, f"missing or duplicate {key}")
            validator.require(inspector.meta.get("og:type") == ["website"], relative, "og:type must be website")
            validator.require(inspector.meta.get("og:site_name") == ["ByteCore Media LLC"], relative, "og:site_name must identify ByteCore Media LLC")
            validator.require(inspector.meta.get("og:url") == [expected], relative, "og:url must match the canonical URL")
            validator.require(inspector.meta.get("og:image") == [page_social_url], relative, "og:image must reference the approved social card")
            validator.require(inspector.meta.get("og:image:width") == [width] and inspector.meta.get("og:image:height") == [height], relative, "social image dimensions must match the approved social card")
            validator.require(inspector.meta.get("og:image:alt") == [page_social_alt], relative, "social image alt must be bounded and factual")
            validator.require(inspector.meta.get("twitter:card") == ["summary_large_image"], relative, "twitter card must use the approved social card")
            validator.require(inspector.meta.get("twitter:title") == inspector.meta.get("og:title"), relative, "twitter title must match the Open Graph title")
            validator.require(inspector.meta.get("twitter:description") == inspector.meta.get("og:description"), relative, "twitter description must match the Open Graph description")
            validator.require(inspector.meta.get("twitter:image") == [page_social_url] and inspector.meta.get("twitter:image:alt") == [page_social_alt], relative, "twitter image metadata must reference the approved social card")

    robots = validator.read_text("robots.txt")
    if robots is not None:
        lines = [line.strip() for line in robots.splitlines() if line.strip()]
        validator.require(lines == ["User-agent: *", "Allow: /", f"Sitemap: {EXPECTED_ORIGIN}/sitemap.xml"], "robots.txt", "must contain the bounded public indexing policy")

    sitemap = validator.read_text("sitemap.xml")
    if sitemap is not None:
        try:
            root = ElementTree.fromstring(sitemap)
        except ElementTree.ParseError as exc:
            validator.fail("sitemap.xml", f"malformed XML ({exc})")
        else:
            namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
            validator.require(root.tag == f"{namespace}urlset", "sitemap.xml", "unexpected root namespace")
            locations = {element.text or "" for element in root.findall(f"{namespace}url/{namespace}loc")}
            validator.require(locations == EXPECTED_SITEMAP_URLS, "sitemap.xml", "public URL inventory differs")
            for location in locations:
                path = urlsplit(location).path
                target = _resolve_site_path(validator.root, "sitemap.xml", path)
                validator.require(target is not None and target.is_file(), "sitemap.xml", f"URL target does not exist: {location}")


def validate_public_content(validator: SiteValidator) -> None:
    all_files: list[Path] = []
    public_paths: list[Path] = []
    for path in _iter_workspace_paths(validator.root):
        if not path.is_file() or path.is_symlink():
            continue
        all_files.append(path)
        relative = path.relative_to(validator.root)
        if relative.parts and relative.parts[0] in {"scripts", "tests", ".github"}:
            continue
        if path.suffix.lower() in PUBLIC_TEXT_SUFFIXES or path.name in {"CNAME", "robots.txt"}:
            public_paths.append(path)

    secret_patterns = (
        rb"\bgh[pousr]_[A-Za-z0-9]{8,}",
        rb"\bgithub_pat_[A-Za-z0-9_]{8,}",
        rb"\bsk-[A-Za-z0-9_-]{8,}",
        rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
        rb"\bxox[baprs]-[A-Za-z0-9-]{8,}\b",
        rb"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{8,}\b",
        rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        rb"\beyJ[A-Za-z0-9_-]{5,}\.eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{4,}\b",
    )
    for path in all_files:
        value = path.read_bytes()
        relative = path.relative_to(validator.root).as_posix()
        for pattern in secret_patterns:
            validator.require(
                not re.search(pattern, value, flags=re.IGNORECASE),
                relative,
                "contains secret-like material",
            )

    sensitive_patterns = (
        r"raw[_\s-]*prompt",
        r"system[_\s-]*prompt\s*[:=]",
        r"developer[_\s-]*prompt\s*[:=]",
        r"hidden[_\s-]*reasoning",
        r"chain[_\s-]*of[_\s-]*thought",
        r"provider[_\s-]*(?:body|response)\s*[:=]",
        r"raw[_\s-]*candidate[_\s-]*(?:content|text)",
        r"authorization[_\s-]*header",
        r"private[_\s-]*key\s*[:=]",
    )
    prohibited_marketing = (
        r"\bproduction[- ]ready\b",
        r"\bready for production\b",
        r"\bdeployed in production\b",
        r"\b(?:guarantees?|ensures?) compliance\b",
        r"\bcertified compliant\b",
        r"\btrusted by\b",
        r"\bour customers\b",
        r"\bpricing\b",
        r"\$\s*\d",
    )
    emails: set[str] = set()
    for path in public_paths:
        relative = path.relative_to(validator.root).as_posix()
        value = path.read_bytes()
        try:
            text = value.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            validator.fail(relative, "public text must be strict UTF-8")
            continue
        lowered = text.lower()
        validator.require(
            "file://" not in lowered
            and not re.search(r"(?:^|[^a-z])[a-z]:[\\/]", lowered),
            relative,
            "contains an absolute host path",
        )
        validator.require(not any(fragment in lowered for fragment in ("/home/", "/users/", "\\\\users\\")), relative, "contains an absolute host path")
        validator.require(not re.search(r"https?://(?:www\.)?github\.com/bytecoremedia(?:/|$)", lowered), relative, "contains a private repository URL")
        validator.require("patent" not in lowered, relative, "patent material is prohibited")
        for pattern in sensitive_patterns:
            validator.require(not re.search(pattern, lowered), relative, "contains prohibited prompt, provider, reasoning, or candidate material")
        for pattern in prohibited_marketing:
            validator.require(not re.search(pattern, lowered), relative, "contains prohibited unverified commercial or production claim")
        validator.require(not any(token in lowered for token in ("google-analytics", "gtag(", "fbq(", "mixpanel", "hotjar", "segment.io")), relative, "analytics or tracking code is prohibited")
        if not relative.startswith("demo/"):
            emails.update(match.lower() for match in re.findall(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, flags=re.IGNORECASE))
    validator.require(OBSOLETE_CONTACT_EMAIL not in emails, "public content", "obsolete contact email is prohibited")
    validator.require(emails == {APPROVED_CONTACT_EMAIL}, "public content", "only the approved contact email may appear")


def validate_standard_library_and_workflow(validator: SiteValidator) -> None:
    for relative in ("scripts/validate_site.py", "tests/test_validate_site.py"):
        text = validator.read_text(relative)
        if text is None:
            continue
        try:
            tree = ast.parse(text, filename=relative)
        except SyntaxError as exc:
            validator.fail(relative, f"Python syntax error ({exc})")
            continue
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        allowed = set(sys.stdlib_module_names) | {"__future__", "scripts"}
        validator.require(imported <= allowed, relative, f"non-standard-library imports found: {sorted(imported - allowed)}")

    workflow = validator.read_text(".github/workflows/validate.yml")
    if workflow is None:
        return
    workflow_bytes = validator.read_bytes(".github/workflows/validate.yml")
    if workflow_bytes is not None:
        workflow_digest = hashlib.sha256(workflow_bytes).hexdigest()
        validator.require(
            workflow_digest == EXPECTED_WORKFLOW_SHA256,
            "validate workflow",
            "must match the exact approved byte identity",
        )
    uses = set(re.findall(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", workflow, flags=re.MULTILINE))
    validator.require(uses == ALLOWED_ACTIONS, "validate workflow", "must use only the two approved immutable action pins")
    validator.require(all(re.search(r"@[0-9a-f]{40}$", item) for item in uses), "validate workflow", "every action must use a 40-hex commit")
    validator.require("runs-on: ubuntu-24.04" in workflow, "validate workflow", "runner must be pinned to ubuntu-24.04")
    validator.require(re.search(r"permissions:\s*\n\s+contents:\s*read", workflow) is not None, "validate workflow", "permissions must be contents: read")
    validator.require('python-version: ["3.11", "3.14"]' in workflow, "validate workflow", "matrix must be exactly Python 3.11 and 3.14")
    validator.require("persist-credentials: false" in workflow, "validate workflow", "checkout credentials must not persist")
    validator.require("python -B -m unittest discover" in workflow, "validate workflow", "must run mutation tests")
    validator.require("python -B scripts/validate_site.py" in workflow, "validate workflow", "must run the site validator")
    validator.require(all(trigger in workflow for trigger in ("pull_request:", "push:", "workflow_dispatch:")), "validate workflow", "must validate PRs, pushes, and manual runs")
    lowered = workflow.lower()
    for forbidden in ("pull_request_target", "secrets.", "deploy", "release", "configure-pages", "upload-pages", "pages:", "id-token: write", "npm ", "pip install", "curl ", "wget "):
        validator.require(forbidden not in lowered, "validate workflow", f"prohibited workflow behavior: {forbidden}")


def validate_site(root: Path) -> list[str]:
    """Return every deterministic validation failure for ``root``."""

    validator = SiteValidator(root)
    validate_inventory(validator)
    validate_cname_and_line_endings(validator)
    scenarios = validate_demo(validator)
    parse_html(validator)
    validate_references(validator)
    validate_css_and_accessibility(validator)
    validate_javascript(validator)
    validate_demo_html_binding(validator, scenarios)
    validate_technology_page(validator, scenarios)
    validate_studio(validator)
    validate_brand_identity(validator)
    validate_metadata(validator)
    validate_public_content(validator)
    validate_standard_library_and_workflow(validator)
    return sorted(set(validator.errors))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="site root (defaults to the repository containing this script)",
    )
    arguments = parser.parse_args(argv)
    errors = validate_site(arguments.root)
    if errors:
        print(f"Site validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(
        "Site validation passed: exact CNAME; accepted six-file, seven-scenario "
        "demo; static links, metadata, accessibility, responsive, public-content, "
        "and CI boundaries verified."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
