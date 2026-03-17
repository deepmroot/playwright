"""Session management for Facebook automation."""
from dataclasses import dataclass
from typing import Optional
import json
from pathlib import Path
import uuid


@dataclass
class FacebookSession:
    """Facebook session data."""
    id: str
    workspace_id: str
    profile_path: str
    status: str  # 'active', 'inactive', 'polling'
    created_at: float
    last_poll_at: Optional[float] = None


class SessionManager:
    """Manages Facebook session lifecycle."""

    def __init__(self, sessions_dir: str = "./sessions"):
        self.sessions_dir = Path(sessions_dir)
        self.sessions: dict[str, FacebookSession] = {}
        self.sessions_dir.mkdir(exist_ok=True)

    def create_session(self, workspace_id: str, profile_path: str) -> str:
        """Create a new Facebook session."""
        import time

        session_id = str(uuid.uuid4())
        session = FacebookSession(
            id=session_id,
            workspace_id=workspace_id,
            profile_path=profile_path,
            status='active',
            created_at=time.time()
        )

        self.sessions[session_id] = session
        self._persist_session(session)

        return session_id

    def _load_session_from_file(self, session_file: Path) -> Optional[FacebookSession]:
        if not session_file.exists():
            return None

        with open(session_file) as f:
            data = json.load(f)
            session = FacebookSession(**data)
            self.sessions[session.id] = session
            return session

    def get_session(self, session_id: str) -> Optional[FacebookSession]:
        """Get session by ID."""
        session = self.sessions.get(session_id)
        if session is None:
            session_file = self.sessions_dir / f"{session_id}.json"
            session = self._load_session_from_file(session_file)

        if session and not Path(session.profile_path).exists() and session.status != 'inactive':
            session.status = 'inactive'
            self._persist_session(session)

        return session
    
    def get_workspace_session(self, workspace_id: str) -> Optional[FacebookSession]:
        """Return the most recent session for a workspace."""
        candidates: list[FacebookSession] = []

        for session in self.sessions.values():
            if session.workspace_id == workspace_id:
                candidates.append(session)

        for session_file in self.sessions_dir.glob("*.json"):
            session = self._load_session_from_file(session_file)
            if session and session.workspace_id == workspace_id:
                candidates.append(session)

        if not candidates:
            return None

        latest = max(candidates, key=lambda session: session.created_at)
        if not Path(latest.profile_path).exists() and latest.status != 'inactive':
            latest.status = 'inactive'
            self._persist_session(latest)
        return latest

    def create_or_replace_session(self, workspace_id: str, profile_path: str) -> str:
        """Create or update the durable session record for a workspace auth file."""
        import time

        if not Path(profile_path).exists():
            raise FileNotFoundError(f"Workspace auth file not found at {profile_path}")

        existing = self.get_workspace_session(workspace_id)
        if existing is not None:
            existing.profile_path = profile_path
            existing.status = 'active'
            existing.last_poll_at = None
            existing.created_at = time.time()
            self._persist_session(existing)
            return existing.id

        return self.create_session(workspace_id, profile_path)

    def update_session_status(self, session_id: str, status: str):
        """Update session status."""
        session = self.get_session(session_id)
        if session:
            session.status = status
            self._persist_session(session)

    def update_last_poll(self, session_id: str):
        """Update last poll timestamp."""
        import time
        session = self.get_session(session_id)
        if session:
            session.last_poll_at = time.time()
            self._persist_session(session)

    def _persist_session(self, session: FacebookSession):
        """Save session to disk."""
        session_file = self.sessions_dir / f"{session.id}.json"
        with open(session_file, 'w') as f:
            json.dump({
                'id': session.id,
                'workspace_id': session.workspace_id,
                'profile_path': session.profile_path,
                'status': session.status,
                'created_at': session.created_at,
                'last_poll_at': session.last_poll_at,
            }, f, indent=2)


# Singleton
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get or create session manager."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager
