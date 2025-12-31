"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, EmailStr, Field, UUID4
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# Enums
class UserRole(str, Enum):
    AGENT = "agent"
    CLIENT = "client"
    PARTNER = "partner"
    ADMIN = "admin"


class ClientStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class ConversationStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class MessageSenderType(str, Enum):
    AGENT = "agent"
    CLIENT = "client"
    AI = "ai"
    SYSTEM = "system"


class MessageContentType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    FILE = "file"


class SummaryScope(str, Enum):
    CLIENT = "client"
    GLOBAL = "global"


# Auth Schemas
class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str
    organization_name: Optional[str] = None
    role: UserRole = UserRole.CLIENT


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserResponse"


# User Schemas
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: UserRole


class UserResponse(UserBase):
    id: UUID4
    organization_id: Optional[UUID4]
    avatar_url: Optional[str]
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


# Organization Schemas
class OrganizationBase(BaseModel):
    name: str
    slug: str


class OrganizationResponse(OrganizationBase):
    id: UUID4
    settings: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Client Schemas
class ClientBase(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    status: ClientStatus = ClientStatus.ACTIVE


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    status: Optional[ClientStatus] = None
    metadata: Optional[Dict[str, Any]] = None


class ClientResponse(ClientBase):
    id: UUID4
    organization_id: UUID4
    user_id: Optional[UUID4]
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Conversation Schemas
class ConversationBase(BaseModel):
    subject: Optional[str] = None
    status: ConversationStatus = ConversationStatus.OPEN


class ConversationCreate(ConversationBase):
    client_id: UUID4
    assigned_agent_id: Optional[UUID4] = None


class ConversationUpdate(BaseModel):
    subject: Optional[str] = None
    status: Optional[ConversationStatus] = None
    assigned_agent_id: Optional[UUID4] = None


class ConversationResponse(ConversationBase):
    id: UUID4
    organization_id: UUID4
    client_id: UUID4
    assigned_agent_id: Optional[UUID4]
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime
    last_message_at: Optional[datetime]

    class Config:
        from_attributes = True


# Message Schemas
class MessageBase(BaseModel):
    content: str
    content_type: MessageContentType = MessageContentType.TEXT
    sender_type: MessageSenderType


class MessageCreate(MessageBase):
    conversation_id: UUID4
    media_url: Optional[str] = None


class MessageResponse(MessageBase):
    id: UUID4
    conversation_id: UUID4
    sender_id: Optional[UUID4]
    media_url: Optional[str]
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Issue Schemas
class IssueStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class IssuePriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class IssueBase(BaseModel):
    title: str
    description: Optional[str] = None
    status: IssueStatus = IssueStatus.OPEN
    priority: IssuePriority = IssuePriority.MEDIUM


class IssueCreate(IssueBase):
    client_id: UUID4
    conversation_id: Optional[UUID4] = None
    assigned_agent_id: Optional[UUID4] = None


class IssueUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[IssueStatus] = None
    priority: Optional[IssuePriority] = None
    assigned_agent_id: Optional[UUID4] = None


class IssueResponse(IssueBase):
    id: UUID4
    organization_id: UUID4
    client_id: UUID4
    conversation_id: Optional[UUID4]
    assigned_agent_id: Optional[UUID4]
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


# FAQ Schemas
class FAQBase(BaseModel):
    question: str
    answer: str
    category: Optional[str] = None


class FAQCreate(FAQBase):
    client_id: Optional[UUID4] = None  # None = general FAQ
    order_index: int = 0


class FAQUpdate(BaseModel):
    question: Optional[str] = None
    answer: Optional[str] = None
    category: Optional[str] = None
    order_index: Optional[int] = None


class FAQResponse(FAQBase):
    id: UUID4
    organization_id: UUID4
    client_id: Optional[UUID4]
    order_index: int
    metadata: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Pending Summary Schemas
class PendingSummaryResponse(BaseModel):
    id: UUID4
    conversation_id: UUID4
    summary_content: str
    metadata: Dict[str, Any] = {}
    status: str  # "ready" | "generating" | "failed"
    created_at: datetime

    class Config:
        from_attributes = True


class SummaryConfirmRequest(BaseModel):
    summary_content: str = Field(..., min_length=1)
    scope: SummaryScope = SummaryScope.CLIENT


# Generic Response
class MessageResponse(BaseModel):
    message: str
    data: Optional[Any] = None


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
