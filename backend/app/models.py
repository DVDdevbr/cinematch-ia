from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RecommendationRequest(BaseModel):
    prompt: str = Field(min_length=8, max_length=700)


class RatingRequest(BaseModel):
    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="Nova conversa", min_length=1, max_length=120)


class ConversationMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class RecommendationFeedbackRequest(BaseModel):
    conversation_id: int = Field(gt=0)
    message_id: int = Field(gt=0)
    title_id: str = Field(min_length=1, max_length=80)
    value: str = Field(pattern="^(like|dislike)$")
    reason: str | None = Field(default=None, max_length=300)
