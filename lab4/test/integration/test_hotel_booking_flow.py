
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from models.base import Base
from models.enums import HotelStatus, OrderStatus
from services.auth_service import AuthService
from services.hotel_service import HotelService
from services.log_service import LogService
from services.order_service import OrderService
from services.room_service import RoomService
from services.search_service import HotelSearchService


@pytest.fixture
def session():
    """使用独立的内存数据库执行集成测试。"""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    Session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    db_session = Session()

    yield db_session

    db_session.close()
    engine.dispose()


def test_complete_hotel_booking_flow(session):
    """验证管理员建店、房型库存配置、顾客查询和下单的完整流程。"""

    # 1. 管理员创建及登录：认证模块
    admin = AuthService.create_admin(
        session, "integration_admin", "admin123"
    )
    authenticated_admin = AuthService.authenticate(
        session, AuthService.ROLE_ADMIN,
        "integration_admin", "admin123"
    )
    assert authenticated_admin is not None
    assert authenticated_admin.id == admin.id

    # 2. 管理员创建酒店并设置营业状态：酒店管理模块
    hotel = HotelService.create_hotel(
        session,
        admin,
        name="集成测试酒店",
        city="南京",
        address="南京市测试路1号",
    )
    assert hotel.status == HotelStatus.PENDING

    HotelService.set_status(
        session, admin, hotel.id, HotelStatus.OPEN
    )
    assert hotel.status == HotelStatus.OPEN

    # 3. 创建顾客和酒店员工：认证模块
    customer = AuthService.register_customer(
        session, "integration_customer", "customer123"
    )
    staff = AuthService.create_staff(
        session, "integration_staff", "staff123", hotel.id
    )

    authenticated_customer = AuthService.authenticate(
        session, AuthService.ROLE_CUSTOMER,
        "integration_customer", "customer123"
    )
    authenticated_staff = AuthService.authenticate(
        session, AuthService.ROLE_STAFF,
        "integration_staff", "staff123"
    )
    assert authenticated_customer.id == customer.id
    assert authenticated_staff.id == staff.id

    # 4. 员工创建房型并设置连续两天的库存：房型库存模块
    room_type = RoomService.create_room_type(
        session, staff, hotel.id,
        name="标准双人间",
        capacity=2,
        description="集成测试房型",
    )

    check_in = date(2030, 1, 10)
    check_out = date(2030, 1, 12)

    inventories = RoomService.set_inventory_range(
        session, staff, room_type.id,
        check_in, date(2030, 1, 11),
        total_rooms=3,
        price="150.00",
    )
    assert len(inventories) == 2
    assert RoomService.get_availability(
        session, room_type.id, check_in
    ) == 3

    # 5. 顾客查询可预订酒店：酒店查询模块
    results = HotelSearchService.search(
        session,
        city="南京",
        check_in=check_in,
        check_out=check_out,
        guests=2,
    )
    assert len(results) == 1
    assert results[0].hotel.id == hotel.id
    assert results[0].room_type.id == room_type.id
    assert results[0].total_price == Decimal("300.00")
    assert results[0].minimum_available == 3

    # 6. 顾客创建订单：订单管理模块
    order = OrderService.create_order(
        session,
        customer,
        hotel.id,
        room_type.id,
        check_in,
        check_out,
        guest_count=2,
    )
    assert order.status == OrderStatus.PENDING
    assert order.total_price == Decimal("300.00")

    # 下单后，两个住宿日期的库存均减少一间
    assert RoomService.get_availability(
        session, room_type.id, check_in
    ) == 2
    assert RoomService.get_availability(
        session, room_type.id, date(2030, 1, 11)
    ) == 2

    # 7. 员工确认订单：订单状态流转
    confirmed_order = OrderService.confirm_order(
        session, staff, order.id
    )
    assert confirmed_order.status == OrderStatus.CONFIRMED

    # 8. 检查订单查询和操作日志：订单、日志模块
    customer_orders = OrderService.list_orders(
        session, customer
    )
    assert len(customer_orders) == 1
    assert customer_orders[0].id == order.id

    logs = LogService.query(session, admin)
    actions = [entry.action for entry in logs]

    assert "创建酒店" in actions
    assert "修改酒店状态" in actions
    assert "创建房型" in actions
    assert "批量设置库存价格" in actions
    assert "创建订单" in actions
    assert "确认订单" in actions
