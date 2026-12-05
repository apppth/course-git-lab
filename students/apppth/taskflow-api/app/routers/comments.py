from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.models import Comment
from app.schemas import CommentCreate, CommentRead, CommentUpdate

router = APIRouter(prefix="/v1/comments", tags=["comments"])


@router.get("", response_model=list[CommentRead])
def list_comments(task_id: int | None = None, db: Session = Depends(get_db)):
    query = select(Comment).order_by(Comment.id)
    if task_id is not None:
        query = query.where(Comment.task_id == task_id)
    return db.scalars(query).all()


@router.get("/{comment_id}", response_model=CommentRead)
def get_comment(comment_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, Comment, comment_id)


@router.post("", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
def create_comment(data: CommentCreate, db: Session = Depends(get_db)):
    return crud.create_item(db, Comment, data)


@router.patch("/{comment_id}", response_model=CommentRead)
def update_comment(comment_id: int, data: CommentUpdate, db: Session = Depends(get_db)):
    return crud.update_item(db, crud.get_or_404(db, Comment, comment_id), data)


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(comment_id: int, db: Session = Depends(get_db)):
    crud.delete_item(db, crud.get_or_404(db, Comment, comment_id))
