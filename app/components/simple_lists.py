"""Simple bullet-list sections: patents, awards, achievements, languages.

These sections share one shape — a heading followed by short bullets —
so they share one base implementation with a per-section line formatter.
"""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import BULLET_GLYPH, add_hyperlink, add_styled_run
from app.schemas.enums import SectionKey
from app.schemas.resume import Award, LanguageEntry, Patent, Resume
from app.styles.stylesheet import STYLE_NAMES

PATENT_LINK_TEXT = "link"


class _BulletListComponent(SectionComponent):
    """Shared machinery for bullet-only sections."""

    def _lines(self, resume: Resume) -> list[tuple[str, str | None]]:
        """(text, optional_url) pairs, one per bullet."""
        raise NotImplementedError

    def applies(self, resume: Resume) -> bool:
        return bool(self._lines(resume))

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        return [self._line_block(text, url, ctx) for text, url in self._lines(resume)]

    def _line_block(self, text: str, url: str | None, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        bullet_width = self.bullet_width_in(sheet)
        full_text = text + (" | link" if url else "")
        height = ctx.measurer.paragraph_height_pt(
            full_text, sheet.bullet, bullet_width, sheet.spacing.bullet
        )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            paragraph = context.add_paragraph(STYLE_NAMES["bullet"])
            paragraph.paragraph_format.keep_together = True
            add_styled_run(paragraph, f"{BULLET_GLYPH}\t", csheet.bullet)
            add_styled_run(paragraph, text, csheet.bullet)
            if url:
                add_styled_run(paragraph, " | ", csheet.bullet)
                add_hyperlink(paragraph, PATENT_LINK_TEXT, url, csheet.hyperlink)

        return Block(render=_render, estimated_height_pt=height)


class PatentsComponent(_BulletListComponent):
    """Renders the patents section."""

    section_key: ClassVar[SectionKey] = SectionKey.PATENTS
    title: ClassVar[str] = "Patents"

    def _lines(self, resume: Resume) -> list[tuple[str, str | None]]:
        def line(patent: Patent) -> str:
            parts = [patent.title]
            if patent.number:
                parts.append(f"Patent No. {patent.number}")
            if patent.year:
                parts.append(patent.year)
            return " | ".join(parts)

        return [(line(p), str(p.url) if p.url else None) for p in (resume.patents or [])]


class AwardsComponent(_BulletListComponent):
    """Renders the awards section."""

    section_key: ClassVar[SectionKey] = SectionKey.AWARDS
    title: ClassVar[str] = "Awards"

    def _lines(self, resume: Resume) -> list[tuple[str, str | None]]:
        def line(award: Award) -> str:
            parts = [award.title]
            if award.issuer:
                parts.append(award.issuer)
            if award.year:
                parts.append(award.year)
            text = " | ".join(parts)
            if award.description:
                text = f"{text} — {award.description}"
            return text

        return [(line(a), None) for a in (resume.awards or [])]


class AchievementsComponent(_BulletListComponent):
    """Renders the achievements section."""

    section_key: ClassVar[SectionKey] = SectionKey.ACHIEVEMENTS
    title: ClassVar[str] = "Achievements"

    def _lines(self, resume: Resume) -> list[tuple[str, str | None]]:
        return [(a.description, None) for a in (resume.achievements or [])]


class LanguagesComponent(_BulletListComponent):
    """Renders the languages section as a single comma-joined line."""

    section_key: ClassVar[SectionKey] = SectionKey.LANGUAGES
    title: ClassVar[str] = "Languages"

    def _lines(self, resume: Resume) -> list[tuple[str, str | None]]:
        entries: list[LanguageEntry] = resume.languages or []
        if not entries:
            return []

        def fmt(entry: LanguageEntry) -> str:
            return f"{entry.name} ({entry.proficiency})" if entry.proficiency else entry.name

        return [(", ".join(fmt(entry) for entry in entries), None)]
