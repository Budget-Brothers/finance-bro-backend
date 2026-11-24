from app.core.security import create_api_token
from app.models import User, UserSettings
from app.services.gmail import revoke_access


def create_user(db):
    token, token_hash = create_api_token()
    user = User(api_token_hash=token_hash, settings=UserSettings())
    db.add(user)
    db.commit()
    return {"user_id": user.id, "api_token": token}


def delete_user(db, user):
    if user.gmail:
        revoke_access(user.gmail)
    db.delete(user)  # cascades to everything else
    db.commit()


def settings_response(user):
    s = user.settings
    return {
        "weekly_budget_cents": s.weekly_budget_cents,
        "monthly_budget_cents": s.monthly_budget_cents,
        "daily_budget_cents": s.daily_budget_cents,
        "timezone": s.timezone,
        "tone": s.tone,
        "theme_color": s.theme_color,
        "nudges_enabled": s.nudges_enabled,
        "gmail_connected": user.gmail is not None,
    }


def update_settings(db, user, changes):
    # null means "leave it alone", so skip those
    for name, value in changes.model_dump(exclude_none=True).items():
        setattr(user.settings, name, value)
    db.commit()
    return settings_response(user)
