import pytest

from app.agent.llm_service import get_llm_manager
from app.agent.llm_service.functions.style import humanize
from app.agent.llm_service.models import GenerationRequest
from app.agent.prompt_service import SEED_DIR
from tests.fakes import make_prompt


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("honestly — no idea", "honestly, no idea"),
        ("it was fun—mostly.", "it was fun, mostly."),
        ("takes 3–5 days", "takes 3-5 days"),
        ("wait – what?", "wait, what?"),
        ("so good —.", "so good."),
        ("plain text stays", "plain text stays"),
    ],
)
def test_dashes_become_commas_or_hyphens(raw, clean):
    assert humanize(raw) == clean


async def test_replies_never_contain_em_or_en_dashes(fake_model):
    fake_model.reply = "heh — that's a classic"
    result = await get_llm_manager().generate(
        GenerationRequest(user_text="hi", prompt=make_prompt())
    )
    assert result.output_text == "heh, that's a classic"


def test_seed_persona_is_the_hyena_and_has_no_dashes():
    text = (SEED_DIR / "yeena.md").read_text(encoding="utf-8")
    assert "spotted hyena" in text and "—" not in text and "–" not in text
