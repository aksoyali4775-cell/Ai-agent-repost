from typing import List

from app.schemas import ModelCard


MODELS: List[ModelCard] = [
    ModelCard(
        id="female_01",
        name="Elif",
        gender="female",
        style_note="Doğal ve güven veren sunum yüzü",
    ),
    ModelCard(
        id="male_01",
        name="Mert",
        gender="male",
        style_note="Enerjik ve modern tanıtım yüzü",
    ),
    ModelCard(
        id="female_02",
        name="Selin",
        gender="female",
        style_note="Premium ürün sunumuna uygun yüz",
    ),
]


def get_models() -> List[ModelCard]:
    return MODELS


def model_exists(model_id: str) -> bool:
    return any(model.id == model_id for model in MODELS)
