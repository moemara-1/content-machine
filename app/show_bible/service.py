from __future__ import annotations

from typing import Any

from app.models.common import ContentMode
from app.models.project import ContentProject
from app.models.show import ShowBible
from app.projects.service import ProjectService
from app.storage.repositories import ShowRepository


class ShowBibleService:
    def __init__(self, project_service: ProjectService, legacy_repository: ShowRepository | None = None) -> None:
        self.project_service = project_service
        self.legacy_repository = legacy_repository

    def create_show(
        self,
        *,
        title: str = "AI Wars",
        preset_id: str | None = "ai_wars",
        bootstrap_sample: bool = True,
        overrides: dict[str, Any] | None = None,
    ) -> ShowBible:
        project = self.project_service.create_project(
            name=title,
            content_mode=ContentMode.FICTIONAL_SERIES,
            preset_id=preset_id,
            bootstrap_sample=bootstrap_sample,
        )
        show = self._normalize_show(project)
        if overrides:
            show = show.model_copy(update=overrides)
        project.config.show_bible = show
        self.project_service.save_project(project)
        return show

    def save_show(self, show: ShowBible) -> ShowBible:
        project = self._find_project(show.show_id)
        if project:
            normalized = show.model_copy(update={"show_id": project.project_id, "title": project.name})
            project.config.show_bible = normalized
            self.project_service.save_project(project)
            return normalized
        if self.legacy_repository:
            return self.legacy_repository.save(show)
        raise ValueError(f"Show {show.show_id} is not backed by a fictional-series project")

    def get_show(self, show_id: str) -> ShowBible | None:
        project = self._find_project(show_id)
        if project:
            return self._normalize_show(project)
        if self.legacy_repository:
            return self.legacy_repository.get(show_id)
        return None

    def list_shows(self) -> list[ShowBible]:
        shows = [
            self._normalize_show(project)
            for project in self.project_service.list_projects()
            if project.content_mode == ContentMode.FICTIONAL_SERIES and project.show_bible
        ]
        if self.legacy_repository:
            shows.extend(self.legacy_repository.list())
        return shows

    def get_project(self, show_id: str) -> ContentProject | None:
        return self._find_project(show_id)

    def _find_project(self, show_id: str) -> ContentProject | None:
        direct = self.project_service.get_project(show_id)
        if direct and direct.content_mode == ContentMode.FICTIONAL_SERIES and direct.show_bible:
            return direct
        for project in self.project_service.list_projects():
            if (
                project.content_mode == ContentMode.FICTIONAL_SERIES
                and project.show_bible
                and project.show_bible.show_id == show_id
            ):
                return project
        return None

    def _normalize_show(self, project: ContentProject) -> ShowBible:
        if not project.show_bible:
            raise ValueError(f"Project {project.project_id} does not expose a show bible")
        return project.show_bible.model_copy(update={"show_id": project.project_id, "title": project.name})
