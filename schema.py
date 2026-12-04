from pydantic import BaseModel, ConfigDict, Field, EmailStr # constraints
from datetime import datetime

# pydantic defines API contract( request/response )

class UserBase(BaseModel):
    username: str = Field(min_length=1,max_length=50)
    email: EmailStr = Field(max_length=120)

class UserCreate(UserBase):
    password: str = Field(min_length=8)

class UserPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True) #read data from attributes

    id: int
    username: str
    image_file: str | None
    image_path: str

class UserPrivateResponse(UserPublicResponse):
    email: EmailStr

class UserUpdate(BaseModel):
    username: str| None = Field(default=None,min_length=1,max_length=50)
    email: EmailStr| None = Field(default=None,max_length=120)


class PostBase(BaseModel):
    title: str = Field(min_length=1,max_length=100)
    content: str = Field(min_length=1)

class PostCreate(PostBase):
    pass 

class PostUpdate(BaseModel):
    title: str | None = Field(default=None,min_length=1,max_length=100)
    content: str | None = Field(default=None,min_length=1)

class PostResponse(PostBase):
    model_config = ConfigDict(from_attributes=True) #read data from attributes

    id: int
    user_id: int
    date_posted: datetime
    author: UserPublicResponse

class PaginatedPostsResponse(BaseModel):
    posts: list[PostResponse]
    total: int
    skip: int # offset
    limit: int
    has_more: bool

class Token(BaseModel):
    access_token: str
    token_type: str

## password reset schema

class ForgotPasswordRequest(BaseModel):
    email: EmailStr = Field(max_length=120)

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8)

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)