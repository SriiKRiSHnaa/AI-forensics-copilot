import os
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.models.user import User as DBModelUser
from app.models.case import Case as DBModelCase

SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret')
security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
):
    if not credentials or credentials.scheme.lower() != 'bearer':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    email = payload.get("email")
    name = payload.get("name")

    user = db.query(DBModelUser).filter(DBModelUser.sub == sub).first()
    if not user:
        user = DBModelUser(sub=sub, email=email, name=name)
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        updated = False
        if email and user.email != email:
            user.email = email
            updated = True
        if name and user.name != name:
            user.name = name
            updated = True
        if updated:
            db.commit()
            db.refresh(user)

    return user


def get_owned_case(
    case_id: int,
    current_user: DBModelUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = (
        db.query(DBModelCase)
        .filter(DBModelCase.id == case_id, DBModelCase.owner_id == current_user.id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case
