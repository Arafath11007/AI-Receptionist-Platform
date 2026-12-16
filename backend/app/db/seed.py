import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.session import async_session_factory
from app.models.booking import Booking, Resource, Service
from app.models.inbox import Conversation, Customer, Message
from app.models.knowledge import KnowledgeItem
from app.models.tenancy import Branch, BusinessProfile, Tenant, User


async def _get_or_create_tenant(
    session: AsyncSession,
    *,
    name: str,
    slug: str,
    plan: str = "starter",
) -> Tenant:
    result = await session.execute(select(Tenant).where(Tenant.slug == slug))
    tenant = result.scalar_one_or_none()
    if tenant is not None:
        return tenant
    tenant = Tenant(name=name, slug=slug, plan=plan, status="active")
    session.add(tenant)
    await session.flush()
    return tenant


async def _get_or_create_user(
    session: AsyncSession,
    *,
    tenant_id,
    email: str,
    password: str,
    full_name: str,
    role: str,
) -> User:
    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is not None:
        return user
    user = User(
        tenant_id=tenant_id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user


async def seed_database(session: AsyncSession) -> None:
    """Idempotently seed platform super_admin and Acme Dental Clinic demo data."""
    platform_tenant = await _get_or_create_tenant(
        session,
        name="Platform",
        slug="platform",
        plan="enterprise",
    )
    await _get_or_create_user(
        session,
        tenant_id=platform_tenant.id,
        email="superadmin@aireceptionist.local",
        password="SuperAdmin123!",
        full_name="Platform Super Admin",
        role="super_admin",
    )

    acme = await _get_or_create_tenant(
        session,
        name="Acme Dental Clinic",
        slug="acme-dental",
        plan="pro",
    )

    branch_res = await session.execute(
        select(Branch).where(Branch.tenant_id == acme.id, Branch.name == "Main Branch")
    )
    branch = branch_res.scalar_one_or_none()
    if branch is None:
        branch = Branch(
            tenant_id=acme.id,
            name="Main Branch",
            timezone="America/New_York",
            address="123 Main St, Suite 200, New York, NY 10001",
            is_default=True,
        )
        session.add(branch)
        await session.flush()

    profile_res = await session.execute(
        select(BusinessProfile).where(BusinessProfile.tenant_id == acme.id)
    )
    if profile_res.scalar_one_or_none() is None:
        session.add(
            BusinessProfile(
                tenant_id=acme.id,
                industry="Dental Clinic",
                greeting="Welcome to Acme Dental Clinic! How can I help you today?",
                tone="friendly",
                escalation_email="frontdesk@acme.local",
                business_hours_json={
                    "monday": {"open": "09:00", "close": "17:00"},
                    "tuesday": {"open": "09:00", "close": "17:00"},
                    "wednesday": {"open": "09:00", "close": "17:00"},
                    "thursday": {"open": "09:00", "close": "17:00"},
                    "friday": {"open": "09:00", "close": "16:00"},
                },
            )
        )

    await _get_or_create_user(
        session,
        tenant_id=acme.id,
        email="owner@acme.local",
        password="Owner123!",
        full_name="Alice Owner",
        role="owner",
    )
    await _get_or_create_user(
        session,
        tenant_id=acme.id,
        email="admin@acme.local",
        password="Admin123!",
        full_name="Bob Admin",
        role="admin",
    )
    await _get_or_create_user(
        session,
        tenant_id=acme.id,
        email="staff@acme.local",
        password="Staff123!",
        full_name="Carol Staff",
        role="staff",
    )

    services_spec = [
        ("Dental Cleaning", "Routine prophylaxis and polishing", 45, 12000),
        ("Comprehensive Exam", "Full oral examination and digital X-rays", 30, 8500),
        ("Teeth Whitening", "In-office brightening treatment", 60, 25000),
    ]
    services: dict[str, Service] = {}
    for name, description, duration, price_cents in services_spec:
        svc_res = await session.execute(
            select(Service).where(Service.tenant_id == acme.id, Service.name == name)
        )
        svc = svc_res.scalar_one_or_none()
        if svc is None:
            svc = Service(
                tenant_id=acme.id,
                name=name,
                description=description,
                duration_minutes=duration,
                price_cents=price_cents,
                currency="USD",
                is_active=True,
            )
            session.add(svc)
            await session.flush()
        services[name] = svc

    resources_spec = [
        ("Dr. Sarah Chen", "staff"),
        ("Dr. Marcus Vance", "staff"),
        ("Exam Room 1", "room"),
    ]
    resources: dict[str, Resource] = {}
    for name, rtype in resources_spec:
        res_q = await session.execute(
            select(Resource).where(Resource.tenant_id == acme.id, Resource.name == name)
        )
        resource = res_q.scalar_one_or_none()
        if resource is None:
            resource = Resource(
                tenant_id=acme.id,
                branch_id=branch.id,
                name=name,
                resource_type=rtype,
                is_active=True,
            )
            session.add(resource)
            await session.flush()
        resources[name] = resource

    knowledge_spec = [
        (
            "Office Hours & Location",
            "faq",
            (
                "Acme Dental Clinic is open Monday-Thursday 9am-5pm and Friday 9am-4pm "
                "at 123 Main St, Suite 200, New York, NY."
            ),
        ),
        (
            "Insurance & Payment Policy",
            "faq",
            (
                "We accept most major PPO dental insurance plans as well as credit cards, "
                "HSA/FSA, and CareCredit."
            ),
        ),
    ]
    for title, source_type, content in knowledge_spec:
        k_res = await session.execute(
            select(KnowledgeItem).where(
                KnowledgeItem.tenant_id == acme.id,
                KnowledgeItem.title == title,
            )
        )
        if k_res.scalar_one_or_none() is None:
            session.add(
                KnowledgeItem(
                    tenant_id=acme.id,
                    title=title,
                    source_type=source_type,
                    content=content,
                    status="active",
                )
            )

    cust_res = await session.execute(
        select(Customer).where(
            Customer.tenant_id == acme.id,
            Customer.email == "jane.doe@example.com",
        )
    )
    customer = cust_res.scalar_one_or_none()
    if customer is None:
        customer = Customer(
            tenant_id=acme.id,
            full_name="Jane Doe",
            phone="+15550199",
            email="jane.doe@example.com",
            consent_status="opted_in",
        )
        session.add(customer)
        await session.flush()

    conv_res = await session.execute(
        select(Conversation).where(
            Conversation.tenant_id == acme.id,
            Conversation.customer_id == customer.id,
            Conversation.channel == "webchat",
        )
    )
    conversation = conv_res.scalar_one_or_none()
    if conversation is None:
        conversation = Conversation(
            tenant_id=acme.id,
            branch_id=branch.id,
            customer_id=customer.id,
            channel="webchat",
            status="open",
            ai_paused=False,
        )
        session.add(conversation)
        await session.flush()

    msg_res = await session.execute(
        select(Message).where(Message.conversation_id == conversation.id).limit(1)
    )
    if msg_res.scalar_one_or_none() is None:
        session.add_all(
            [
                Message(
                    tenant_id=acme.id,
                    conversation_id=conversation.id,
                    sender_type="customer",
                    sender_id=customer.id,
                    content="Hi, I would like to book a dental cleaning next week.",
                    provider_message_id="seed-msg-1",
                ),
                Message(
                    tenant_id=acme.id,
                    conversation_id=conversation.id,
                    sender_type="ai",
                    content=(
                        "Hello Jane! I would be happy to help you schedule a dental cleaning "
                        "with Dr. Sarah Chen."
                    ),
                    provider_message_id="seed-msg-2",
                ),
            ]
        )

    cleaning = services["Dental Cleaning"]
    dr_chen = resources["Dr. Sarah Chen"]
    booking_res = await session.execute(
        select(Booking).where(
            Booking.tenant_id == acme.id,
            Booking.customer_id == customer.id,
            Booking.service_id == cleaning.id,
        )
    )
    if booking_res.scalar_one_or_none() is None:
        start_at = (datetime.now(UTC) + timedelta(days=1)).replace(
            hour=14, minute=0, second=0, microsecond=0
        )
        session.add(
            Booking(
                tenant_id=acme.id,
                branch_id=branch.id,
                customer_id=customer.id,
                service_id=cleaning.id,
                resource_id=dr_chen.id,
                start_at=start_at,
                end_at=start_at + timedelta(minutes=cleaning.duration_minutes),
                status="confirmed",
                notes="Routine 6-month cleaning",
            )
        )

    await session.commit()


async def main() -> None:
    """Run database seeding using the configured async session factory."""
    async with async_session_factory() as session:
        await seed_database(session)


if __name__ == "__main__":
    asyncio.run(main())
