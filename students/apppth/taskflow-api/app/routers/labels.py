from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.models import Label
from app.schemas import LabelCreate, LabelRead, LabelUpdate

router = APIRouter(prefix="/v1/labels", tags=["labels"])


@router.get("", response_model=list[LabelRead])
def list_labels(db: Session = Depends(get_db)):
    return db.scalars(select(Label).order_by(Label.id)).all()


@router.get("/{label_id}", response_model=LabelRead)
def get_label(label_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, Label, label_id)


@router.post("", response_model=LabelRead, status_code=status.HTTP_201_CREATED)
def create_label(data: LabelCreate, db: Session = Depends(get_db)):
    return crud.create_item(db, Label, data)


@router.patch("/{label_id}", response_model=LabelRead)
def update_label(label_id: int, data: LabelUpdate, db: Session = Depends(get_db)):
    return crud.update_item(db, crud.get_or_404(db, Label, label_id), data)


# У задач этой метки label_id становится NULL
@router.delete("/{label_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_label(label_id: int, db: Session = Depends(get_db)):
    crud.delete_item(db, crud.get_or_404(db, Label, label_id))
