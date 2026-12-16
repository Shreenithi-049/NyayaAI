from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Language = Literal["en", "ta", "hi"]
ChatText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: ChatText


class CitizenChatRequest(BaseModel):
    question: ChatText
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)
    locale: Language = "en"
    response_language: Language | None = None

    @model_validator(mode="after")
    def check_history(self):
        if len(self.history) % 2 or any(
            turn.role != ("user" if index % 2 == 0 else "assistant")
            for index, turn in enumerate(self.history)
        ):
            raise ValueError("History must contain complete user and assistant pairs.")
        if sum(len(turn.content) for turn in self.history) > 12000:
            raise ValueError("Conversation history exceeds the allowed length.")
        return self


class ChatSource(BaseModel):
    id: str
    title: str
    court: str | None
    citation: str | None
    url: str | None
    excerpt: str
    reader_id: str | None = None
    quotes: list[str] = Field(default_factory=list)


class ChatParagraph(BaseModel):
    text: str
    source_ids: list[str]


class CitizenChatResponse(BaseModel):
    language: Language
    status: Literal["general", "clarification", "supported", "limited", "unavailable"]
    paragraphs: list[ChatParagraph]
    links: dict[str, str] = Field(default_factory=dict)
    suggestions: list[str] = Field(default_factory=list)
    sources: list[ChatSource] = Field(default_factory=list)
