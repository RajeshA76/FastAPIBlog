from fastapi import FastAPI, HTTPException, Request, status, Depends,Query # jinga requires Request object 
from fastapi.exceptions import RequestValidationError
# from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
# from fastapi.responses import HTMLResponse # for html response # no longer needed we are using jinja2
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

#sqlalchemy
from sqlalchemy import select,func,text #querying
from sqlalchemy.ext.asyncio import AsyncSession #typehint for session
from sqlalchemy.orm import selectinload
#typing
from typing import Annotated
from auth import verify_access_token

#internal models
from database import engine,get_db
import models

#async
from contextlib import asynccontextmanager
from fastapi.exception_handlers import http_exception_handler,request_validation_exception_handler

#routers
from routers import posts,users
from config import settings



# Base.metadata.create_all(bind=engine) # idempotent, creates all models if not created and it is sync
@asynccontextmanager
async def lifespan(_app: FastAPI):
 
    # await conn.run_sync(Base.metadata.create_all) # problematic approach , it only create if table not exists, even it is different. 
    yield

    await engine.dispose()

"""
Any query where you'll access relationships like templates routes like post.author or API routes that return POST response
which inclue the author.  we need to add eager loading in async runtime
"""

app = FastAPI(lifespan=lifespan)

# telling fastapi where is my templates
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static") 


app.include_router(users.router,prefix="/api/users",tags=["users"])
app.include_router(posts.router,prefix="/api/posts",tags=["posts"])

@app.get("/health")
async def health_check(db: Annotated[AsyncSession,Depends(get_db)]):
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database Unavailable"
        ) from exc
    return {"status": "healthy"}


"""
html routes are humans browsing the site , not for api consumption
to not show in the docs, we have to use include_in_schema=False in decorator args.
"""

@app.get("/",include_in_schema=False) 
@app.get("/posts",include_in_schema=False) 
async def home(request: Request,db: Annotated[AsyncSession,Depends(get_db)],limit: Annotated[int,Query(ge=10,le=100)] = settings.posts_per_page):
    count_result = await db.execute(select(func.count()).select_from(models.Post))
    total = count_result.scalar() or 0

    result = await db.execute(select(models.Post).
                              options(selectinload(models.Post.author)).
                              order_by(models.Post.date_posted.desc()).
                              limit(limit),)
    posts = result.scalars().all()

    has_more = len(posts) < total

    return templates.TemplateResponse(request, "home.html",{"posts":posts,"title":"Home","limit": limit,"has_more": has_more}) # context-> where we pass dynamic data


@app.get("/posts/{post_id}", include_in_schema=False)
async def post_page(request: Request, post_id: int,db: Annotated[AsyncSession,Depends(get_db)]):
    result = await db.execute(select(models.Post)
                              .options(selectinload(models.Post.author))
                              .where(models.Post.id == post_id),)
    post = result.scalars().first()
    if post:
        return templates.TemplateResponse(request,"post.html", {"post": post, "title": post.title[:50]})
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")



@app.get("/users/{user_id}/posts",include_in_schema=False, name="user_posts_page")
async def get_user_posts_t(request: Request,db: Annotated[AsyncSession,Depends(get_db)],user_id : int,limit: Annotated[int,Query(ge=10,le=100)] = settings.posts_per_page):
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()  # scalar is lazy and you don't have to write like row[0] for getting first object
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User Not Found"
        )
    result_count = await db.execute(select(func.count()).where(models.Post.user_id == user_id))
    total = result_count.scalar() or 0

    result = await db.execute(select(models.Post).options(selectinload(models.Post.author)).where(models.Post.user_id == user_id).
                              order_by(models.Post.date_posted.desc()).
                              limit(limit),)
    posts = result.scalars().all()

    has_more = len(posts) < total

    return templates.TemplateResponse(
        request,
        'user_posts.html',
        {"posts": posts,"user": user, "title": f"{user.username}'s Posts","limit": limit,"has_more": has_more}
    )
    


@app.get("/login",include_in_schema=False)
async def login_page(request:Request):
    return templates.TemplateResponse(
        request,
        'login.html',
        {'title': "Login"}
    )

@app.get("/register",include_in_schema=False)
async def register_page(request: Request):
    return templates.TemplateResponse(
        request,
        'register.html',
        {"title": "Register"}
    )

@app.get("/account",include_in_schema=False)
async def account_page(request: Request):
    return templates.TemplateResponse(
        request,
        'account.html',
        {"title": "Account"}
    )


@app.get("/forgot-password",include_in_schema=False)
async def forgot_password_page(request: Request):
    return templates.TemplateResponse(
        request,
        "forgot_password.html",
        {"title": "Forgot Password"}
    )

@app.get("/reset-password",include_in_schema=False)
async def reset_password_page(request: Request):
    response =  templates.TemplateResponse(
        request,
        "reset_password.html",
        {"title": "Reset Password"}
    )
    response.headers['Referer-Policy'] = "no-referer" # security measure
    return response


@app.get("/reset-password",include_in_schema=False)
async def reset_password(request:Request,token:int):
    try:
        verify_token = verify_access_token(token)
        if verify_token:
            pass
    except Exception:
        pass



@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(request:Request, exception: StarletteHTTPException):


    if request.url.path.startswith("/api"):
        return await http_exception_handler(request,exception)
    
    message = (
        exception.detail
        if exception.detail
        else "An Error occured. Please check your request and try again"
    )
    return templates.TemplateResponse(
        request,
        'error.html',
        {
            "status_code": exception.status_code,
            "title": exception.status_code,
            "message": message
        },
        status_code=exception.status_code
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exception: RequestValidationError):
    if request.url.path.startswith("/api"):
        return await request_validation_exception_handler(request,exception)
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "message": "Invalid request. Please check your input and try again",
        },
        status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    )



