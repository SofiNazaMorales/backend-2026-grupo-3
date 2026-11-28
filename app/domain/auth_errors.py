from app.domain.errores import ErrorAplicacion


class AuthError(ErrorAplicacion):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(status_code, message)
        self.code = code
        self.headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
