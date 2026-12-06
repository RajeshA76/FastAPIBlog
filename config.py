from pydantic import SecretStr
from pydantic_settings import BaseSettings,SettingsConfigDict



class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore',  # .env also holds POSTGRES_* for the compose db service
    )

    database_name: str = 'blog'
    database_user: str = 'bloguser'
    database_password: SecretStr = SecretStr("blogpass")
    database_host: str = "127.0.0.1"


    secret_key: SecretStr
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    max_upload_size_bytes: int = 5 * 1024 * 1024
    posts_per_page: int = 10
    reset_token_expire_minutes:int = 60

    mail_server:str = "localhost"
    mail_port: int = 587
    mail_username: str = ""
    mail_password: SecretStr = SecretStr("")
    mail_from: str = "noreply@example.com"
    mail_use_tls: bool = True

    s3_bucket_name : str
    s3_region: str = "ap-south-1"
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    s3_endpoint_url: str | None = None



    frontend_url: str = "http://localhost:8000"


settings = Settings() # loaded from .env file


#during dev we use mailtrap -> email sandbox service  that catches test email instead of sending real service