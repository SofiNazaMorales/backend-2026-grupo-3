from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.domain.password_policy import validate_password


class AuthInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegistroDTO(AuthInputDTO):
    nombre: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: SecretStr = Field(
        repr=False,
        json_schema_extra={"minLength": 12, "maxLength": 1024}
    )

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, value: str) -> str:
        nombre = value.strip()

        if not nombre:
            raise ValueError("El nombre no puede estar vacÃ­o")

        return nombre

    @field_validator("password")
    @classmethod
    def password_policy(cls, value: SecretStr) -> SecretStr:
        validate_password(value.get_secret_value())
        return value

class LoginDTO(AuthInputDTO):
    email: EmailStr
    # Login no exige la polÃ­tica de registro: una clave incorrecta recibe 401.
    password: SecretStr = Field(repr=False)

    @field_validator("password")
    @classmethod
    def bounded_password(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) > 1024:
            raise ValueError("Entrada demasiado extensa")
        return value


class SolicitarRecuperacionDTO(AuthInputDTO):
    email: EmailStr


class RestablecerDTO(AuthInputDTO):
    token: SecretStr = Field(repr=False)
    nueva_password: SecretStr = Field(repr=False, json_schema_extra={"minLength": 12, "maxLength": 1024})

    @field_validator("nueva_password")
    @classmethod
    def password_policy(cls, value: SecretStr) -> SecretStr:
        validate_password(value.get_secret_value())
        return value

    @field_validator("token")
    @classmethod
    def bounded_token(cls, value: SecretStr) -> SecretStr:
        if not 1 <= len(value.get_secret_value()) <= 8192:
            raise ValueError("Permiso de recuperaciÃ³n invÃ¡lido")
        return value


class UsuarioPublicoDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id_usuario: str
    email: EmailStr
    rol: str
    activo: bool


class AccessTokenDTO(BaseModel):
    access_token: str = Field(repr=False)
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class MensajeAuthDTO(BaseModel):
    mensaje: str


T = TypeVar("T")


class AuthResponseDTO(BaseModel, Generic[T]):
    success: Literal[True] = True
    data: T
    error: None = None
    message: str


class AuthErrorDetailDTO(BaseModel):
    code: str
    message: str
    details: list = Field(default_factory=list)


class AuthErrorDTO(BaseModel):
    error: AuthErrorDetailDTO
