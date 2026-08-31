import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import BigInteger, String, Boolean, DateTime, ForeignKey, Integer, Enum as SQLEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"

class User(Base):
    __tablename__ = "users"

    # Telegram ID юзера
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Связи
    subscription: Mapped["Subscription"] = relationship("Subscription", back_populates="user", uselist=False)
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="user")

class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    
    # UUID пользователя в панели Hiddify
    hiddify_uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    
    # СГЕНЕРИРОВАННАЯ VLESS ССЫЛКА ДЛЯ КЛИЕНТА
    link: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    
    # Лимит устройств
    device_limit: Mapped[int] = mapped_column(Integer, default=3) 
    
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped["User"] = relationship("User", back_populates="subscription")

    @property
    def days_left(self) -> int:
        """Свойство для быстрого получения оставшихся дней подписки"""
        now = datetime.now(timezone.utc)
        if now > self.end_date or not self.is_active:
            return 0
        delta = self.end_date - now
        return delta.days

class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    
    amount: Mapped[int] = mapped_column(Integer) # В копейках/центах или Telegram Stars
    currency: Mapped[str] = mapped_column(String(10), default="XTR") # XTR = Telegram Stars, KZT = Тенге
    status: Mapped[PaymentStatus] = mapped_column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING)
    
    # payload от платежки для сверки (например, ID транзакции в Stars или Kaspi)
    provider_payment_id: Mapped[str | None] = mapped_column(String(255), nullable=True) 
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user: Mapped["User"] = relationship("User", back_populates="payments")