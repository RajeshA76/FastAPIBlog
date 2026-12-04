from fastapi import APIRouter,status, Depends, HTTPException,Query
from typing import Annotated

#schema
from schema import PostResponse,PostUpdate, PostCreate, PaginatedPostsResponse

#db
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
import models
from database import get_db
from auth import CurrentUser



router = APIRouter()





@router.get("",response_model = PaginatedPostsResponse)
async def get_posts(db: Annotated[AsyncSession,Depends(get_db)],skip: Annotated[int,Query(ge=0)]=0,limit:Annotated[int,Query(ge=1,le=100)]=10):
    count_result = await db.execute(select(func.count()).select_from(models.Post)) # SELECT COUNT(*) FROM POST
    total = count_result.scalar() or 0
    result = await db.execute(select(models.Post).
                              options(selectinload(models.Post.author)).
                              order_by(models.Post.date_posted.desc()).
                              offset(skip).
                              limit(limit),)
    posts = result.scalars().all()
    has_more = skip + len(posts)  < total
    return PaginatedPostsResponse(
        posts=[PostResponse.model_validate(post) for post in posts],
        total=total,
        skip=skip,
        limit=limit,
        has_more=has_more,
    )


@router.post("",response_model=PostResponse,status_code=status.HTTP_201_CREATED)
async def create_post(post: PostCreate,user: CurrentUser,db: Annotated[AsyncSession,Depends(get_db)]):
    new_post = models.Post(
        title=post.title,
        content = post.content,
        user_id = user.id
    )
    db.add(new_post)
    await db.commit()
    await db.refresh(new_post,attribute_names=["author"])
    return new_post

@router.get("/{post_id}", response_model=PostResponse)
async def get_post( post_id: int,db:Annotated[AsyncSession,Depends(get_db)]):
    result = await db.execute(select(models.Post)
                              .options(selectinload(models.Post.author))
                              .where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Post Not Found")
    return post


@router.put("/{post_id}", response_model=PostResponse)
async def update_post( post_data: PostCreate,post_id: int,user: CurrentUser,db:Annotated[AsyncSession,Depends(get_db)]):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Post Not Found")

    if post.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not Authorized"
        )
    post.title = post_data.title
    post.content = post_data.content
    await db.commit()
    await db.refresh(post,attribute_names=["author"]) 
    return post



@router.patch("/{post_id}", response_model=PostResponse)
async def update_post_partial( post_data: PostUpdate,user: CurrentUser,post_id: int,db:Annotated[AsyncSession,Depends(get_db)]):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Post Not Found")
    if post.user_id != user.id: # ownership check
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not Authorized"
        )
    update_data = post_data.model_dump(exclude_unset=True) # only taken updated fields. it leave out defaults such as None if user not given
    for field, value in update_data.items():
        setattr(post,field,value)
    await db.commit()
    await db.refresh(post,attribute_names=["author"])
    return post

@router.delete("/{post_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete_post( post_id: int,user: CurrentUser,db:Annotated[AsyncSession,Depends(get_db)]):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalars().first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Post Not Found")
    if post.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not Authorized"
        )
    await db.delete(post)
    await db.commit()