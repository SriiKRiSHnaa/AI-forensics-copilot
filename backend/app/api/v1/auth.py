import hashlib
import secrets
import os
from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from authlib.integrations.starlette_client import OAuth
from jose import jwt

from app.core.db import get_db
from app.models.user import User as DBModelUser

router = APIRouter()

oauth = OAuth()

# Register providers using environment variables
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET')
GITHUB_CLIENT_ID = os.getenv('GITHUB_CLIENT_ID')
GITHUB_CLIENT_SECRET = os.getenv('GITHUB_CLIENT_SECRET')

if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
    oauth.register(
        name='google',
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs={'scope': 'openid email profile'}
    )

if GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET:
    oauth.register(
        name='github',
        client_id=GITHUB_CLIENT_ID,
        client_secret=GITHUB_CLIENT_SECRET,
        access_token_url='https://github.com/login/oauth/access_token',
        authorize_url='https://github.com/login/oauth/authorize',
        api_base_url='https://api.github.com/',
        client_kwargs={'scope': 'user:email'}
    )

SECRET = os.getenv('SECRET_KEY', 'dev-secret')
PWD_ITERATIONS = 120_000

class AuthForm(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None

class AuthResult(BaseModel):
    token: str


def hash_password(password: str) -> tuple[str, str]:
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), PWD_ITERATIONS).hex()
    return salt, hashed


def verify_password(password: str, salt: str, stored_hash: str) -> bool:
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), PWD_ITERATIONS).hex() == stored_hash


def create_jwt_token(sub: str, email: Optional[str] = None, name: Optional[str] = None) -> str:
    payload = {'sub': sub, 'email': email, 'name': name}
    return jwt.encode(payload, SECRET, algorithm='HS256')


@router.post('/auth/register', response_model=AuthResult)
async def register(auth: AuthForm, db: Session = Depends(get_db)):
    email = auth.email.lower()
    user = db.query(DBModelUser).filter(DBModelUser.email == email).first()
    if user and user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Email already registered. Please log in instead.'
        )

    salt, pwd_hash = hash_password(auth.password)
    if user:
        user.password_salt = salt
        user.password_hash = pwd_hash
        if auth.name and user.name != auth.name:
            user.name = auth.name
        db.commit()
        db.refresh(user)
    else:
        user = DBModelUser(
            sub=email,
            email=email,
            name=auth.name,
            password_hash=pwd_hash,
            password_salt=salt
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_jwt_token(email, email=email, name=user.name)
    return {'token': token}


@router.post('/auth/login', response_model=AuthResult)
async def login(auth: AuthForm, db: Session = Depends(get_db)):
    email = auth.email.lower()
    user = db.query(DBModelUser).filter(DBModelUser.email == email).first()
    if not user or not user.password_hash or not user.password_salt:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid email or password'
        )

    if not verify_password(auth.password, user.password_salt, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid email or password'
        )

    token = create_jwt_token(user.sub, email=user.email, name=user.name)
    return {'token': token}


@router.get('/auth/{provider}')
async def auth(request: Request, provider: str):
    """Start OAuth flow for provider (google|github)."""
    frontend = os.getenv('FRONTEND_URL', 'http://localhost:5173')
    client = oauth.create_client(provider)
    if not client:
        return RedirectResponse(f"{frontend}/login?error={provider}_not_configured")
    
    redirect_uri = str(request.url_for('auth_callback', provider=provider))
    try:
        return await client.authorize_redirect(request, redirect_uri)
    except Exception as err:
        return RedirectResponse(f"{frontend}/login?error={str(err)}")


@router.get('/auth/{provider}/callback')
async def auth_callback(request: Request, provider: str):
    """OAuth callback: exchange token, create JWT, redirect to frontend."""
    frontend = os.getenv('FRONTEND_URL', 'http://localhost:5173')
    client = oauth.create_client(provider)
    if not client:
        return RedirectResponse(f"{frontend}/login?error={provider}_not_configured")

    try:
        token = await client.authorize_access_token(request)
    except Exception as err:
        return RedirectResponse(f"{frontend}/login?error=oauth_token_exchange_failed")

    email = None
    name = None

    try:
        if provider == 'google':
            user = await client.parse_id_token(request, token)
            email = user.get('email')
            name = user.get('name')
        else:
            resp = await client.get('user', token=token)
            profile = resp.json()
            # GitHub may not return public email; fetch emails endpoint
            email = profile.get('email')
            name = profile.get('name') or profile.get('login')
            if not email:
                resp2 = await client.get('user/emails', token=token)
                emails = resp2.json()
                if isinstance(emails, list) and emails:
                    primary = next((e for e in emails if e.get('primary') and e.get('verified')), emails[0])
                    email = primary.get('email')
    except Exception:
        pass

    if not email:
        # fallback to token snippet as subject if email is unavailable
        access_token_str = token.get('access_token', 'demo') if isinstance(token, dict) else 'demo'
        subj = access_token_str[:24]
    else:
        subj = email

    payload = {
        'sub': subj,
        'email': email,
        'name': name,
    }
    jwt_token = jwt.encode(payload, SECRET, algorithm='HS256')

    return RedirectResponse(f"{frontend}/?token={jwt_token}")
