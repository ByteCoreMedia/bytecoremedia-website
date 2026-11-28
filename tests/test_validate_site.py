"""Mutation tests for the fail-closed static-site validator."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.validate_site import EXPECTED_DEMO_FILES, EXPECTED_EMBER_PNGS, validate_site


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class SiteValidatorTests(unittest.TestCase):
    @contextmanager
    def site_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "site"
            shutil.copytree(
                REPOSITORY_ROOT,
                target,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
            yield target

    def assert_failure(self, root: Path, expected_fragment: str) -> None:
        errors = validate_site(root)
        self.assertTrue(errors, "mutated site unexpectedly validated")
        rendered = "\n".join(errors)
        self.assertIn(expected_fragment, rendered)

    def test_current_site_is_the_valid_baseline(self) -> None:
        self.assertEqual(validate_site(REPOSITORY_ROOT), [])

    def mutate_text(self, root: Path, relative: str, before: str, after: str) -> None:
        path = root / relative
        content = path.read_text(encoding="utf-8")
        self.assertIn(before, content, "mutation must target the accepted page")
        path.write_text(content.replace(before, after, 1), encoding="utf-8", newline="\n")

    def test_wayfinder_development_boundary_is_rejected_when_removed(self) -> None:
        with self.site_copy() as root:
            path = root / "wayfinder.html"
            content = path.read_text(encoding="utf-8")
            self.assertIn("AI game master · In development", content)
            path.write_text(content.replace("In development", "Available now").replace("in development", "available now"),
                            encoding="utf-8", newline="\n")
            self.assert_failure(root, "missing required development boundary")

    def test_wayfinder_art_tampering_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "assets" / "wayfinder-road.png"
            path.write_bytes(path.read_bytes() + b"\x00")
            self.assert_failure(root, "teaser asset SHA-256 differs")

    def test_each_ember_asset_is_pinned(self) -> None:
        for relative in EXPECTED_EMBER_PNGS:
            with self.subTest(asset=relative), self.site_copy() as root:
                path = root / relative
                path.write_bytes(path.read_bytes() + b"\x00")
                self.assert_failure(root, "Ember asset SHA-256 differs")

    def test_teaser_disclosure_must_be_visible_in_the_hero(self) -> None:
        with self.site_copy() as root:
            self.mutate_text(root, "index.html", "Not a gameplay recording", "Studio footage")
            self.assert_failure(root, "teaser disclosure must appear in the opening section")

    def test_meet_ember_must_remain_a_named_focusable_section(self) -> None:
        for before, after in [('aria-labelledby="invitation-title"', 'aria-label="Ember"'),
                              ('aria-labelledby="invitation-title" tabindex="-1"', 'aria-labelledby="invitation-title"')]:
            with self.subTest(mutation=before), self.site_copy() as root:
                self.mutate_text(root, "wayfinder.html", before, after)
                self.assert_failure(root, "must retain the accessible Meet Ember section")

    def test_social_mockup_cannot_replace_the_home_hero(self) -> None:
        with self.site_copy() as root:
            self.mutate_text(root, "index.html", 'src="assets/hearthcross.webp"', 'src="/assets/brand/ember-social-card.png"')
            self.assert_failure(root, "hero must use the Hearthcross artwork")

    def test_open_question_cannot_reintroduce_a_menu(self) -> None:
        with self.site_copy() as root:
            self.mutate_text(root, "lantern-roads.html", "What do you do?</p>",
                             'What do you do?</p><details><summary>Select an answer</summary></details>')
            self.assert_failure(root, "without preset choices")

    def test_public_movie_and_caption_bytes_and_bindings_are_required(self) -> None:
        for filename in ("road-one-teaser.mp4", "teaser-en.vtt"):
            with self.subTest(file=filename), self.site_copy() as root:
                with (root / "assets" / filename).open("ab") as stream:
                    stream.write(b"\n")
                self.assert_failure(root, "studio media SHA-256 differs")
        with self.site_copy() as root:
            self.mutate_text(root, "lantern-roads.html", 'kind="captions"', 'kind="metadata"')
            self.assert_failure(root, "approved movie and English captions")

    def test_private_review_page_or_unplayable_fallback_is_rejected(self) -> None:
        with self.site_copy() as root:
            (root / "project-note.html").write_text("<p>Project note</p>", encoding="utf-8")
            self.assert_failure(root, "unexpected file outside the closed public-site inventory")
        with self.site_copy() as root:
            self.mutate_text(root, "index.html", 'href="lantern-roads.html#film"', 'href="#projects"')
            self.assert_failure(root, "missing player link with working no-JavaScript fallback")

    def test_cname_byte_change_is_rejected(self) -> None:
        with self.site_copy() as root:
            (root / "CNAME").write_bytes(b"bytecoremedia.com\n")
            self.assert_failure(root, "CNAME: bytes must remain exactly")

    def test_demo_byte_tampering_is_rejected(self) -> None:
        for relative in EXPECTED_DEMO_FILES:
            with self.subTest(asset=relative), self.site_copy() as root:
                path = root / "demo" / relative
                path.write_bytes(path.read_bytes() + b"\n")
                self.assert_failure(root, "SHA-256 differs from accepted bundle")

    def test_brand_asset_tampering_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "assets" / "brand" / "icon-192.png"
            path.write_bytes(path.read_bytes() + b"\x00")
            self.assert_failure(root, "SHA-256 differs from the approved brand asset")

    def test_missing_canonical_icon_and_wrong_derivative_size_are_rejected(self) -> None:
        with self.site_copy() as root:
            (root / "assets" / "brand" / "bytecore-icon.png").unlink()
            self.assert_failure(root, "missing required file assets/brand/bytecore-icon.png")
        with self.site_copy() as root:
            derivative = root / "assets" / "brand" / "icon-192.png"
            derivative.write_bytes((root / "assets" / "brand" / "icon-32.png").read_bytes())
            self.assert_failure(root, "must remain 192x192")

    def test_social_card_and_social_metadata_are_rejected_when_drifted(self) -> None:
        with self.site_copy() as root:
            card = root / "assets" / "brand" / "bytecore-social-card.png"
            card.write_bytes(card.read_bytes() + b"\x00")
            self.assert_failure(root, "SHA-256 differs from the approved social card")
        with self.site_copy() as root:
            homepage = root / "index.html"
            text = homepage.read_text(encoding="utf-8")
            homepage.write_text(
                text.replace('content="https://bytecoremedia.com/assets/brand/ember-social-card.png"', 'content="https://example.invalid/social.png"', 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "og:image must reference the approved social card")

    def test_missing_favicon_or_obsolete_placeholder_is_rejected(self) -> None:
        with self.site_copy() as root:
            (root / "favicon.ico").unlink()
            self.assert_failure(root, "missing required file favicon.ico")
        with self.site_copy() as root:
            stylesheet = root / "assets" / "site.css"
            stylesheet.write_text(
                stylesheet.read_text(encoding="utf-8") + "\n.brand-mark { display: block; }\n",
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "obsolete CSS placeholder mark is prohibited")

    def test_web_manifest_brand_drift_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "site.webmanifest"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace("icon-512.png", "unapproved-icon.png"),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "icon inventory differs from the approved brand assets")

    def test_noncanonical_scenario_json_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "demo" / "data" / "scenarios.json"
            path.write_bytes(path.read_bytes() + b"\n")
            self.assert_failure(root, "must use exact canonical JSON bytes")

    def test_duplicate_html_id_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "technology.html"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace('id="authority"', 'id="hero-title"', 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "contains duplicate HTML IDs")

    def test_broken_internal_link_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "technology.html"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace('/spine.html', '/missing-spine.html', 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "target does not exist")

    def test_homepage_outcome_drift_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "technology.html"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace('data-disposition="REVIEW"', 'data-disposition="ALLOW"', 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "differs from canonical identity")

    def test_network_and_dynamic_outcome_logic_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "demo" / "assets" / "demo.js"
            path.write_text(
                path.read_text(encoding="utf-8")
                + "\nfetch('https://example.invalid'); const shadow = 'ALLOW';\n",
                encoding="utf-8",
                newline="\n",
            )
            errors = "\n".join(validate_site(root))
            self.assertIn("fetch is limited", errors)
            self.assertIn("second outcome matrix", errors)

    def test_sensitive_public_field_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "README.md"
            path.write_text(
                path.read_text(encoding="utf-8")
                + "\nraw_"
                + "candidate_content: prohibited\n",
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "contains prohibited prompt, provider, reasoning, or candidate material")

    def test_obsolete_contact_email_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / "index.html"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace("kirkjuetten@bytecoremedia.com", "kirk@bytecoremedia.com", 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "obsolete contact email is prohibited")

    def test_unknown_file_and_secret_are_rejected_across_the_workspace(self) -> None:
        with self.site_copy() as root:
            token = ("ghp" + "_" + ("A" * 24)).encode("ascii")
            (root / "leak.env").write_bytes(token)
            errors = "\n".join(validate_site(root))
            self.assertIn("unexpected file outside the closed public-site inventory", errors)
            self.assertIn("contains secret-like material", errors)

    def test_network_capable_html_surfaces_are_rejected(self) -> None:
        mutations = {
            "base": ("<head>", '<head>\n  <base href="/demo/">'),
            "meta-refresh": (
                "<head>",
                '<head>\n  <meta http-equiv="refresh" content="0;url=https://example.invalid/">',
            ),
            "inline-style": (
                '<main id="main-content"',
                '<main style="background-image:url(https://example.invalid/a.png)" id="main-content"',
            ),
            "ping": (
                'href="/demo/"',
                'href="/demo/" ping="https://example.invalid/audit"',
            ),
        }
        for name, (before, after) in mutations.items():
            with self.subTest(name=name), self.site_copy() as root:
                path = root / "technology.html"
                text = path.read_text(encoding="utf-8")
                self.assertIn(before, text)
                path.write_text(
                    text.replace(before, after, 1),
                    encoding="utf-8",
                    newline="\n",
                )
                self.assert_failure(root, "network-capable HTML surfaces are prohibited")

    def test_computed_network_access_cannot_bypass_javascript_identity(self) -> None:
        with self.site_copy() as root:
            path = root / "demo" / "assets" / "demo.js"
            path.write_text(
                path.read_text(encoding="utf-8")
                + '\nwindow["fetch"]("https://example.invalid/");\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "exact approved path and byte identity")

    def test_backend_artifact_is_rejected(self) -> None:
        with self.site_copy() as root:
            (root / "server.py").write_text("pass\n", encoding="utf-8", newline="\n")
            self.assert_failure(root, "only the standard-library validator and its tests may be Python")

    def test_unpinned_workflow_action_is_rejected(self) -> None:
        with self.site_copy() as root:
            path = root / ".github" / "workflows" / "validate.yml"
            text = path.read_text(encoding="utf-8")
            path.write_text(
                text.replace(
                    "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                    "actions/checkout@v6",
                ),
                encoding="utf-8",
                newline="\n",
            )
            self.assert_failure(root, "approved immutable action pins")

    def test_any_workflow_behavior_drift_is_rejected(self) -> None:
        mutations = {
            "extra-step": (
                "      - name: Validate public site\n        run: python -B scripts/validate_site.py",
                "      - name: Validate public site\n        run: python -B scripts/validate_site.py\n"
                "      - name: Unapproved behavior\n        run: python -c \"print('extra')\"",
            ),
            "comment-shadow": (
                'python-version: ["3.11", "3.14"]',
                'python-version: ["3.12"] # python-version: ["3.11", "3.14"]',
            ),
            "failure-mask": (
                "run: python -B scripts/validate_site.py",
                "run: python -B scripts/validate_site.py || true",
            ),
            "permission-escalation": ("contents: read", "contents: write"),
        }
        for name, (before, after) in mutations.items():
            with self.subTest(name=name), self.site_copy() as root:
                path = root / ".github" / "workflows" / "validate.yml"
                text = path.read_text(encoding="utf-8")
                self.assertIn(before, text)
                path.write_text(
                    text.replace(before, after, 1),
                    encoding="utf-8",
                    newline="\n",
                )
                self.assert_failure(root, "exact approved byte identity")


if __name__ == "__main__":
    unittest.main()
