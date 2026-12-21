
import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Boolean,
    Integer,
    Float,
    Index,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func,
    text
)

from sqlalchemy.dialects.postgresql import UUID, JSONB

from .database import Base


#user table

class User(Base):

    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    name = Column(String(100), nullable=False)

    location = Column(String(150), nullable=True)

    interests = Column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb")
    )

    subscription = Column(
        String(10),
        nullable=False,
        server_default=text("'general'")
    )

    latitude = Column(Float(53), nullable=True)    # Float(53) = DOUBLE PRECISION
    longitude = Column(Float(53), nullable=True)
    
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint("subscription IN ('general','premium')", name="users_subscription_check"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="users_latitude_check"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="users_longitude_check"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="users_coordinates_pair_check"),
        Index("ix_users_interests_gin", "interests", postgresql_using="gin"),
    )

#Auth_user table 

class AuthUser(Base):

    __tablename__ = "auth_users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    email = Column(
        String(254),
        unique=True,
        nullable=False
    )

    password_hash = Column(
        Text,
        nullable=False
    )

    is_verified = Column(
        Boolean,
        server_default=text("false"),
        nullable=False
    )

    is_active = Column(
        Boolean,
        server_default=text("true"),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )



# EMAIL OTP


class EmailOTP(Base):

    __tablename__ = "email_otps"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    auth_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id"),
        nullable=False,
        index=True
    )

    otp_hash = Column(
        Text,
        nullable=False
    )

        # New field for email verify
    purpose = Column(
        String(30),
        nullable=False,
        server_default=text("'email_verification'")
    )


    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    is_used = Column(
        Boolean,
        server_default=text("false"),
        nullable=False
    )

    attempt_count = Column(
        Integer,
        server_default=text("0"),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "attempt_count >= 0",
            name="check_otp_attempt_count"
        ),

         CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')",
            name="check_otp_purpose"
        ),


    )


#token Table

class Token(Base):

    __tablename__ = "tokens"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    auth_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("auth_users.id"),
        nullable=False,
        index=True
    )

    token_hash = Column(
        Text,
        unique=True,
        nullable=False
    )

    token_type = Column(
        String(10),
        nullable=False
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    is_revoked = Column(
        Boolean,
        server_default=text("false"),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "token_type IN ('access', 'refresh')",
            name="check_token_type"
        ),
    )
