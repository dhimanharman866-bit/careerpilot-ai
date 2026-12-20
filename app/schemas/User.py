from pydantic import BaseModel, Field

class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=72)

class UserResponse(BaseModel):
    id:int
    username: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)

    class Config:
        from_attributes = True

class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=72)