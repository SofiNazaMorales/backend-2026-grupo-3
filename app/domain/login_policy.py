"""Regla de bloqueo. La persistencia de su estado corresponde al repositorio auth."""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class LoginAttemptState:
    failures: int = 0
    first_failure_at: datetime | None = None
    blocked_until: datetime | None = None


@dataclass(frozen=True)
class LoginPolicy:
    max_attempts: int = 5
    window: timedelta = timedelta(minutes=15)
    lock_duration: timedelta = timedelta(minutes=5)

    def __post_init__(self):
        if self.max_attempts < 1 or self.window <= timedelta(0) or self.lock_duration <= timedelta(0):
            raise ValueError("La política de intentos debe tener límites positivos")

    def is_blocked(self, state: LoginAttemptState, now: datetime) -> bool:
        return state.blocked_until is not None and now < state.blocked_until

    def record_failure(self, state: LoginAttemptState, now: datetime) -> LoginAttemptState:
        if self.is_blocked(state, now):
            # Pedir login durante el bloqueo no lo prolonga indefinidamente.
            return state
        expired_lock = state.blocked_until is not None and now >= state.blocked_until
        expired_window = state.first_failure_at is None or now - state.first_failure_at >= self.window
        if expired_lock or expired_window:
            count, first = 1, now
        else:
            count, first = state.failures + 1, state.first_failure_at
        until = now + self.lock_duration if count >= self.max_attempts else None
        return LoginAttemptState(count, first, until)

    def record_success(self) -> LoginAttemptState:
        return LoginAttemptState()
