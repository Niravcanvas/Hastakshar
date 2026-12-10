from app.routes.admin import health_router
from app.routes.admin import router as admin_router
from app.routes.auth import router as auth_router
from app.routes.checkout import router as checkout_router
from app.routes.inquiries import public_router as public_inquiries_router
from app.routes.inquiries import router as inquiries_router
from app.routes.market import router as market_router
from app.routes.me import router as me_router
from app.routes.ondc import router as ondc_router
from app.routes.orders import router as orders_router
from app.routes.pieces import router as pieces_router
from app.routes.story import router as story_router
from app.routes.turn import router as turn_router
from app.routes.webhooks import router as webhooks_router

ALL_ROUTERS = (
    auth_router,
    me_router,
    turn_router,
    pieces_router,
    market_router,
    inquiries_router,
    public_inquiries_router,
    checkout_router,
    orders_router,
    story_router,
    webhooks_router,
    ondc_router,
    admin_router,
    health_router,
)
