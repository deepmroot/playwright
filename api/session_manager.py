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
    
    def get_session(self, session_id: str) -> Optional[FacebookSession]:
        """Get session by ID."""
        if session_id in self.sessions:
            return self.sessions[session_id]
        
        # Try loading from disk
        session_file = self.sessions_dir / f"{session_id}.json"
        if session_file.exists():
            with open(session_file) as f:
                data = json.load(f)
                session = FacebookSession(**data)
                self.sessions[session_id] = session
                return session
        
        return None
    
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
