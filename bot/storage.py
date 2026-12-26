"""Temporary files: upload/YouTube jobs, private download links and their clean-up."""
import re
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from .media import MediaInfo

JOB_TTL = 30 * 60


class TempFiles:
    """Creates and deletes one randomly named folder per job."""

    def __init__(self, root: Path):
        self.root = root
        self._pending: set[Path] = set()

    def clear(self) -> None:
        """Remove job folders left over from a previous run."""
        self.root.mkdir(parents=True, exist_ok=True)
        for folder in self.root.iterdir():
            if folder.is_dir() and re.fullmatch(r"[0-9a-f]{32}", folder.name):
                self.discard(folder)

    def new_folder(self) -> Path:
        folder = self.root / secrets.token_hex(16)
        folder.mkdir(parents=True)
        return folder

    def discard(self, folder: Path) -> None:
        shutil.rmtree(folder, ignore_errors=True)
        # Windows cannot delete a file that is being downloaded: retry later.
        if folder.exists():
            self._pending.add(folder)
        else:
            self._pending.discard(folder)

    def retry(self) -> None:
        for folder in list(self._pending):
            self.discard(folder)


@dataclass
class Job:
    id: str
    user_id: int
    folder: Path
    title: str
    origin: str = "upload"  # "upload" | "youtube"
    video_id: str = ""
    sizes: dict[str, int] = field(default_factory=dict)
    info: MediaInfo | None = None
    quality: str = ""
    output: Path | None = None
    busy: bool = True
    touched: float = field(default_factory=lambda: time.monotonic())

    @property
    def source(self) -> Path:
        return self.folder / "input"


class Jobs:
    """At most one active job per user."""

    def __init__(self, files: TempFiles, ttl: float = JOB_TTL):
        self._files = files
        self._ttl = ttl
        self._by_user: dict[int, Job] = {}

    def create(self, user_id: int, title: str) -> Job | None:
        """Replace the user's idle job for an uploaded file. Return None while busy."""
        old = self._by_user.get(user_id)
        if old:
            if old.busy:
                return None
            self.drop(old)
        job = Job(secrets.token_hex(6), user_id, self._files.new_folder(), title, origin="upload")
        self._by_user[user_id] = job
        return job

    def create_youtube(
        self,
        user_id: int,
        video_id: str,
        title: str,
        sizes: dict[str, int] | None = None,
    ) -> Job | None:
        """Replace the user's idle job for a YouTube video. Return None while busy."""
        old = self._by_user.get(user_id)
        if old:
            if old.busy:
                return None
            self.drop(old)
        job = Job(
            secrets.token_hex(6),
            user_id,
            self._files.new_folder(),
            title,
            origin="youtube",
            video_id=video_id,
            sizes=dict(sizes or {}),
            busy=False,
        )
        self._by_user[user_id] = job
        return job

    def get(self, job_id: str, user_id: int) -> Job | None:
        job = self._by_user.get(user_id)
        if not job or job.id != job_id or self._expired(job):
            return None
        job.touched = time.monotonic()
        return job

    def done(self, job: Job) -> None:
        """Work finished: the user now gets the full waiting time to choose."""
        job.busy = False
        job.touched = time.monotonic()

    def release(self, job: Job) -> None:
        """Forget the job but keep its files (a download link owns them now)."""
        if self._by_user.get(job.user_id) is job:
            del self._by_user[job.user_id]

    def drop(self, job: Job) -> None:
        self.release(job)
        self._files.discard(job.folder)

    def _expired(self, job: Job) -> bool:
        return not job.busy and time.monotonic() - job.touched >= self._ttl

    def sweep(self) -> None:
        for job in list(self._by_user.values()):
            if self._expired(job):
                self.drop(job)


@dataclass(frozen=True)
class Link:
    path: Path
    filename: str
    expires: float


class Links:
    """Random token -> file. Kept in memory only, so a restart ends every link."""

    def __init__(self, files: TempFiles, ttl: float):
        self._files = files
        self._ttl = ttl
        self._links: dict[str, Link] = {}

    @property
    def root(self) -> Path:
        return self._files.root

    def create(self, path: Path, filename: str) -> str:
        token = secrets.token_urlsafe(32)
        self._links[token] = Link(path, filename, time.monotonic() + self._ttl)
        return token

    def resolve(self, token: str) -> Link | None:
        link = self._links.get(token)
        return link if link and time.monotonic() < link.expires else None

    def sweep(self) -> None:
        now = time.monotonic()
        for token, link in list(self._links.items()):
            if now >= link.expires:
                del self._links[token]
                self._files.discard(link.path.parent)
